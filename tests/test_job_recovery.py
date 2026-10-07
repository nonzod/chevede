from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.utils import timezone

from chevede.core.models import SystemSetting
from chevede.core.setting_catalog import seed_system_settings
from chevede.jobs import app
from chevede.jobs.scheduling import configure_periodic_tasks
from chevede.jobs.tasks import enqueue_gpu_probe, retry_stalled_jobs


def stalled_job(*, age: int | None, attempts: int = 0, abort: bool = False, gpu: int = 3) -> int:
    job_id = enqueue_gpu_probe(gpu, "recovery")
    with connection.cursor() as cursor:
        worker_id = None
        if age is not None:
            cursor.execute(
                "INSERT INTO procrastinate_workers (last_heartbeat) VALUES (%s) RETURNING id",
                [timezone.now() - timedelta(seconds=age)],
            )
            worker_id = cursor.fetchone()[0]
        cursor.execute(
            "UPDATE procrastinate_jobs SET status = 'doing', worker_id = %s, "
            "attempts = %s, abort_requested = %s WHERE id = %s",
            [worker_id, attempts, abort, job_id],
        )
    return job_id


def state(job_id: int) -> tuple[Any, ...]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT status, attempts, queue_name, lock, scheduled_at "
            "FROM procrastinate_jobs WHERE id = %s",
            [job_id],
        )
        return tuple(cursor.fetchone())


@pytest.mark.django_db
@pytest.mark.parametrize("age", [None, 121])
def test_recovery_preserves_gpu_route_and_uses_backoff_once(age: int | None) -> None:
    seed_system_settings()
    job_id = stalled_job(age=age)
    before = timezone.now()
    assert retry_stalled_jobs()["retried"] == 1
    status, attempts, queue, lock, scheduled = state(job_id)
    assert (status, attempts, queue, lock) == ("todo", 1, "gpu:3", "gpu:3")
    assert before + timedelta(seconds=30) <= scheduled <= timezone.now() + timedelta(seconds=30)
    assert retry_stalled_jobs()["retried"] == 0


@pytest.mark.django_db
def test_live_worker_and_terminal_job_are_not_retried() -> None:
    seed_system_settings()
    live = stalled_job(age=1)
    finished = stalled_job(age=None, gpu=4)
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE procrastinate_jobs SET status = 'succeeded' WHERE id = %s", [finished]
        )
    assert retry_stalled_jobs()["retried"] == 0
    assert state(live)[0] == "doing"
    assert state(finished)[0] == "succeeded"


@pytest.mark.django_db
def test_repeated_worker_crashes_exhaust_attempt_limit() -> None:
    seed_system_settings()
    job_id = stalled_job(age=None, attempts=2)
    assert retry_stalled_jobs()["exhausted"] == 1
    assert state(job_id)[:2] == ("failed", 3)


@pytest.mark.django_db
def test_abort_is_respected_without_requeueing() -> None:
    seed_system_settings()
    job_id = stalled_job(age=None, abort=True)
    assert retry_stalled_jobs()["aborted"] == 1
    assert state(job_id)[0] == "aborted"


@pytest.mark.django_db
def test_periodic_registration_is_idempotent_without_self_blocking_lock() -> None:
    seed_system_settings()
    key = (retry_stalled_jobs.name, "stalled-recovery")
    previous = app.periodic_registry.periodic_tasks.pop(key, None)
    try:
        configure_periodic_tasks()
        configure_periodic_tasks()
        periodic = app.periodic_registry.periodic_tasks[key]
        assert periodic.cron == "*/2 * * * *"
        assert periodic.configure_kwargs == {"queue": "maintenance"}
        setting = SystemSetting.objects.get(key="stalled_recovery_cron")
        setting.value = "*/5 * * * *"
        setting.save()
        with pytest.raises(ValueError, match="riavvio"):
            configure_periodic_tasks()
    finally:
        app.periodic_registry.periodic_tasks.pop(key, None)
        if previous is not None:
            app.periodic_registry.periodic_tasks[key] = previous


@pytest.mark.django_db
def test_recovery_batch_size_is_respected_and_remaining_jobs_are_recovered_next_time() -> None:
    seed_system_settings()
    setting = SystemSetting.objects.get(key="stalled_recovery_batch_size")
    setting.value = 1
    setting.save()
    first = stalled_job(age=None, gpu=0)
    second = stalled_job(age=None, gpu=2)
    assert retry_stalled_jobs()["retried"] == 1
    assert state(first)[0] == "todo"
    assert state(second)[0] == "doing"
    assert retry_stalled_jobs()["retried"] == 1
    assert state(second)[0] == "todo"


@pytest.mark.django_db
def test_gpu_batch_with_mismatched_queue_is_failed_instead_of_retried() -> None:
    seed_system_settings()
    job_id = stalled_job(age=None)
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE procrastinate_jobs SET task_name = %s, queue_name = %s WHERE id = %s",
            ["chevede.jobs.tasks.run_batch", "gpu:0", job_id],
        )
    assert retry_stalled_jobs()["exhausted"] == 1
    assert state(job_id)[0] == "failed"


@pytest.mark.django_db
def test_a_stalled_recovery_task_can_itself_be_recovered() -> None:
    seed_system_settings()
    job_id = retry_stalled_jobs.defer(timestamp=0)
    with connection.cursor() as cursor:
        cursor.execute("UPDATE procrastinate_jobs SET status = 'doing' WHERE id = %s", [job_id])
    assert retry_stalled_jobs()["retried"] == 1
    assert state(job_id)[0] == "todo"
    assert state(job_id)[3] is None


@pytest.mark.django_db(transaction=True)
def test_recovery_skips_rows_locked_by_another_transaction() -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    from django.db import connections, transaction

    seed_system_settings()
    first = stalled_job(age=None, gpu=0)
    second = stalled_job(age=None, gpu=1)
    acquired, release = Event(), Event()

    def hold_row() -> None:
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM procrastinate_jobs WHERE id = %s FOR UPDATE", [first]
                )
                acquired.set()
                assert release.wait(timeout=10)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(hold_row)
        try:
            assert acquired.wait(timeout=10)
            assert retry_stalled_jobs()["retried"] == 1
            assert state(first)[0] == "doing"
            assert state(second)[0] == "todo"
        finally:
            release.set()
        future.result(timeout=10)
    assert retry_stalled_jobs()["retried"] == 1


@pytest.mark.django_db
def test_invalid_periodic_schedule_is_rejected_without_leaving_registration() -> None:
    seed_system_settings()
    setting = SystemSetting.objects.get(key="stalled_recovery_cron")
    setting.value = "invalid cron"
    setting.save()
    key = (retry_stalled_jobs.name, "stalled-recovery")
    previous = app.periodic_registry.periodic_tasks.pop(key, None)
    try:
        with pytest.raises(ValueError):
            configure_periodic_tasks()
        assert key not in app.periodic_registry.periodic_tasks
    finally:
        if previous is not None:
            app.periodic_registry.periodic_tasks[key] = previous
