"""Importazione di snapshot Hugging Face, isolata dal worker offline."""

import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from django.core.exceptions import ValidationError
from pydantic import BaseModel, ConfigDict, Field, field_validator

from chevede.core.model_import import LocalModelImport, register_local_model
from chevede.core.models import ModelRecord, SystemSetting


class HuggingFaceModelImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo_id: str = Field(min_length=3)
    requested_revision: str = Field(min_length=1)
    name: str = Field(min_length=1)
    type: ModelRecord.Type
    runtime: ModelRecord.Runtime
    folder: str = Field(min_length=1)
    quantization: str = ""
    runtime_parameters: dict[str, object] = Field(default_factory=dict)
    supported_languages: list[str] = Field(default_factory=list)
    license_name: str = Field(min_length=1)

    @field_validator("repo_id")
    @classmethod
    def valid_repo(cls, value: str) -> str:
        parts = value.split("/")
        if len(parts) != 2 or any(not part or part in {".", ".."} for part in parts):
            raise ValueError("Il repository deve avere la forma organizzazione/modello")
        if any(char.isspace() for char in value):
            raise ValueError("Il repository non può contenere spazi")
        return value

    @field_validator("folder")
    @classmethod
    def valid_folder(cls, value: str) -> str:
        LocalModelImport.relative_folder(value)
        if value.startswith(".incoming/") or value == ".incoming":
            raise ValueError("Cartella riservata")
        return value


def import_huggingface_model(
    request: HuggingFaceModelImport,
    *,
    root: Path = Path("/models"),
    token_file: Path | None = None,
) -> ModelRecord:
    """Scarica in staging, fissa il commit e registra senza sostituire file esistenti."""
    secret = token_file or Path(os.environ.get("CHEVEDE_HF_TOKEN_FILE", "/run/secrets/hf_token"))
    if not secret.is_file() or not secret.read_text(encoding="utf-8").strip():
        raise ValidationError("Token Hugging Face mancante nel file segreto del worker")

    root = root.resolve()
    destination = root / request.folder
    if (
        not destination.resolve().is_relative_to(root)
        or destination.exists()
        or destination.is_symlink()
    ):
        raise ValidationError("La cartella di destinazione esiste già o esce da /models")
    staging_root = root / ".incoming"
    staging_root.mkdir(parents=True, exist_ok=True)
    staging = staging_root / uuid.uuid4().hex
    staging.mkdir()
    payload = {
        "repo_id": request.repo_id,
        "revision": request.requested_revision,
        "staging": str(staging),
        "token_file": str(secret),
        "timeout": SystemSetting.objects.get(key="hf_download_timeout_seconds").value,
        "max_workers": SystemSetting.objects.get(key="hf_download_max_workers").value,
    }
    environment = dict(os.environ, HF_HUB_OFFLINE="0")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "chevede.core.hf_download"],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=False,
            env=environment,
        )
        if result.returncode:
            raise ValidationError(
                "Download Hugging Face fallito; controllare repository, revisione e token"
            )
        resolved = json.loads(result.stdout)
        revision = resolved["revision"]
        if not isinstance(revision, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", revision):
            raise ValidationError("Revisione Hugging Face non valida")
        cache = staging / ".cache"
        if cache.exists():
            shutil.rmtree(cache)
        destination.parent.mkdir(parents=True, exist_ok=True)
        staging.rename(destination)
        local = LocalModelImport.model_validate(
            request.model_dump(exclude={"repo_id", "requested_revision"}) | {"revision": revision}
        )
        return register_local_model(local, root=root)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
