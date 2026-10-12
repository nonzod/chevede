from typing import Any

import pytest
from django.db import connection
from django.utils import timezone
from test_analysis_storage import fixture

from chevede.core.configuration import (
    ConfigurationPayload,
    GpuSnapshot,
    PromptSnapshot,
    SettingSnapshot,
)
from chevede.core.configuration_service import get_configuration_snapshot
from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    ModelProfileValidation,
    PipelineStep,
    PromptVersion,
    RunVideo,
    SystemSetting,
    Video,
)
from chevede.jobs import tasks
from chevede.jobs.dispatching import dispatch_next_batch, dispatch_ready_batches


def ready_run(gpus: int = 3, capacities: list[int] | None = None) -> AnalysisRun:
    user, original, video, _, _ = fixture()
    payload = ConfigurationPayload.model_validate(original.run.configuration.payload)
    payload.hardware.gpus = [
        GpuSnapshot(device_index=index * 2, vram_mib=capacities[index] if capacities else 10000)
        for index in range(gpus)
    ]
    prompt = PromptVersion.objects.create(
        name="visual", version=1, template="Descrivi solo ciò che si vede."
    )
    payload.prompts["visual"] = PromptSnapshot(
        record_id=prompt.pk, version=1, checksum=prompt.checksum
    )
    now = timezone.now()
    for reference in payload.models.values():
        ModelProfileValidation.objects.create(
            model_id=reference.record_id,
            profile_id=payload.hardware.profile_id,
            enabled=True,
            benchmark_passed=True,
            measured_vram_mib=500,
            benchmarked_at=now,
            license_reviewed_by=user,
            license_reviewed_at=now,
            activated_by=user,
            activated_at=now,
        )
    setting = SystemSetting.objects.get(key="batch_video_hours")
    setting.value = 1.0
    setting.save()
    run = AnalysisRun.objects.create(
        name="dispatch", configuration=get_configuration_snapshot(payload)
    )
    for index in range(3):
        item = Video.objects.create(
            archive=video.archive,
            title=f"Dispatch {index}",
            filename=f"dispatch-{index}.mp4",
            relative_path=f"dispatch-{index}.mp4",
            technical_metadata={"duration_ms": 3600000},
        )
        RunVideo.objects.create(run=run, video=item)
        for unit in ["audio", "scenes"]:
            PipelineStep.objects.create(
                run=run, video=item, name="preprocessing", unit_key=unit, status="complete"
            )
    run.status = "running"
    run.save()
    return run


def queued_batches() -> list[tuple[Any, ...]]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT queue_name, lock FROM procrastinate_jobs WHERE task_name = %s ORDER BY id",
            [tasks.run_batch.name],
        )
        return cursor.fetchall()


@pytest.mark.django_db
@pytest.mark.parametrize("gpus", [0, 1, 3])
def test_periodic_dispatch_assigns_gpu_queues_and_is_idempotent(gpus: int) -> None:
    run = ready_run(gpus)
    batch_ids = tasks.build_ready_batches()
    assert len(batch_ids) == (3 if gpus else 0)
    assert list(run.batches.order_by("pk").values_list("gpu_index", flat=True)) == (
        [0, 2, 4] if gpus == 3 else [0, 0, 0] if gpus == 1 else []
    )
    assert all(queue == lock for queue, lock in queued_batches())
    assert tasks.build_ready_batches() == []
    assert len(queued_batches()) == len(batch_ids)


@pytest.mark.django_db
def test_unvalidated_models_and_incomplete_preprocessing_are_not_dispatched() -> None:
    run = ready_run()
    ModelProfileValidation.objects.update(enabled=False)
    assert dispatch_next_batch(run.pk) is None
    ModelProfileValidation.objects.update(enabled=True)
    PipelineStep.objects.filter(run=run, unit_key="scenes").update(status="failed")
    assert dispatch_ready_batches() == []
    assert not run.batches.exists()


