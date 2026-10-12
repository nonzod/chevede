"""Controllore di lotto; il chiamante deve possedere il lock di coda gpu:<n>."""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, ExitStack
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from chevede.adapters.runtime import AnalysisFailure
from chevede.adapters.vllm import VllmFailure
from chevede.core.analysis_operations import diarize_video, embed_video, transcribe_video
from chevede.core.analysis_storage import (
    VisualDescription,
    _step,
    mark_video_indexed,
    save_scene_description,
)
from chevede.core.models import AnalysisBatch, AnalysisRun, PipelineStep, Scene, SystemSetting
from chevede.core.temporary_cleanup import cleanup_batch

logger = logging.getLogger(__name__)


class PhaseRuntime(Protocol):
    device: str

    def phase(self, role: str) -> AbstractContextManager[Any]: ...


def _control(batch: AnalysisBatch) -> bool:
    batch.refresh_from_db(fields=["pause_requested", "stop_requested"])
    if not batch.pause_requested and not batch.stop_requested:
        return False
    batch.status = (
        AnalysisBatch.Status.STOPPED if batch.stop_requested else AnalysisBatch.Status.PAUSED
    )
    batch.finished_at = timezone.now() if batch.stop_requested else None
    batch.save(update_fields=["status", "finished_at"])
    return True


@transaction.atomic
def _claim(batch_id: int, gpu_index: int) -> AnalysisBatch:
    initial = AnalysisBatch.objects.get(pk=batch_id)
    run = AnalysisRun.objects.select_for_update().get(pk=initial.run_id)
    batch = (
        AnalysisBatch.objects.select_for_update()
        .select_related("run__configuration")
        .get(pk=batch_id)
    )
    if batch.status in {AnalysisBatch.Status.COMPLETE, AnalysisBatch.Status.WITH_ERRORS}:
        return batch
    if run.status != AnalysisRun.Status.RUNNING or run.published:
        raise ValidationError("Il lotto richiede una run in corso non pubblicata")
    configured = {item["device_index"] for item in run.configuration.payload["hardware"]["gpus"]}
    if type(gpu_index) is not int or gpu_index not in configured:
        raise ValidationError("La GPU non appartiene al profilo della run")
    if batch.gpu_index is not None and batch.gpu_index != gpu_index:
        raise ValidationError("Il lotto è assegnato a un'altra GPU")
    batch.gpu_index = gpu_index
    batch.status = AnalysisBatch.Status.RUNNING
    batch.started_at = batch.started_at or timezone.now()
    batch.finished_at = None
    batch.next_retry_at = None
    if batch.cleanup_enabled is None:
        batch.cleanup_enabled = SystemSetting.objects.get(key="cleanup_temporary_files").value
    batch.save(
        update_fields=[
            "gpu_index",
            "status",
            "started_at",
            "finished_at",
            "next_retry_at",
            "cleanup_enabled",
        ]
    )
    return batch


@transaction.atomic
def _prepare(
    batch: AnalysisBatch, video_id: int, name: str, unit: str, now: datetime
) -> tuple[PipelineStep, bool]:
    step = _step(batch.pk, video_id, name, unit)
    if step.status == PipelineStep.Status.COMPLETE:
        return step, False
    limit = int(SystemSetting.objects.get(key="retry_max_attempts").value)
    if step.status == PipelineStep.Status.RUNNING and step.attempts >= limit:
        step.status = PipelineStep.Status.FAILED
        step.error_code = "interrupted_attempt_limit"
        step.retryable = False
        step.next_retry_at = None
        step.finished_at = now
        step.save()
        return step, False
    if step.status == PipelineStep.Status.FAILED and (
        not step.retryable
        or step.attempts >= limit
        or (step.next_retry_at is not None and now < step.next_retry_at)
    ):
        return step, False
    step.status = PipelineStep.Status.RUNNING
    step.attempts += 1
    step.started_at = now
    step.finished_at = None
    step.next_retry_at = None
    step.save()
    return step, True


def _fail(step: PipelineStep, error: Exception, now: datetime) -> None:
    retryable = isinstance(error, (AnalysisFailure, VllmFailure)) and error.retryable
    values = dict(
        SystemSetting.objects.filter(key__startswith="retry_").values_list("key", "value")
    )
    step.status = PipelineStep.Status.FAILED
    step.error_code = getattr(error, "code", "invalid_analysis_output")
    step.error_message = str(error)
    step.retryable = retryable
    step.finished_at = now
    if retryable and step.attempts < values["retry_max_attempts"]:
        maximum = int(values["retry_backoff_max_seconds"])
        initial = int(values["retry_backoff_initial_seconds"])
        delay = min(initial * (2 ** min(step.attempts - 1, maximum.bit_length())), maximum)
        step.next_retry_at = now + timedelta(seconds=delay)
    else:
        step.next_retry_at = None
    step.save()
    logger.warning(
        "analysis_unit_failed",
        extra={
            "run_id": step.run_id,
            "video_id": step.video_id,
            "batch_id": step.batch_id,
            "error_code": step.error_code,
        },
    )


