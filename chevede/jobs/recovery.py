"""Recupero atomico dei job interrotti, usando heartbeat e funzioni Procrastinate."""

import json
import logging
from datetime import timedelta
from functools import lru_cache

from django.db import connection, transaction
from django.utils import timezone
from procrastinate import sql

from chevede.core.models import AnalysisBatch, SystemSetting
from chevede.jobs.routing import gpu_queue_name

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def stalled_timeout() -> int:
    """Il valore viene fissato all'avvio del worker, come dichiarato nel catalogo."""
    return int(SystemSetting.objects.get(key="worker_stalled_timeout_seconds").value)


def recover_stalled_jobs() -> dict[str, int]:
    values = dict(SystemSetting.objects.values_list("key", "value"))
    threshold = stalled_timeout()
    limit = int(values["retry_max_attempts"])
    initial = int(values["retry_backoff_initial_seconds"])
    maximum = int(values["retry_backoff_max_seconds"])
    counts = {"retried": 0, "exhausted": 0, "aborted": 0, "skipped": 0}
    # La stessa transazione blocca la selezione e la transizione ufficiale di coda.
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(
            sql.queries["select_stalled_jobs_by_heartbeat"]
            + " ORDER BY job.id LIMIT %(limit)s FOR UPDATE OF job SKIP LOCKED",
            {
                "queue": None,
                "task_name": None,
                "seconds_since_heartbeat": threshold,
                "limit": int(values["stalled_recovery_batch_size"]),
            },
        )
        columns = [column.name for column in cursor.description or []]
        candidates = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
        for job in candidates:
            if isinstance(job["args"], str):
                job["args"] = json.loads(job["args"])
            job_id = job["id"]
            if job["worker_id"] is not None:
                cursor.execute(
                    "SELECT last_heartbeat FROM procrastinate_workers WHERE id = %s FOR UPDATE",
                    [job["worker_id"]],
                )
                worker = cursor.fetchone()
                if worker and worker[0] >= timezone.now() - timedelta(seconds=threshold):
                    counts["skipped"] += 1
                    continue
            cursor.execute("SELECT abort_requested FROM procrastinate_jobs WHERE id = %s", [job_id])
            abort = cursor.fetchone()[0]
            invalid_routing = False
            if job["task_name"] == "chevede.jobs.tasks.run_batch":
                try:
                    queue = gpu_queue_name(job["args"].get("gpu_index"))
                    invalid_routing = job["queue_name"] != queue or job["lock"] != queue
                except (TypeError, ValueError):
                    invalid_routing = True
            if abort or invalid_routing or job["attempts"] + 1 >= limit:
                cursor.execute(
                    sql.queries["finish_job"],
                    {
                        "job_id": job_id,
                        "status": "aborted" if abort else "failed",
                        "delete_job": False,
                    },
                )
                outcome = "aborted" if abort else "exhausted"
                if job["task_name"] == "chevede.jobs.tasks.run_batch":
                    AnalysisBatch.objects.filter(
                        pk=job["args"].get("batch_id"), status__in=["pending", "running"]
                    ).update(status="failed", finished_at=timezone.now(), next_retry_at=None)
            else:
                delay = min(initial * 2 ** min(job["attempts"], maximum.bit_length()), maximum)
                cursor.execute(
                    sql.queries["retry_job"],
                    {
                        "job_id": job_id,
                        "retry_at": timezone.now() + timedelta(seconds=delay),
                        "new_priority": None,
                        "new_queue_name": None,
                        "new_lock": None,
                    },
                )
                outcome = "retried"
            counts[outcome] += 1
            logger.warning(
                "stalled_job_recovered",
                extra={
                    "job_id": job_id,
                    "batch_id": job["args"].get("batch_id"),
                    "run_id": job["args"].get("run_id"),
                    "video_id": job["args"].get("video_id"),
                    "recovery_outcome": outcome,
                },
            )
    return counts
