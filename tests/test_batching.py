import pytest

from chevede.core.batching import build_next_batch
from chevede.core.models import (
    AnalysisRun,
    Archive,
    BatchVideo,
    HardwareGpu,
    HardwareProfile,
    PipelineStep,
    SystemSetting,
    Video,
)
from chevede.core.run_service import create_analysis_run
from chevede.core.setting_catalog import seed_system_settings


def fixture(gpus: int = 1, *, sources: str = "full") -> tuple[AnalysisRun, list[Video]]:
    seed_system_settings()
    setting = SystemSetting.objects.get(key="batch_video_hours")
    setting.value = 1.0
    setting.save()
    source_setting = SystemSetting.objects.get(key="analysis_sources")
    source_setting.value = sources
    source_setting.save()
    profile = HardwareProfile.objects.create(name="batch-profile")
    for index in range(gpus):
        HardwareGpu.objects.create(profile=profile, device_index=index, vram_mib=1000 * (index + 1))
    archive = Archive.objects.create(name="sample", mount_path="/archives/sample")
    videos = [
        Video.objects.create(
            archive=archive,
            filename=f"{index}.mp4",
            relative_path=f"{index}.mp4",
            title=str(index),
            technical_metadata={"duration_ms": duration},
        )
        for index, duration in enumerate([1800000, 1800000, 7200000, 600000])
    ]
    run = create_analysis_run(
        "batch-test",
        profile,
        model_records={},
        prompt_versions={},
        video_ids=[video.pk for video in videos],
    )
    run.status = "running"
    run.save()
    for video in videos:
        for unit in ["audio", "scenes"]:
            PipelineStep.objects.create(
                run=run, video=video, name="preprocessing", unit_key=unit, status="complete"
            )
    return run, videos


@pytest.mark.django_db
@pytest.mark.parametrize("gpus", [1, 3])
def test_batches_by_duration_are_idempotent_and_preserve_long_files(gpus: int) -> None:
    run, videos = fixture(gpus)
    first = build_next_batch(run.pk)
    assert first is not None
    assert first.duration_ms == 3600000
    assert list(first.batch_videos.values_list("video_id", flat=True)) == [
        video.pk for video in videos[:2]
    ]
    second = build_next_batch(run.pk)
    assert second is not None
    assert second.duration_ms == 7200000
    third = build_next_batch(run.pk)
    assert third is not None and third.duration_ms == 600000
    assert build_next_batch(run.pk) is None
    assert BatchVideo.objects.count() == 4
    assert first.config_hash == run.configuration.digest
    assert first.gpu_index is None


@pytest.mark.django_db
def test_zero_gpu_keeps_preprocessed_videos_available_without_creating_batches() -> None:
    run, _ = fixture(0)
    assert build_next_batch(run.pk) is None
    assert not run.batches.exists()


@pytest.mark.django_db
def test_builder_skips_incomplete_missing_and_invalid_duration_but_accepts_no_audio() -> None:
    run, videos = fixture()
    PipelineStep.objects.filter(run=run, video=videos[0], unit_key="scenes").update(status="failed")
    videos[1].present = False
    videos[1].save()
    videos[2].technical_metadata = {"duration_ms": "unknown"}
    videos[2].save()
    PipelineStep.objects.filter(run=run, video=videos[3], unit_key="audio").update(
        status="skipped", error_code="no_audio_stream"
    )
    batch = build_next_batch(run.pk)
    assert batch is not None
    assert list(batch.batch_videos.values_list("video_id", flat=True)) == [videos[3].pk]


@pytest.mark.django_db
def test_speech_batch_needs_audio_but_not_scenes() -> None:
    run, videos = fixture(sources="speech")
    PipelineStep.objects.filter(run=run, unit_key="scenes").delete()

    batch = build_next_batch(run.pk)

    assert batch is not None
    assert list(batch.batch_videos.values_list("video_id", flat=True)) == [
        videos[0].pk,
        videos[1].pk,
    ]
