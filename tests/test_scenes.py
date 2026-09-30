import subprocess
from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np
import pytest

from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.inventory import probe_video
from chevede.core.models import (
    AnalysisRun,
    Archive,
    HardwareProfile,
    PipelineStep,
    RunVideo,
    Scene,
    Video,
)
from chevede.core.scene_detection import (
    DetectedScene,
    SceneFailure,
    SceneSettings,
    SceneSpan,
    detect_scenes,
    load_scene_settings,
    refine_scene_spans,
)
from chevede.core.scene_preprocessing import preprocess_scenes
from chevede.core.setting_catalog import seed_system_settings
from chevede.jobs import tasks


def setup_video(source: Path) -> tuple[AnalysisRun, Video]:
    seed_system_settings()
    profile = HardwareProfile.objects.create(name="scene-test")
    snapshot = get_configuration_snapshot(
        build_configuration_payload(profile, model_records={}, prompt_versions={})
    )
    archive = Archive.objects.create(name="scene-test", mount_path="/archives/scene-test")
    source.write_bytes(b"sample video")
    stat = source.stat()
    video = Video.objects.create(
        archive=archive,
        relative_path="video.mp4",
        filename="video.mp4",
        title="Video",
        size_bytes=stat.st_size,
        modified_ns=stat.st_mtime_ns,
    )
    run = AnalysisRun.objects.create(name="scene-test", configuration=snapshot)
    RunVideo.objects.create(run=run, video=video)
    run.status = AnalysisRun.Status.RUNNING
    run.save()
    return run, video


def settings() -> SceneSettings:
    return SceneSettings(
        adaptive_threshold=3.0,
        min_duration_seconds=2.0,
        max_duration_seconds=20.0,
        merge_threshold=0.9,
        sampling_interval_seconds=5.0,
        split_similarity_threshold=0.8,
        similarity_width_px=128,
        frame_width_px=768,
        jpeg_quality=85,
    )


@pytest.mark.parametrize("rotation", [-90, 90, 180])
def test_display_rotation_matches_ffmpeg(tmp_path: Path, rotation: int) -> None:
    original = tmp_path / "original.mp4"
    rotated = tmp_path / "rotated.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=duration=1:size=160x96:rate=10",
            "-c:v",
            "libx264",
            str(original),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(original),
            "-c",
            "copy",
            "-metadata:s:v:0",
            f"rotate={rotation}",
            str(rotated),
        ],
        check=True,
        capture_output=True,
    )
    expected = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-ss",
            "0.5",
            "-i",
            str(rotated),
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "pipe:1",
        ],
        check=True,
        capture_output=True,
    )
    reference = cv2.imdecode(np.frombuffer(expected.stdout, np.uint8), cv2.IMREAD_COLOR)
    config = settings().model_copy(update={"apply_display_rotation": True})
    scenes = detect_scenes(rotated, tmp_path / "oriented", config)
    actual = cv2.imread(str(scenes[0].frame_path))
    assert actual is not None and reference is not None
    assert actual.shape == reference.shape
    assert np.abs(actual.astype(float) - reference.astype(float)).mean() < 12
    assert scenes[0].start_ms == 0
    assert scenes[-1].end_ms == 1000
    legacy = detect_scenes(rotated, tmp_path / "encoded", settings())
    encoded = cv2.imread(str(legacy[0].frame_path))
    assert encoded is not None
    assert encoded.shape == (96, 160, 3)


@pytest.mark.django_db
def test_rotation_is_versioned_and_old_snapshots_keep_encoded_orientation() -> None:
    seed_system_settings()
    profile = HardwareProfile.objects.create(name="orientation-test")
    payload = build_configuration_payload(profile, model_records={}, prompt_versions={})
    current = get_configuration_snapshot(payload)
    assert load_scene_settings(current.payload).apply_display_rotation is True
    del payload.settings["scene_apply_display_rotation"]
    legacy = get_configuration_snapshot(payload)
    assert load_scene_settings(legacy.payload).apply_display_rotation is False
    assert current.digest != legacy.digest


def test_adjacent_similar_cuts_merge_and_long_shots_split() -> None:
    spans = [SceneSpan(0, 10000), SceneSpan(10000, 30000), SceneSpan(30000, 70000)]

    def similarity(left: int, right: int) -> float:
        if left == 5000 and right == 20000:
            return 0.95
        if left == 20000 and right == 50000:
            return 0.2
        return 0.3 if 45000 <= right <= 55000 else 0.99

    result = refine_scene_spans(spans, settings(), similarity)
    assert result[0] == SceneSpan(0, 20000)
    assert result[-1].end_ms == 70000
    assert all(item.end_ms - item.start_ms <= 20000 for item in result)
    assert all(a.end_ms == b.start_ms for a, b in pairwise(result))


