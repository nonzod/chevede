"""Preprocessing CPU riprendibile: artefatti solo nell'area di lavoro."""

import os
import subprocess
import uuid
from collections.abc import Callable
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from chevede.core.models import AnalysisRun, PipelineStep, RunVideo, SystemSetting, Video


class PreprocessFailure(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


RETRYABLE_PREPROCESS_ERRORS = frozenset(
    {"ffmpeg_timeout", "io_error", "source_unavailable", "missing_audio_artifact"}
)


def audio_path(work_root: Path, run_id: int, video_id: int) -> Path:
    return work_root / f"run-{run_id}" / f"video-{video_id}" / "audio.wav"


def extract_audio(source: Path, destination: Path, timeout_seconds: int) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f"audio-{uuid.uuid4().hex}.wav")
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(source),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-c:a",
                "pcm_s16le",
                str(temporary),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )
        if result.returncode != 0 or not temporary.is_file() or temporary.stat().st_size == 0:
            raise PreprocessFailure("invalid_audio")
        os.replace(temporary, destination)
    except subprocess.TimeoutExpired as error:
        raise PreprocessFailure("ffmpeg_timeout") from error
    except OSError as error:
        raise PreprocessFailure("io_error") from error
    finally:
        temporary.unlink(missing_ok=True)


def _source_is_current(video: Video, source: Path) -> bool:
    try:
        stat = source.stat()
    except OSError as error:
        raise PreprocessFailure("source_unavailable") from error
    return video.size_bytes == stat.st_size and video.modified_ns == stat.st_mtime_ns


def preprocess_audio(
    run_id: int,
    video_id: int,
    *,
    work_root: Path | None = None,
    extract: Callable[[Path, Path, int], None] = extract_audio,
) -> PipelineStep:
    run = AnalysisRun.objects.get(pk=run_id)
    video = Video.objects.select_related("archive").get(pk=video_id)
    if not RunVideo.objects.filter(run_id=run_id, video_id=video_id).exists():
        raise ValidationError("Il video non appartiene alla run")
    if run.status != AnalysisRun.Status.RUNNING:
        raise ValidationError("Il preprocessing richiede una run in corso")
    timeout = SystemSetting.objects.get(key="preprocess_ffmpeg_timeout_seconds").value
    retry_limit = SystemSetting.objects.get(key="retry_max_attempts").value
    destination = audio_path(work_root or settings.WORK_DIR, run_id, video_id)
    source = Path(video.file_path)
    with transaction.atomic():
        step, _ = PipelineStep.objects.select_for_update().get_or_create(
            run=run,
            video=video,
            name=PipelineStep.Name.PREPROCESSING,
            unit_key="audio",
            defaults={"config_hash": run.configuration.digest},
        )
        if (
            step.status == PipelineStep.Status.COMPLETE
            and PipelineStep.objects.filter(
                run=run,
                video=video,
                name="indexed",
                unit_key="video",
                status="complete",
                config_hash=run.configuration.digest,
            ).exists()
        ):
            return step
        if (
            step.status == PipelineStep.Status.COMPLETE
            and destination.is_file()
            and _source_is_current(video, source)
        ):
            return step
        if step.status == PipelineStep.Status.SKIPPED and step.error_code == "no_audio_stream":
            return step
        if step.status == PipelineStep.Status.FAILED and (
            step.error_code in {"invalid_audio", "source_changed"} or step.attempts >= retry_limit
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
        if not _source_is_current(video, source):
            raise PreprocessFailure("source_changed")
        if not any(
            stream.get("codec_type") == "audio"
            for stream in video.technical_metadata.get("streams", [])
        ):
            raise PreprocessFailure("no_audio_stream")
        extract(source, destination, timeout)
        if not destination.is_file() or destination.stat().st_size == 0:
            raise PreprocessFailure("missing_audio_artifact")
        if not _source_is_current(video, source):
            destination.unlink(missing_ok=True)
            raise PreprocessFailure("source_changed")
    except PreprocessFailure as error:
        with transaction.atomic():
            step = PipelineStep.objects.select_for_update().get(pk=step.pk)
            step.status = (
                PipelineStep.Status.SKIPPED
                if error.code == "no_audio_stream"
                else PipelineStep.Status.FAILED
            )
            step.error_code = error.code
            step.error_message = str(error)
            step.finished_at = timezone.now()
            step.save()
        return step
    with transaction.atomic():
        step = PipelineStep.objects.select_for_update().get(pk=step.pk)
        step.status = PipelineStep.Status.COMPLETE
        step.finished_at = timezone.now()
        step.save()
    return step
