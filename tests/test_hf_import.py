import json
import subprocess
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from pydantic import ValidationError as PydanticValidationError

from chevede.core.hf_import import HuggingFaceModelImport, import_huggingface_model
from chevede.core.models import ModelRecord
from chevede.core.setting_catalog import seed_system_settings


def request(**changes: object) -> HuggingFaceModelImport:
    data: dict[str, object] = {
        "repo_id": "example/model",
        "requested_revision": "main",
        "folder": "example/model",
        "name": "Modello remoto",
        "type": "asr",
        "runtime": "faster_whisper",
        "license_name": "Licenza dichiarata",
    }
    data.update(changes)
    return HuggingFaceModelImport.model_validate(data)


@pytest.mark.django_db
def test_hf_import_uses_child_and_registers_fixed_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed_system_settings()
    secret = tmp_path / "token"
    secret.write_text("private-token", encoding="utf-8")
    calls: list[dict[str, object]] = []

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        payload = json.loads(str(kwargs["input"]))
        calls.append(payload)
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "0"  # type: ignore[index]
        assert "private-token" not in str(kwargs)
        staging = Path(payload["staging"])
        (staging / "weights.bin").write_bytes(b"weights")
        return subprocess.CompletedProcess(
            "fake-download", 0, json.dumps({"revision": "a" * 40}), ""
        )

    monkeypatch.setattr("chevede.core.hf_import.subprocess.run", fake_run)
    record = import_huggingface_model(request(), root=tmp_path, token_file=secret)
    assert record.revision == "a" * 40
    assert record.local_path == "/models/example/model"
    assert record.checksum
    assert ModelRecord.objects.count() == 1
    assert not record.profile_validations.exists()
    assert len(calls) == 1
    with pytest.raises(ValidationError, match="esiste"):
        import_huggingface_model(request(), root=tmp_path, token_file=secret)


@pytest.mark.django_db
def test_hf_import_requires_secret_and_safe_destination(tmp_path: Path) -> None:
    seed_system_settings()
    with pytest.raises(ValidationError, match="Token"):
        import_huggingface_model(request(), root=tmp_path, token_file=tmp_path / "missing")
    with pytest.raises(PydanticValidationError):
        request(folder="../outside")
    with pytest.raises(PydanticValidationError):
        request(repo_id="bad-repo")