def _visual(
    batch: AnalysisBatch, video_id: int, scene: Scene, client: Any, work_root: Path
) -> PipelineStep:
    frame = (work_root / scene.representative_frame).resolve()
    if not frame.is_relative_to(work_root.resolve()) or not frame.is_file():
        raise AnalysisFailure("missing_scene_frame", retryable=True)
    output = client.describe(
        "",  # Le istruzioni visive sono nel prompt di sistema versionato della run.
        VisualDescription,
        [frame],
    )
    return save_scene_description(batch.pk, video_id, scene.pk, output)


def execute_batch(
    batch_id: int,
    gpu_index: int,
    runtime: PhaseRuntime,
    *,
    work_root: Path | None = None,
    clock: Callable[[], datetime] = timezone.now,
) -> AnalysisBatch:
    batch = _claim(batch_id, gpu_index)
    if batch.status in {AnalysisBatch.Status.COMPLETE, AnalysisBatch.Status.WITH_ERRORS}:
        cleanup_batch(batch.pk, work_root=work_root)
        return batch
    if _control(batch):
        return batch
    work = work_root or settings.WORK_DIR
    videos = list(batch.batch_videos.order_by("position").values_list("video_id", flat=True))
    if not videos:
        raise ValidationError("Il lotto non contiene video")
    blocked: set[int] = set()
    phases = [
        ("asr", "audio", "asr"),
        ("diarization", "audio", "video"),
        ("embedding", "transcript_embedding", "video"),
        ("visual", "visual", "scene"),
        ("embedding", "visual_embedding", "video"),
    ]
    if (
        batch.run.configuration.payload.get("settings", {}).get("analysis_sources", {}).get("value")
        == "speech"
    ):
        phases = phases[:3]
    for role, name, unit_kind in phases:
        with ExitStack() as stack:
            adapter: Any = None
            for video_id in videos:
                if _control(batch):
                    return batch
                if video_id in blocked:
                    continue
                scenes: list[Scene | None] = (
                    list(
                        Scene.objects.filter(run=batch.run, video_id=video_id).order_by("position")
                    )
                    if unit_kind == "scene"
                    else [None]
                )
                for scene in scenes:
                    if _control(batch):
                        return batch
                    unit = f"scene:{scene.pk}" if scene is not None else unit_kind
                    step, run = _prepare(batch, video_id, name, unit, clock())
                    if not run:
                        if step.status != PipelineStep.Status.COMPLETE:
                            blocked.add(video_id)
                            break
                        continue
                    try:
                        if adapter is None:
                            adapter = stack.enter_context(runtime.phase(role))
                        if name == "audio" and unit_kind == "asr":
                            result = transcribe_video(batch, video_id, adapter, work_root=work)
                            # Il caso senza audio completa il passo aggregato, non invoca ASR.
                            if result.unit_key != "asr":
                                step.status = PipelineStep.Status.COMPLETE
                                step.finished_at = clock()
                                step.save()
                        elif name == "audio":
                            diarize_video(batch, video_id, adapter, work_root=work)
                        elif name == "transcript_embedding":
                            embed_video(
                                batch, video_id, "transcript", adapter, device=runtime.device
                            )
                        elif scene is not None:
                            _visual(batch, video_id, scene, adapter, work)
                        else:
                            embed_video(batch, video_id, "visual", adapter, device=runtime.device)
                    except (AnalysisFailure, VllmFailure, ValidationError, ValueError) as error:
                        _fail(step, error, clock())
                        blocked.add(video_id)
                        break
    for video_id in videos:
        if _control(batch):
            return batch
        if video_id not in blocked:
            step, run = _prepare(batch, video_id, "indexed", "video", clock())
            if not run and step.status != PipelineStep.Status.COMPLETE:
                blocked.add(video_id)
            if run:
                try:
                    mark_video_indexed(batch.pk, video_id)
                except (ValidationError, ValueError) as error:
                    _fail(step, error, clock())
                    blocked.add(video_id)
    retries = PipelineStep.objects.filter(
        batch=batch, status="failed", retryable=True, next_retry_at__isnull=False
    ).order_by("next_retry_at")
    next_retry = retries.first()
    batch.next_retry_at = next_retry.next_retry_at if next_retry is not None else None
    batch.status = (
        AnalysisBatch.Status.PENDING
        if next_retry is not None
        else AnalysisBatch.Status.WITH_ERRORS
        if blocked
        else AnalysisBatch.Status.COMPLETE
    )
    batch.finished_at = None if next_retry is not None else clock()
    batch.save(update_fields=["status", "finished_at", "next_retry_at"])
    if batch.status == AnalysisBatch.Status.COMPLETE:
        with transaction.atomic():
            run = AnalysisRun.objects.select_for_update().get(pk=batch.run_id)
            selected = set(run.run_videos.values_list("video_id", flat=True))
            indexed = set(
                PipelineStep.objects.filter(
                    run=run,
                    name="indexed",
                    unit_key="video",
                    status="complete",
                    config_hash=batch.config_hash,
                ).values_list("video_id", flat=True)
            )
            if selected and selected == indexed:
                run.status = AnalysisRun.Status.COMPLETE
                run.save()
    cleanup_batch(batch.pk, work_root=work, now=clock())
    return batch
