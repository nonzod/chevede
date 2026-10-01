import pytest
from django.db import connection

from chevede.jobs.routing import worker_queues
from chevede.jobs.tasks import enqueue_gpu_probe


@pytest.mark.parametrize("index", [0, 1, 5])
def test_gpu_worker_consumes_only_its_own_queue(index: int) -> None:
    for name in ["gpu", f"gpu:{index}"]:
        assert worker_queues(
            {"CHEVEDE_WORKER_QUEUES": name, "CUDA_VISIBLE_DEVICES": str(index)}
        ) == [f"gpu:{index}"]


@pytest.mark.parametrize(
    "queues,visible", [("gpu:1", "0"), ("gpu", "0,1"), ("gpu,cpu", "0"), ("gpu", ""), ("gpu", "-1")]
)
def test_ambiguous_or_mismatched_worker_configuration_is_rejected(
    queues: str, visible: str
) -> None:
    with pytest.raises(ValueError):
        worker_queues({"CHEVEDE_WORKER_QUEUES": queues, "CUDA_VISIBLE_DEVICES": visible})


def test_cpu_and_maintenance_routing_is_independent_of_gpu_visibility() -> None:
    assert worker_queues({"CHEVEDE_WORKER_QUEUES": "cpu,maintenance"}) == ["cpu", "maintenance"]


@pytest.mark.django_db
def test_gpu_jobs_use_matching_subqueues_and_locks_in_postgres() -> None:
    for index in [0, 2]:
        job_id = enqueue_gpu_probe(index, "routing-test")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT queue_name, lock FROM procrastinate_jobs WHERE id = %s", [job_id]
            )
            assert cursor.fetchone() == (f"gpu:{index}", f"gpu:{index}")
