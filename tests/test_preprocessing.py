from pathlib import Path
from types import SimpleNamespace

import pytest

from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import (
    AnalysisRun,
    Archive,
    HardwareProfile,
    PipelineStep,
    RunVideo,
    Scene,
    SystemSetting,
    Video,
)
from chevede.core.preprocessing import PreprocessFailure, audio_path, preprocess_audio
from chevede.core.setting_catalog import seed_system_settings
from chevede.jobs import tasks


def setup_video(source: Path, *, audio: bool = True) -> tuple[AnalysisRun, Video]:
    seed_system_settings()
    profile = HardwareProfile.objects.create(name="test")
    snapshot = get_configuration_snapshot(
        build_configuration_payload(profile, model_records={}, prompt_versions={})
    )
    archive = Archive.objects.create(name="test", mount_path="/archives/test")
    source.write_bytes(b"sample video")
    stat = source.stat()
    video = Video.objects.create(
        archive=archive,
        relative_path="video.mp4",
        filename="video.mp4",
        title="Video",
        size_bytes=stat.st_size,
        modified_ns=stat.st_mtime_ns,
        technical_metadata={
            "streams": [{"codec_type": "video"}, *([{"codec_type": "audio"}] if audio else [])]
        },
    )
    run = AnalysisRun.objects.create(name="test", configuration=snapshot)
    RunVideo.objects.create(run=run, video=video)
    run.status = AnalysisRun.Status.RUNNING
    run.save()
    return run, video


@pytest.mark.django_db
def test_audio_preprocessing_is_idempotent_and_stays_in_work_area(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "video.mp4"
    run, video = setup_video(source)
    monkeypatch.setattr(Video, "file_path", property(lambda self: str(source)))
    calls = 0

    def fake_extract(path: Path, destination: Path, timeout: int) -> None:
        nonlocal calls
        calls += 1
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"RIFF test")

    first = preprocess_audio(run.pk, video.pk, work_root=tmp_path / "work", extract=fake_extract)
    second = preprocess_audio(run.pk, video.pk, work_root=tmp_path / "work", extract=fake_extract)
    assert first.pk == second.pk
    assert second.status == PipelineStep.Status.COMPLETE
    assert second.attempts == 1
    assert calls == 1
    assert audio_path(tmp_path / "work", run.pk, video.pk).read_bytes() == b"RIFF test"
    assert source.read_bytes() == b"sample video"


@pytest.mark.django_db
def test_audio_failure_retries_only_transient_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "video.mp4"
    run, video = setup_video(source)
    monkeypatch.setattr(Video, "file_path", property(lambda self: str(source)))
    attempts = 0

    def flaky(path: Path, destination: Path, timeout: int) -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise PreprocessFailure("ffmpeg_timeout")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"RIFF test")

    failed = preprocess_audio(run.pk, video.pk, work_root=tmp_path / "work", extract=flaky)
    assert failed.status == PipelineStep.Status.FAILED
    assert failed.error_code == "ffmpeg_timeout"
    completed = preprocess_audio(run.pk, video.pk, work_root=tmp_path / "work", extract=flaky)
    assert completed.status == PipelineStep.Status.COMPLETE
    assert completed.attempts == 2
    assert attempts == 2


@pytest.mark.django_db
def test_no_audio_is_terminal_and_scene_tracks_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "video.mp4"
    run, video = setup_video(source, audio=False)
    monkeypatch.setattr(Video, "file_path", property(lambda self: str(source)))
    first = preprocess_audio(run.pk, video.pk, work_root=tmp_path / "work")
    second = preprocess_audio(run.pk, video.pk, work_root=tmp_path / "work")
    assert first.pk == second.pk
    assert second.attempts == 1
    assert second.status == PipelineStep.Status.SKIPPED
    assert second.error_code == "no_audio_stream"
    scene = Scene.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=0,
        end_ms=1000,
        representative_frame="run-1/video-1/scene-0.jpg",
    )
    assert scene.config_hash == run.configuration.digest
    assert SystemSetting.objects.get(key="preprocess_ffmpeg_timeout_seconds").effect == "immediate"


@pytest.mark.django_db
def test_transient_audio_job_schedules_bounded_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    seed_system_settings()
    scheduled: list[dict[str, object]] = []
    monkeypatch.setattr(
        "chevede.core.preprocessing.preprocess_audio",
        lambda run_id, video_id: SimpleNamespace(
            pk=7, status=PipelineStep.Status.FAILED, error_code="ffmpeg_timeout", attempts=1
        ),
    )

    class Deferrer:
        def defer(self, **kwargs: int) -> int:
            scheduled.append(dict(kwargs))
            return 42

    def configure(**kwargs: object) -> Deferrer:
        scheduled.append(kwargs)
        return Deferrer()

    monkeypatch.setattr(tasks.preprocess_video_audio, "configure", configure)
    result = tasks.preprocess_video_audio(3, 5)
    assert result["retry_job_id"] == 42
    assert scheduled == [
        {"lock": "preprocess:3:5", "schedule_in": {"seconds": 30}},
        {"run_id": 3, "video_id": 5},
    ]
