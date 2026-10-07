"""Registrazione dei job periodici dopo l'inizializzazione di Django."""

from chevede.core.models import SystemSetting
from chevede.jobs import MAINTENANCE_QUEUE, app
from chevede.jobs.tasks import retry_stalled_jobs


def configure_periodic_tasks() -> None:
    cron = str(SystemSetting.objects.get(key="stalled_recovery_cron").value)
    identity = "stalled-recovery"
    key = (retry_stalled_jobs.name, identity)
    existing = app.periodic_registry.periodic_tasks.get(key)
    if existing is not None:
        if existing.cron != cron:
            raise ValueError("La pianificazione richiede il riavvio del worker")
        return
    task = app.periodic_registry.register_task(
        retry_stalled_jobs,
        cron=cron,
        periodic_id=identity,
        configure_kwargs={"queue": MAINTENANCE_QUEUE},
    )
    # La proprietà costruisce croniter e rifiuta espressioni non valide all'avvio.
    try:
        _ = task.croniter
    except ValueError:
        app.periodic_registry.periodic_tasks.pop(key, None)
        raise
