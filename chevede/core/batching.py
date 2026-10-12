"""Lotti per durata, creati una sola volta da video già preprocessati."""

import logging

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    BatchVideo,
    PipelineStep,
    SystemSetting,
    Video,
)

logger = logging.getLogger(__name__)


@transaction.atomic
def build_next_batch(run_id: int) -> AnalysisBatch | None:
    # Serializza anche chiamate dirette: due builder non possono assegnare lo stesso video.
    run = AnalysisRun.objects.select_for_update().select_related("configuration").get(pk=run_id)
    if run.status != AnalysisRun.Status.RUNNING:
        raise ValidationError("La costruzione dei lotti richiede una run in corso")
    if not run.configuration.payload["hardware"]["gpus"]:
        return None
    target_ms = round(float(SystemSetting.objects.get(key="batch_video_hours").value) * 3600000)
    audio = (
        PipelineStep.objects.filter(run=run, name="preprocessing", unit_key="audio")
        .filter(Q(status="complete") | Q(status="skipped", error_code="no_audio_stream"))
        .values("video_id")
    )
    scenes = PipelineStep.objects.filter(
        run=run, name="preprocessing", unit_key="scenes", status="complete"
    ).values("video_id")
    assigned = BatchVideo.objects.filter(batch__run=run).values("video_id")
    candidates = run.videos.filter(pk__in=audio, present=True, archive__enabled=True)
    if (
        run.configuration.payload.get("settings", {}).get("analysis_sources", {}).get("value")
        != "speech"
    ):
        candidates = candidates.filter(pk__in=scenes)
    candidates = candidates.exclude(pk__in=assigned).order_by("pk")
    selected: list[Video] = []
    duration = 0
    for video in candidates.iterator():
        length = video.technical_metadata.get("duration_ms")
        if type(length) is not int or length <= 0:
            logger.warning(
                "batch_video_duration_missing", extra={"run_id": run.pk, "video_id": video.pk}
            )
            continue
        if selected and duration + length > target_ms:
            break
        selected.append(video)
        duration += length
        if duration >= target_ms:
            break
    if not selected:
        return None
    # Un video più lungo del target rimane intero in un lotto dedicato.
    batch = AnalysisBatch.objects.create(run=run, duration_ms=duration)
    for position, video in enumerate(selected):
        BatchVideo.objects.create(batch=batch, video=video, position=position)
    logger.info("analysis_batch_created", extra={"run_id": run.pk, "batch_id": batch.pk})
    return batch
