from pathlib import Path

import pytest
from django.core.exceptions import ValidationError

from chevede.core.model_import import LocalModelImport, directory_checksum, register_local_model
from chevede.core.models import ModelRecord


def request(**changes: object) -> LocalModelImport:
    data: dict[str, object] = {
        "name": "Modello di prova",
        "type": "asr",
        "runtime": "faster_whisper",
        "folder": "example",
        "revision": "revision-one",
        "license_name": "Licenza dichiarata",
    }
    data.update(changes)
    return LocalModelImport.model_validate(data)


@pytest.mark.django_db
def test_local_import_is_idempotent_and_rejects_changed_contents(tmp_path: Path) -> None:
    folder = tmp_path / "example"
    folder.mkdir()
    (folder / "weights.bin").write_bytes(b"first revision")
    first = register_local_model(request(), root=tmp_path)
    repeated = register_local_model(request(), root=tmp_path)
    assert first.pk == repeated.pk
    assert first.checksum == directory_checksum(folder)
    assert not first.profile_validations.exists()

    (folder / "weights.bin").write_bytes(b"second revision")
    with pytest.raises(ValidationError, match="diversa revisione"):
        register_local_model(request(), root=tmp_path)
    assert ModelRecord.objects.count() == 1


@pytest.mark.django_db
def test_local_import_versions_runtime_parameters_without_copying_weights(tmp_path: Path) -> None:
    folder = tmp_path / "example"
    folder.mkdir()
    (folder / "weights.bin").write_bytes(b"same snapshot")
    base = request(type="vlm", runtime="vllm")
    tuned = request(
        type="vlm",
        runtime="vllm",
        runtime_parameters={
            "gpu_memory_utilization": 0.8,
            "max_model_len": 4096,
            "max_num_seqs": 1,
        },
    )

    first = register_local_model(base, root=tmp_path)
    second = register_local_model(tuned, root=tmp_path)

    assert first.pk != second.pk
    assert first.local_path == second.local_path
    assert first.checksum == second.checksum
    assert register_local_model(tuned, root=tmp_path).pk == second.pk


def test_local_import_rejects_unsafe_folders(tmp_path: Path) -> None:
    folder = tmp_path / "example"
    folder.mkdir()
    (folder / "weights.bin").write_bytes(b"weights")
    (folder / "outside").symlink_to(tmp_path)
    with pytest.raises(ValueError, match="link simbolici"):
        register_local_model(request(), root=tmp_path)
    with pytest.raises(ValueError, match="relativa"):
        register_local_model(request(folder="../other"), root=tmp_path)
