"""Registrazione offline di una directory modello già copiata sul disco locale."""

import hashlib
from pathlib import Path, PurePosixPath

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from pydantic import BaseModel, ConfigDict, Field, field_validator

from chevede.core.models import ModelRecord


class LocalModelImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    type: ModelRecord.Type
    runtime: ModelRecord.Runtime
    folder: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    quantization: str = ""
    runtime_parameters: dict[str, object] = Field(default_factory=dict)
    supported_languages: list[str] = Field(default_factory=list)
    license_name: str = Field(min_length=1)

    @field_validator("folder")
    @classmethod
    def relative_folder(cls, value: str) -> str:
        relative = PurePosixPath(value)
        if relative.is_absolute() or not relative.parts or ".." in relative.parts:
            raise ValueError("La cartella deve essere relativa alla directory modelli")
        return value


def directory_checksum(folder: Path) -> str:
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("La cartella del modello deve essere una directory reale")
    digest = hashlib.sha256()
    entries = sorted(folder.rglob("*"))
    if any(path.is_symlink() for path in entries):
        raise ValueError("I link simbolici non sono ammessi nei modelli")
    files = [path for path in entries if path.is_file()]
    if not files:
        raise ValueError("La cartella del modello è vuota")
    for path in files:
        relative = path.relative_to(folder).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        digest.update(path.stat().st_size.to_bytes(8, "big"))
        with path.open("rb") as source:
            while chunk := source.read(1024 * 1024):
                digest.update(chunk)
    return digest.hexdigest()


def register_local_model(request: LocalModelImport, *, root: Path = Path("/models")) -> ModelRecord:
    relative = PurePosixPath(request.folder)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError("La cartella deve essere relativa alla directory modelli")
    folder = root.joinpath(*relative.parts)
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("La cartella deve restare nella directory modelli")
    checksum = directory_checksum(folder)
    local_path = PurePosixPath("/models").joinpath(relative).as_posix()
    values = request.model_dump(exclude={"folder"})
    values.update({"local_path": local_path, "checksum": checksum})
    candidate = ModelRecord(**values)
    candidate.full_clean(validate_unique=False, validate_constraints=False)
    with transaction.atomic():
        lock_key = int.from_bytes(
            hashlib.sha256(local_path.encode()).digest()[:8], "big", signed=True
        )
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_key])
        existing_records = ModelRecord.objects.select_for_update().filter(local_path=local_path)
        for existing in existing_records:
            if existing.checksum != checksum or existing.revision != request.revision:
                raise ValidationError("Il percorso appartiene a una diversa revisione del modello")
            if all(getattr(existing, field) == getattr(candidate, field) for field in values):
                return existing
        candidate.save()
        return candidate
