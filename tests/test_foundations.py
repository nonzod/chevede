import json
import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from chevede.jobs.tasks import enqueue_gpu_probe
from chevede.logging import JsonFormatter
from chevede.settings import BootstrapSettings


def test_bootstrap_rejects_invalid_database_port() -> None:
    with pytest.raises(ValidationError):
        BootstrapSettings.model_validate(
            {
                "secret_key": "a" * 32,
                "database_name": "chevede",
                "database_user": "chevede",
                "database_password": "local-test-only",
                "database_host": "localhost",
                "database_port": 0,
                "allowed_hosts": ["localhost"],
                "work_dir": Path("/tmp"),
            }
        )


def test_json_log_always_has_correlation_fields() -> None:
    record = logging.makeLogRecord({"name": "chevede.test", "levelno": 20, "msg": "ok"})
    data = json.loads(JsonFormatter().format(record))
    assert data["message"] == "ok"
    assert {key: data[key] for key in ("video_id", "run_id", "batch_id", "job_id")} == {
        "video_id": None,
        "run_id": None,
        "batch_id": None,
        "job_id": None,
    }


@pytest.mark.parametrize("gpu_index", [-1, True])
def test_gpu_probe_rejects_invalid_index(gpu_index: int) -> None:
    with pytest.raises(ValueError, match="indice GPU"):
        enqueue_gpu_probe(gpu_index, "test")
