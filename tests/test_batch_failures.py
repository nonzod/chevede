from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from test_batch_execution import Runtime, prepared

from chevede.adapters.runtime import AnalysisFailure
from chevede.core import batch_runtime
from chevede.core.models import AnalysisBatch, PipelineStep
from chevede.jobs.tasks import run_batch


@pytest.mark.django_db
def test_transient_initialization_failure_records_error_and_schedules_same_gpu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    def fail(*args: Any) -> None:
        raise AnalysisFailure("vllm_control_unavailable", retryable=True)

    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", fail)
    response = run_batch(batch.pk, 3)
    batch.refresh_from_db()
    assert batch.status == "pending" and batch.controller_failures == 1
    assert batch.controller_retryable
    assert batch.controller_error_code == "vllm_control_unavailable"
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT queue_name, lock, scheduled_at FROM procrastinate_jobs WHERE id = %s",
            [response["retry_job_id"]],
        )
        assert cursor.fetchone() == ("gpu:3", "gpu:3", batch.next_retry_at)
    assert not PipelineStep.objects.filter(batch=batch).exists()
    # Un doppione anticipato non ricarica i modelli né incrementa i tentativi.
    assert "retry_job_id" not in run_batch(batch.pk, 3)
    batch.refresh_from_db()
    assert batch.controller_failures == 1


@pytest.mark.django_db
@pytest.mark.parametrize("error", [ValueError("invalid configuration"), RuntimeError("unexpected")])
def test_non_transient_controller_error_is_saved_and_propagated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    batch, _ = prepared(tmp_path)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    def fail(*args: Any) -> None:
        raise error

    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", fail)
    with pytest.raises(type(error)):
        run_batch(batch.pk, 3)
    batch.refresh_from_db()
    assert batch.status == "failed"
    assert batch.next_retry_at is None and not batch.controller_retryable
    assert batch.controller_error_message == str(error)


@pytest.mark.django_db
def test_transient_controller_failures_exhaust_configured_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    def fail(*args: Any) -> None:
        raise AnalysisFailure("vllm_control_unavailable", retryable=True)

    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", fail)
    for _ in range(2):
        run_batch(batch.pk, 3)
        AnalysisBatch.objects.filter(pk=batch.pk).update(next_retry_at=timezone.now())
    with pytest.raises(AnalysisFailure):
        run_batch(batch.pk, 3)
    batch.refresh_from_db()
    assert batch.status == "failed" and batch.controller_failures == 3
    assert batch.next_retry_at is None


@pytest.mark.django_db
def test_exit_failure_preserves_completed_units_and_resume_finishes_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    batch, _ = prepared(tmp_path)
    settings.WORK_DIR = tmp_path
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    class FailingExit(Runtime):
        closed = False

        @contextmanager
        def phase(self, role: str) -> Iterator[Any]:
            with super().phase(role) as adapter:
                yield adapter
            if role == "visual":
                raise AnalysisFailure("vllm_control_unavailable", retryable=True)

        def close(self) -> None:
            self.closed = True

    runtime = FailingExit()
    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", lambda *args: runtime)
    assert run_batch(batch.pk, 3)["status"] == "pending"
    assert runtime.closed
    assert PipelineStep.objects.filter(batch=batch, name="visual", status="complete").count() == 2
    resumed = Runtime()
    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", lambda *args: resumed)
    AnalysisBatch.objects.filter(pk=batch.pk).update(next_retry_at=timezone.now())
    assert run_batch(batch.pk, 3)["status"] == "complete"
    assert resumed.calls == ["embedding"]
    batch.refresh_from_db()
    assert batch.controller_error_code == "" and batch.controller_failures == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "flag,status", [("stop_requested", "stopped"), ("pause_requested", "paused")]
)
def test_control_request_prevents_runtime_initialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flag: str, status: str
) -> None:
    batch, _ = prepared(tmp_path)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")
    AnalysisBatch.objects.filter(pk=batch.pk).update(**{flag: True})

    def forbidden(*args: Any) -> None:
        pytest.fail("runtime loaded after stop/pause")

    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", forbidden)
    assert run_batch(batch.pk, 3)["status"] == status
    batch.refresh_from_db()
    assert (batch.finished_at is not None) == (status == "stopped")


@pytest.mark.django_db
def test_retry_and_batch_state_rollback_together_with_worker_connector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from typing import cast

    from django.db import transaction

    from chevede.jobs import app

    batch, _ = prepared(tmp_path)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    def fail(*args: Any) -> None:
        raise AnalysisFailure("vllm_control_unavailable", retryable=True)

    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", fail)
    connector = cast(Any, app.connector).get_worker_connector()
    job_id = None
    with app.replace_connector(connector):
        with pytest.raises(RuntimeError, match="rollback"), transaction.atomic():
            response = run_batch(batch.pk, 3)
            job_id = response["retry_job_id"]
            raise RuntimeError("rollback")
        assert app.connector is connector
    batch.refresh_from_db()
    assert batch.controller_failures == 0
    assert batch.controller_error_code == ""
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM procrastinate_jobs WHERE id = %s", [job_id])
        assert cursor.fetchone()[0] == 0
