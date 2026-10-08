from pathlib import Path
from typing import Any

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.urls import reverse
from test_batch_execution import Runtime, prepared

from chevede.core import batch_commands, batch_execution
from chevede.core.batch_commands import control_batch
from chevede.core.batch_execution import execute_batch
from chevede.core.models import AnalysisBatch, PipelineStep
from chevede.jobs.tasks import enqueue_run_batch


def administrator() -> Any:
    return get_user_model().objects.create_superuser(
        username="operator", password="test", email="operator@example.test"
    )


def job_status(job_id: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute("SELECT status FROM procrastinate_jobs WHERE id = %s", [job_id])
        return str(cursor.fetchone()[0])


@pytest.mark.django_db
def test_pause_cancels_pending_job_and_resume_enqueues_once_with_audit(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    actor = administrator()
    original = enqueue_run_batch(batch.pk, 3)
    control_batch(batch.pk, "pause", actor=actor)
    batch.refresh_from_db()
    assert batch.status == "paused" and batch.pause_requested
    assert job_status(original) == "cancelled"
    resumed = control_batch(batch.pk, "resume", actor=actor)
    assert resumed is not None and resumed != original
    assert job_status(resumed) == "todo"
    with pytest.raises(ValidationError):
        control_batch(batch.pk, "resume", actor=actor)
    assert LogEntry.objects.filter(object_id=str(batch.pk)).count() == 2


@pytest.mark.django_db
def test_active_stop_is_a_flag_and_resume_waits_for_job_exit(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    actor = administrator()
    job = enqueue_run_batch(batch.pk, 3)
    with connection.cursor() as cursor:
        cursor.execute("UPDATE procrastinate_jobs SET status = 'doing' WHERE id = %s", [job])
    AnalysisBatch.objects.filter(pk=batch.pk).update(status="running")
    control_batch(batch.pk, "stop", actor=actor)
    batch.refresh_from_db()
    assert batch.status == "running" and batch.stop_requested
    assert job_status(job) == "doing"
    AnalysisBatch.objects.filter(pk=batch.pk).update(status="stopped")
    with pytest.raises(ValidationError, match="conclusione"):
        control_batch(batch.pk, "resume", actor=actor)


@pytest.mark.django_db
def test_retry_resets_failed_units_preserves_completed_units_and_finishes(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    actor = administrator()
    first = Runtime()
    first.failures["diarization"] = ValueError("invalid turns")
    assert execute_batch(batch.pk, 3, first, work_root=tmp_path).status == "with_errors"
    asr = PipelineStep.objects.get(batch=batch, unit_key="asr")
    failed = PipelineStep.objects.get(batch=batch, status="failed")
    control_batch(batch.pk, "retry", actor=actor)
    asr.refresh_from_db()
    failed.refresh_from_db()
    assert asr.status == "complete" and asr.attempts == 1
    assert failed.status == "pending" and failed.attempts == 0
    assert "invalid turns" in LogEntry.objects.get(object_id=str(batch.pk)).change_message
    resumed = Runtime()
    assert execute_batch(batch.pk, 3, resumed, work_root=tmp_path).status == "complete"
    assert "asr" not in resumed.calls


@pytest.mark.django_db
def test_failed_enqueue_rolls_back_control_state_and_audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path)
    actor = administrator()
    original_job = enqueue_run_batch(batch.pk, 3)
    AnalysisBatch.objects.filter(pk=batch.pk).update(
        status="paused", pause_requested=True, gpu_index=3
    )

    def fail(*args: Any) -> int:
        raise RuntimeError("queue unavailable")

    monkeypatch.setattr(batch_commands, "enqueue_run_batch", fail)
    with pytest.raises(RuntimeError, match="queue unavailable"):
        control_batch(batch.pk, "resume", actor=actor)
    batch.refresh_from_db()
    assert batch.status == "paused" and batch.pause_requested
    assert not LogEntry.objects.filter(object_id=str(batch.pk)).exists()
    assert job_status(original_job) == "todo"


@pytest.mark.django_db
def test_staff_and_inactive_superusers_cannot_control_batches(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    staff = get_user_model().objects.create_user(username="staff", is_staff=True)
    root = administrator()
    root.is_active = False
    root.save()
    for actor in [staff, root]:
        with pytest.raises(PermissionDenied):
            control_batch(batch.pk, "stop", actor=actor)
    batch.refresh_from_db()
    assert not batch.stop_requested


@pytest.mark.django_db
def test_admin_action_is_available_only_to_superuser(tmp_path: Path, client: Any) -> None:
    batch, _ = prepared(tmp_path)
    actor = administrator()
    url = reverse("admin:core_analysisbatch_changelist")
    client.force_login(actor)
    response = client.post(
        url, {"action": "pause_selected", "_selected_action": str(batch.pk), "index": "0"}
    )
    assert response.status_code == 302
    batch.refresh_from_db()
    assert batch.status == "paused"
    staff = get_user_model().objects.create_user(username="staff", is_staff=True)
    staff.user_permissions.add(Permission.objects.get(codename="view_analysisbatch"))
    client.force_login(staff)
    response = client.post(
        url, {"action": "resume_selected", "_selected_action": str(batch.pk), "index": "0"}
    )
    assert response.status_code in {200, 302, 403}
    batch.refresh_from_db()
    assert batch.status == "paused"


@pytest.mark.django_db
def test_final_save_does_not_overwrite_a_control_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path)
    original = batch_execution.mark_video_indexed

    def index_and_request(batch_id: int, video_id: int) -> PipelineStep:
        result = original(batch_id, video_id)
        AnalysisBatch.objects.filter(pk=batch_id).update(stop_requested=True)
        return result

    monkeypatch.setattr(batch_execution, "mark_video_indexed", index_and_request)
    execute_batch(batch.pk, 3, Runtime(), work_root=tmp_path)
    batch.refresh_from_db()
    assert batch.stop_requested


@pytest.mark.django_db
def test_pause_command_is_observed_after_current_unit_is_saved(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    actor = administrator()
    job = enqueue_run_batch(batch.pk, 3)
    with connection.cursor() as cursor:
        cursor.execute("UPDATE procrastinate_jobs SET status = 'doing' WHERE id = %s", [job])
    runtime = Runtime()
    runtime.after_call = lambda _: control_batch(batch.pk, "pause", actor=actor)
    result = execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert result.status == "paused"
    assert PipelineStep.objects.get(batch=batch, unit_key="asr").status == "complete"
    assert runtime.events[-1] == "unload:asr"
    with connection.cursor() as cursor:
        cursor.execute("UPDATE procrastinate_jobs SET status = 'succeeded' WHERE id = %s", [job])
    control_batch(batch.pk, "resume", actor=actor)
    resumed = Runtime()
    assert execute_batch(batch.pk, 3, resumed, work_root=tmp_path).status == "complete"
    assert "asr" not in resumed.calls


@pytest.mark.django_db
def test_published_run_cannot_be_retried(tmp_path: Path) -> None:
    from chevede.core.run_service import publish_analysis_run

    batch, _ = prepared(tmp_path)
    actor = administrator()
    execute_batch(batch.pk, 3, Runtime(), work_root=tmp_path)
    publish_analysis_run(batch.run_id)
    with pytest.raises(ValidationError, match="non pubblicata"):
        control_batch(batch.pk, "retry", actor=actor)
    assert not LogEntry.objects.filter(object_id=str(batch.pk)).exists()


@pytest.mark.django_db
def test_controller_retry_resets_interrupted_units_and_preserves_error_history(
    tmp_path: Path,
) -> None:
    batch, video = prepared(tmp_path)
    actor = administrator()
    AnalysisBatch.objects.filter(pk=batch.pk).update(
        status="failed",
        gpu_index=3,
        controller_failures=3,
        controller_error_code="runtime_error",
        controller_error_message="load failed",
    )
    step = PipelineStep.objects.create(
        run=batch.run,
        video=video,
        batch=batch,
        name="audio",
        unit_key="asr",
        status="running",
        attempts=3,
    )
    control_batch(batch.pk, "retry", actor=actor)
    batch.refresh_from_db()
    step.refresh_from_db()
    assert batch.status == "pending" and batch.controller_failures == 0
    assert step.status == "pending" and step.attempts == 0
    assert "load failed" in LogEntry.objects.get(object_id=str(batch.pk)).change_message