def test_pyav_handles_variable_frame_rate_and_corrupt_media(tmp_path: Path) -> None:
    source = tmp_path / "variable.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=duration=3:size=160x90:rate=30",
            "-vf",
            r"select=not(mod(n\,2))+not(mod(n\,5))",
            "-fps_mode",
            "vfr",
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            "0",
            "-crf",
            "45",
            str(source),
        ],
        check=True,
        capture_output=True,
    )
    scenes = detect_scenes(source, tmp_path / "frames", settings())
    assert scenes[0].start_ms == 0
    assert scenes[-1].end_ms >= 2900
    assert all(item.frame_path.is_file() for item in scenes)
    source.write_bytes(b"invalid media")
    with pytest.raises(SceneFailure, match="invalid_video"):
        detect_scenes(source, tmp_path / "corrupt-frames", settings())


@pytest.mark.django_db
def test_scenes_are_upserted_and_recovered_after_missing_frame(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "video.mp4"
    run, video = setup_video(source)
    monkeypatch.setattr(Video, "file_path", property(lambda self: str(source)))
    calls = 0

    def fake_detect(path: Path, directory: Path, config: SceneSettings) -> list[DetectedScene]:
        nonlocal calls
        calls += 1
        directory.mkdir(parents=True, exist_ok=True)
        spans = [(0, 1000), (1000, 2000)] if calls == 1 else [(0, 2000)]
        result = []
        for position, (start, end) in enumerate(spans):
            frame = directory / f"scene-{position:05d}.jpg"
            frame.write_bytes(b"jpeg")
            result.append(DetectedScene(position, start, end, frame))
        return result

    work = tmp_path / "work"
    first = preprocess_scenes(run.pk, video.pk, work_root=work, detect=fake_detect)
    second = preprocess_scenes(run.pk, video.pk, work_root=work, detect=fake_detect)
    assert first.pk == second.pk
    assert second.status == PipelineStep.Status.COMPLETE
    assert second.attempts == 1
    assert calls == 1
    saved = list(Scene.objects.filter(run=run, video=video))
    assert len(saved) == 2
    assert all(scene.config_hash == run.configuration.digest for scene in saved)
    assert all((work / scene.representative_frame).is_file() for scene in saved)

    (work / saved[0].representative_frame).unlink()
    recovered = preprocess_scenes(run.pk, video.pk, work_root=work, detect=fake_detect)
    assert recovered.status == PipelineStep.Status.COMPLETE
    assert recovered.attempts == 2
    assert calls == 2
    assert list(Scene.objects.filter(run=run, video=video).values_list("start_ms", "end_ms")) == [
        (0, 2000)
    ]
    assert source.read_bytes() == b"sample video"


@pytest.mark.django_db
def test_changed_source_cannot_publish_scenes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "video.mp4"
    run, video = setup_video(source)
    monkeypatch.setattr(Video, "file_path", property(lambda self: str(source)))

    def changed_during_detection(
        path: Path, directory: Path, config: SceneSettings
    ) -> list[DetectedScene]:
        path.write_bytes(b"changed after scan")
        directory.mkdir(parents=True, exist_ok=True)
        frame = directory / "scene-00000.jpg"
        frame.write_bytes(b"jpeg")
        return [DetectedScene(0, 0, 1000, frame)]

    step = preprocess_scenes(
        run.pk, video.pk, work_root=tmp_path / "work", detect=changed_during_detection
    )
    assert step.status == PipelineStep.Status.FAILED
    assert step.error_code == "source_changed"
    assert not Scene.objects.filter(run=run, video=video).exists()


@pytest.mark.django_db
def test_cpu_job_preprocesses_real_audio_and_scenes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "video.webm"
    run, video = setup_video(source)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=duration=3:size=160x90:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=3",
            "-shortest",
            "-c:v",
            "libvpx-vp9",
            "-b:v",
            "0",
            "-crf",
            "45",
            "-c:a",
            "libopus",
            "-y",
            str(source),
        ],
        check=True,
        capture_output=True,
    )
    stat = source.stat()
    video.size_bytes = stat.st_size
    video.modified_ns = stat.st_mtime_ns
    video.technical_metadata = probe_video(source, 30)
    video.save()
    monkeypatch.setattr(Video, "file_path", property(lambda self: str(source)))
    monkeypatch.setattr("chevede.core.scene_preprocessing.settings.WORK_DIR", tmp_path / "work")
    monkeypatch.setattr("chevede.core.preprocessing.settings.WORK_DIR", tmp_path / "work")

    first = tasks.preprocess_video(run.pk, video.pk)
    second = tasks.preprocess_video(run.pk, video.pk)
    assert first["audio_status"] == first["scene_status"] == PipelineStep.Status.COMPLETE
    assert second["audio_status"] == second["scene_status"] == PipelineStep.Status.COMPLETE
    assert Scene.objects.filter(run=run, video=video).exists()
    assert PipelineStep.objects.get(run=run, video=video, unit_key="audio").attempts == 1
    assert PipelineStep.objects.get(run=run, video=video, unit_key="scenes").attempts == 1
    assert (tmp_path / "work" / f"run-{run.pk}" / f"video-{video.pk}" / "audio.wav").is_file()
