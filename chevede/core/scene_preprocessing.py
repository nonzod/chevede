"""Persistenza riprendibile delle scene legate a una run."""

from collections.abc import Callable
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from chevede.core.models import AnalysisRun, PipelineStep, RunVideo, Scene, SystemSetting, Video
from chevede.core.preprocessing import PreprocessFailure, _source_is_current
from chevede.core.scene_detection import (
    DetectedScene,
    SceneFailure,
    SceneSettings,
    detect_scenes,
    load_scene_settings,
)

RETRYABLE_SCENE_ERRORS = frozenset({"source_unavailable"})


def scene_dir(work_root: Path, run_id: int, video_id: int) -> Path:
    return work_root / f"run-{run_id}" / f"video-{video_id}" / "scenes"


def preprocess_scenes(
    run_id: int,
    video_id: int,
    *,
    work_root: Path | None = None,
    detect: Callable[[Path, Path, SceneSettings], list[DetectedScene]] = detect_scenes,
) -> PipelineStep:
    run = AnalysisRun.objects.get(pk=run_id)
    video = Video.objects.select_related("archive").get(pk=video_id)
    if not RunVideo.objects.filter(run_id=run_id, video_id=video_id).exists():
        raise ValidationError("Il video non appartiene alla run")
    if run.status != AnalysisRun.Status.RUNNING:
        raise ValidationError("Il preprocessing richiede una run in corso")
    root = work_root or settings.WORK_DIR
    destination = scene_dir(root, run_id, video_id)
    source = Path(video.file_path)
    retry_limit = SystemSetting.objects.get(key="retry_max_attempts").value
    with transaction.atomic():
        step, _ = PipelineStep.objects.select_for_update().get_or_create(
            run=run,
            video=video,
            name=PipelineStep.Name.PREPROCESSING,
            unit_key="scenes",
            defaults={"config_hash": run.configuration.digest},
        )
        saved = list(Scene.objects.filter(run=run, video=video))
        if (
            step.status == PipelineStep.Status.COMPLETE
            and saved
            and all((root / scene.representative_frame).is_file() for scene in saved)
            and _source_is_current(video, source)
        ):
            return step
        if step.status == PipelineStep.Status.FAILED and (
            step.error_code not in RETRYABLE_SCENE_ERRORS or step.attempts >= retry_limit
        ):
            return step
        step.status = PipelineStep.Status.RUNNING
        step.attempts += 1
        step.started_at = timezone.now()
        step.finished_at = None
        step.error_code = ""
        step.error_message = ""
        step.save()
    try:
        scene_settings = load_scene_settings(run.configuration.payload)
        if not _source_is_current(video, source):
            raise SceneFailure("source_changed")
        produced = detect(source, destination, scene_settings)
        if not produced:
            raise SceneFailure("no_scenes")
        if [item.position for item in produced] != list(range(len(produced))) or any(
            item.start_ms >= item.end_ms
            or (index > 0 and item.start_ms != produced[index - 1].end_ms)
            for index, item in enumerate(produced)
        ):
            raise SceneFailure("invalid_scene_output")
        if not _source_is_current(video, source):
            raise SceneFailure("source_changed")
        for item in produced:
            if not item.frame_path.is_file() or not item.frame_path.is_relative_to(root):
                raise SceneFailure("missing_frame_artifact")
        with transaction.atomic():
            for item in produced:
                Scene.objects.update_or_create(
                    run=run,
                    video=video,
                    position=item.position,
                    defaults={
                        "start_ms": item.start_ms,
                        "end_ms": item.end_ms,
                        "representative_frame": item.frame_path.relative_to(root).as_posix(),
                        "config_hash": run.configuration.digest,
                    },
                )
            Scene.objects.filter(run=run, video=video, position__gte=len(produced)).delete()
            step = PipelineStep.objects.select_for_update().get(pk=step.pk)
            step.status = PipelineStep.Status.COMPLETE
            step.finished_at = timezone.now()
            step.save()
        return step
    except (SceneFailure, PreprocessFailure) as error:
        with transaction.atomic():
            step = PipelineStep.objects.select_for_update().get(pk=step.pk)
            step.status = PipelineStep.Status.FAILED
            step.error_code = error.code
            step.error_message = str(error)
            step.finished_at = timezone.now()
            step.save()
        return step
