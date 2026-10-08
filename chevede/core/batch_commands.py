"""Comandi operativi autorizzati, atomici e registrati nello storico admin."""

import json
from typing import Any, Literal

from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from chevede.core.models import AnalysisBatch, AnalysisRun, PipelineStep
from chevede.jobs.batch_control import cancel_waiting_jobs, lock_batch_jobs
from chevede.jobs.tasks import enqueue_run_batch

BatchCommand = Literal["pause", "stop", "resume", "retry"]
LABELS = {
    "pause": "Sospensione richiesta",
    "stop": "Stop richiesto",
    "resume": "Ripresa richiesta",
    "retry": "Rilancio richiesto",
}


@transaction.atomic
def control_batch(batch_id: int, command: BatchCommand, *, actor: Any) -> int | None:
    if not actor.is_active or not actor.is_superuser:
        raise PermissionDenied("Solo l'amministratore può controllare i lotti")
    if command not in LABELS:
        raise ValidationError("Comando non valido")
    initial = AnalysisBatch.objects.get(pk=batch_id)
    run = AnalysisRun.objects.select_for_update().get(pk=initial.run_id)
    batch = AnalysisBatch.objects.select_for_update().get(pk=batch_id)
    if run.published or run.status != AnalysisRun.Status.RUNNING:
        raise ValidationError("Il comando richiede una run in corso non pubblicata")
    allowed = {
        "pause": {"pending", "running"},
        "stop": {"pending", "running", "paused"},
        "resume": {"paused", "stopped"},
        "retry": {"failed", "with_errors"},
    }
    if batch.status not in allowed[command]:
        raise ValidationError("Comando non applicabile allo stato del lotto")
    jobs = lock_batch_jobs(batch.pk)
    active = any(status == "doing" for _, status in jobs)
    if active and command in {"resume", "retry"}:
        raise ValidationError(
            "Attendere la conclusione del job precedente, incluso lo scaricamento dei modelli"
        )
    previous: dict[str, Any] = {
        "status": batch.status,
        "controller_failures": batch.controller_failures,
        "controller_error_code": batch.controller_error_code,
        "controller_error_message": batch.controller_error_message,
    }
    cancel_waiting_jobs(jobs)
    job_id = None
    if command in {"pause", "stop"}:
        batch.pause_requested = command == "pause"
        batch.stop_requested = command == "stop"
        if not active:
            batch.status = "paused" if command == "pause" else "stopped"
            batch.finished_at = timezone.now() if command == "stop" else None
            batch.next_retry_at = None
    else:
        batch.pause_requested = batch.stop_requested = False
        batch.status = "pending"
        batch.finished_at = batch.next_retry_at = None
        if command == "retry":
            failed = PipelineStep.objects.select_for_update().filter(
                batch=batch, status__in=["failed", "running"]
            )
            previous["units"] = list(
                failed.values(
                    "id", "name", "unit_key", "status", "attempts", "error_code", "error_message"
                )
            )
            failed.update(
                status="pending",
                attempts=0,
                retryable=False,
                next_retry_at=None,
                started_at=None,
                finished_at=None,
                error_code="",
                error_message="",
                updated_at=timezone.now(),
            )
            batch.controller_failures = 0
            batch.controller_error_code = batch.controller_error_message = ""
            batch.controller_retryable = False
    batch.save()
    if command in {"resume", "retry"} and batch.gpu_index is not None:
        job_id = enqueue_run_batch(batch.pk, batch.gpu_index)
    LogEntry.objects.create(
        user_id=actor.pk,
        content_type=ContentType.objects.get_for_model(AnalysisBatch),
        object_id=str(batch.pk),
        object_repr=str(batch)[: LogEntry._meta.get_field("object_repr").max_length],
        action_flag=CHANGE,
        change_message=f"{LABELS[command]}. Job: {job_id}. Stato precedente: {json.dumps(previous, ensure_ascii=False)}",
    )
    return job_id
