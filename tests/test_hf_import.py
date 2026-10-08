import json
import subprocess
import sys
import types
from io import StringIO
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from pydantic import ValidationError as PydanticValidationError

from chevede.core.hf_download import main as download_main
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
def test_hf_import_allows_public_repository_without_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed_system_settings()

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        payload = json.loads(str(kwargs["input"]))
        assert payload["token_file"] is None
        (Path(payload["staging"]) / "weights.bin").write_bytes(b"weights")
        return subprocess.CompletedProcess(
            "fake-download", 0, json.dumps({"revision": "a" * 40}), ""
        )

    monkeypatch.setattr("chevede.core.hf_import.subprocess.run", fake_run)
    record = import_huggingface_model(request(), root=tmp_path, token_file=tmp_path / "missing")
    assert record.revision == "a" * 40


def test_hf_import_rejects_unsafe_request() -> None:
    with pytest.raises(PydanticValidationError):
        request(folder="../outside")
    with pytest.raises(PydanticValidationError):
        request(repo_id="bad-repo")


def test_public_download_disables_implicit_huggingface_token(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[dict[str, object]] = []

    class FakeApi:
        def model_info(self, repo_id: str, **kwargs: object) -> object:
            calls.append({"repo_id": repo_id, **kwargs})
            return types.SimpleNamespace(sha="a" * 40)

    def fake_snapshot(repo_id: str, **kwargs: object) -> None:
        calls.append({"repo_id": repo_id, **kwargs})

    monkeypatch.setitem(
        sys.modules,
        "huggingface_hub",
        types.SimpleNamespace(HfApi=FakeApi, snapshot_download=fake_snapshot),
    )
    monkeypatch.setattr(
        sys,
        "stdin",
        StringIO(
            json.dumps(
                {
                    "repo_id": "example/model",
                    "revision": "main",
                    "staging": str(tmp_path),
                    "token_file": None,
                    "timeout": 10,
                    "max_workers": 2,
                }
            )
        ),
    )
    download_main()
    assert calls[0]["token"] is False
    assert calls[1]["token"] is False
    assert calls[1]["revision"] == "a" * 40
