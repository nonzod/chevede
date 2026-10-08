"""Controllo dei job di un lotto usando la stessa transazione Django."""

import json

from django.db import connection
from procrastinate import sql


def lock_batch_jobs(batch_id: int) -> list[tuple[int, str]]:
    if not connection.in_atomic_block:
        raise RuntimeError("Il controllo della coda richiede una transazione")
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, status FROM procrastinate_jobs "
            "WHERE task_name = %s AND args @> %s::jsonb "
            "AND status IN ('todo', 'doing') ORDER BY id FOR UPDATE",
            ["chevede.jobs.tasks.run_batch", json.dumps({"batch_id": batch_id})],
        )
        return [(row[0], row[1]) for row in cursor.fetchall()]


def cancel_waiting_jobs(jobs: list[tuple[int, str]]) -> None:
    if not connection.in_atomic_block:
        raise RuntimeError("Il controllo della coda richiede una transazione")
    with connection.cursor() as cursor:
        for job_id, status in jobs:
            if status == "todo":
                cursor.execute(
                    sql.queries["cancel_job"],
                    {"job_id": job_id, "abort": False, "delete_job": False},
                )
