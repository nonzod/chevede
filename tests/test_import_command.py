import json
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from chevede.core.management.commands import import_local_model


def test_local_import_command_validates_and_enqueues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = tmp_path / "metadata.json"
    metadata.write_text(
        json.dumps(
            {
                "name": "Example",
                "type": "asr",
                "runtime": "faster_whisper",
                "folder": "example",
                "revision": "revision-one",
                "license_name": "Example license",
            }
        ),
        encoding="utf-8",
    )
    queued: list[dict[str, object]] = []

    def enqueue(payload: dict[str, object]) -> int:
        queued.append(payload)
        return 42

    monkeypatch.setattr(import_local_model, "enqueue_local_model_import", enqueue)
    call_command("import_local_model", str(metadata))
    assert queued[0]["folder"] == "example"

    invalid = json.loads(metadata.read_text(encoding="utf-8"))
    invalid["folder"] = "../outside"
    metadata.write_text(json.dumps(invalid), encoding="utf-8")
    with pytest.raises(CommandError):
        call_command("import_local_model", str(metadata))
    assert len(queued) == 1