@pytest.mark.django_db
def test_speech_dispatch_does_not_require_visual_model_or_scene_preprocessing() -> None:
    run = ready_run()
    payload = ConfigurationPayload.model_validate(run.configuration.payload)
    payload.settings["analysis_sources"] = SettingSnapshot(version=2, value="speech")
    payload.models.pop("visual")
    payload.prompts.pop("visual")
    # La run è immutabile dopo la creazione: costruire una nuova run con lo snapshot parlato.
    speech_run = AnalysisRun.objects.create(
        name="speech-dispatch", configuration=get_configuration_snapshot(payload)
    )
    for item in run.videos.all():
        RunVideo.objects.create(run=speech_run, video=item)
        PipelineStep.objects.create(
            run=speech_run, video=item, name="preprocessing", unit_key="audio", status="complete"
        )
    speech_run.status = "running"
    speech_run.save()

    assert dispatch_next_batch(speech_run.pk) is not None


@pytest.mark.django_db
def test_dispatch_rolls_back_new_batch_and_assignment_if_enqueue_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = ready_run()

    def fail(*args: Any, **kwargs: Any) -> int:
        raise RuntimeError("enqueue failed")

    monkeypatch.setattr(tasks, "_defer_batch", fail)
    with pytest.raises(RuntimeError, match="enqueue failed"):
        dispatch_next_batch(run.pk)
    assert not run.batches.exists()
    assert queued_batches() == []


@pytest.mark.django_db
def test_dispatch_respects_limit_and_recovers_manually_built_batch() -> None:
    from chevede.core.batching import build_next_batch

    run = ready_run()
    batch = build_next_batch(run.pk)
    assert batch is not None
    setting = SystemSetting.objects.get(key="batch_dispatch_limit")
    setting.value = 1
    setting.save()
    assert dispatch_ready_batches() == [batch.pk]
    batch.refresh_from_db()
    assert batch.gpu_index == 0
    assert len(dispatch_ready_batches()) == 1
    assert len(queued_batches()) == 2


@pytest.mark.django_db
def test_dispatch_keeps_stop_and_pause_requests_on_unassigned_batches() -> None:
    from chevede.core.batching import build_next_batch

    run = ready_run()
    first, second = build_next_batch(run.pk), build_next_batch(run.pk)
    assert first is not None and second is not None
    AnalysisBatch.objects.filter(pk=first.pk).update(pause_requested=True)
    AnalysisBatch.objects.filter(pk=second.pk).update(stop_requested=True)
    assert len(dispatch_ready_batches()) == 1
    assert list(
        run.batches.filter(pk__in=[first.pk, second.pk]).values_list("gpu_index", flat=True)
    ) == [None, None]


@pytest.mark.django_db(transaction=True)
def test_concurrent_dispatchers_do_not_duplicate_video_assignments() -> None:
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    run = ready_run()

    def dispatch() -> int | None:
        try:
            return dispatch_next_batch(run.pk)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(lambda _: dispatch(), range(6)))
    assigned = [pk for pk in results if pk is not None]
    assert len(assigned) == len(set(assigned)) == 3
    assert run.batches.count() == len(queued_batches()) == 3


@pytest.mark.django_db
def test_periodic_dispatch_is_registered_on_cpu_and_is_repeatable() -> None:
    from chevede.jobs import app
    from chevede.jobs.scheduling import configure_periodic_tasks

    ready_run()
    previous = dict(app.periodic_registry.periodic_tasks)
    app.periodic_registry.periodic_tasks.clear()
    try:
        configure_periodic_tasks()
        configure_periodic_tasks()
        periodic = app.periodic_registry.periodic_tasks[
            (tasks.build_ready_batches.name, "batch-dispatch")
        ]
        assert periodic.cron == "*/2 * * * *"
        assert periodic.configure_kwargs == {"queue": "cpu"}
    finally:
        app.periodic_registry.periodic_tasks.clear()
        app.periodic_registry.periodic_tasks.update(previous)


@pytest.mark.django_db
def test_dispatch_does_not_process_completed_runs() -> None:
    run = ready_run()
    AnalysisRun.objects.filter(pk=run.pk).update(status="complete")
    assert dispatch_next_batch(run.pk) is None
    assert tasks.build_ready_batches() == []
    assert queued_batches() == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    "capacities,expected", [([500, 10000, 10000], [2, 4, 2]), ([500, 500, 500], [])]
)
def test_dispatch_uses_profile_capacity_and_measured_memory_reserve(
    capacities: list[int], expected: list[int]
) -> None:
    run = ready_run(capacities=capacities)
    dispatch_ready_batches()
    assert list(run.batches.order_by("pk").values_list("gpu_index", flat=True)) == expected
