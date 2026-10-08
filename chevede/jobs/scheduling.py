"""Registrazione dei job periodici dopo l'inizializzazione di Django."""

from typing import Any

from chevede.core.models import SystemSetting
from chevede.jobs import CPU_QUEUE, MAINTENANCE_QUEUE, app
from chevede.jobs.tasks import build_ready_batches, cleanup_temporary_files, retry_stalled_jobs


def configure_periodic_tasks() -> None:
    _register(retry_stalled_jobs, "stalled-recovery", "stalled_recovery_cron", MAINTENANCE_QUEUE)
    _register(build_ready_batches, "batch-dispatch", "batch_dispatch_cron", CPU_QUEUE)
    _register(cleanup_temporary_files, "temporary-cleanup", "cleanup_cron", MAINTENANCE_QUEUE)


def _register(job: Any, identity: str, setting: str, queue: str) -> None:
    cron = str(SystemSetting.objects.get(key=setting).value)
    key = (job.name, identity)
    existing = app.periodic_registry.periodic_tasks.get(key)
    if existing is not None:
        if existing.cron != cron:
            raise ValueError("La pianificazione richiede il riavvio del worker")
        return
    task: Any = app.periodic_registry.register_task(
        job,
        cron=cron,
        periodic_id=identity,
        configure_kwargs={"queue": queue},
    )
    # La proprietà costruisce croniter e rifiuta espressioni non valide all'avvio.
    try:
        _ = task.croniter
    except ValueError:
        app.periodic_registry.periodic_tasks.pop(key, None)
        raise
