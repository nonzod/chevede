"""Pulizia riprendibile dei soli artefatti sacrificabili, dopo l'indicizzazione."""

import logging
import os
import re
import stat
from contextlib import ExitStack
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Exists, OuterRef, Q, QuerySet
from django.utils import timezone

from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    Archive,
    PipelineStep,
    Scene,
    SystemSetting,
)

logger = logging.getLogger(__name__)
TERMINAL_BATCHES = (AnalysisBatch.Status.COMPLETE, AnalysisBatch.Status.WITH_ERRORS)


def _ready(now: datetime, retry_limit: int) -> QuerySet[PipelineStep]:
    unavailable = PipelineStep.objects.filter(
        run_id=OuterRef("run_id"), video_id=OuterRef("video_id"), name="cleanup", unit_key="video"
    ).filter(
        Q(status="complete")
        | Q(attempts__gte=retry_limit)
        | Q(status="failed", retryable=False)
        | Q(next_retry_at__gt=now)
    )
    return (
        PipelineStep.objects.filter(
            name="indexed",
            unit_key="video",
            status="complete",
            batch__status__in=TERMINAL_BATCHES,
            batch__cleanup_enabled=True,
        )
        .annotate(cleanup_unavailable=Exists(unavailable))
        .filter(cleanup_unavailable=False)
    )


def _remove_artifacts(root: Path, run_id: int, video_id: int) -> None:
    relative = Path(f"run-{run_id}") / f"video-{video_id}"
    target = root.resolve() / relative
    # Anche archivi disabilitati restano rigorosamente in sola lettura.
    for mount in Archive.objects.values_list("mount_path", flat=True):
        archive = Path(mount).resolve()
        if target.is_relative_to(archive) or archive.is_relative_to(target):
            raise ValueError("L'area di pulizia si sovrappone a un archivio")
    frames = set(
        Scene.objects.filter(representative_frame__startswith=f"{relative}/").values_list(
            "representative_frame", flat=True
        )
    )
    with ExitStack() as stack:

        def directory(name: str | Path, parent: int | None = None) -> int:
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, descriptor)
            return descriptor

        def remove_matching(descriptor: int, prefix: Path, pattern: str) -> None:
            for name in os.listdir(descriptor):
                if not re.fullmatch(pattern, name) or str(prefix / name) in frames:
                    continue
                info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("Artefatto temporaneo non regolare")
                os.unlink(name, dir_fd=descriptor)

        try:
            root_fd = directory(root)
            run_fd = directory(f"run-{run_id}", root_fd)
            video_fd = directory(f"video-{video_id}", run_fd)
        except FileNotFoundError:
            return
        remove_matching(video_fd, relative, r"audio(?:-[0-9a-f]{32})?\.wav")
        try:
            scene_fd = directory("scenes", video_fd)
        except FileNotFoundError:
            return
        # Sono i JPEG provvisori prodotti prima di os.replace, non i fotogrammi finali.
        remove_matching(scene_fd, relative / "scenes", r"scene-[0-9]{5,}-[0-9a-f]{32}\.jpg")


def cleanup_batch(
    batch_id: int, *, work_root: Path | None = None, now: datetime | None = None
) -> int:
    instant = now or timezone.now()
    values = dict(
        SystemSetting.objects.filter(key__startswith="retry_").values_list("key", "value")
    )
    # Stesso ordine di lock dei comandi admin: nessun rilancio durante la pulizia.
    with transaction.atomic():
        initial = AnalysisBatch.objects.get(pk=batch_id)
        AnalysisRun.objects.select_for_update().get(pk=initial.run_id)
        batch = AnalysisBatch.objects.select_for_update().get(pk=batch_id)
        if batch.status not in TERMINAL_BATCHES or not batch.cleanup_enabled:
            return 0
        indexed = list(_ready(instant, values["retry_max_attempts"]).filter(batch=batch))
        completed = 0
        for source in indexed:
            if source.config_hash != batch.config_hash:
                continue
            step, _ = PipelineStep.objects.get_or_create(
                run_id=batch.run_id,
                video_id=source.video_id,
                name="cleanup",
                unit_key="video",
                defaults={"batch": batch, "config_hash": batch.config_hash},
            )
            step.attempts += 1
            step.started_at = instant
            step.next_retry_at = None
            try:
                _remove_artifacts(work_root or settings.WORK_DIR, batch.run_id, source.video_id)
            except (OSError, ValueError) as error:
                step.status = "failed"
                step.retryable = isinstance(error, OSError)
                step.error_code = "cleanup_io_error" if step.retryable else "unsafe_cleanup_path"
                step.error_message = str(error)
                if step.retryable and step.attempts < values["retry_max_attempts"]:
                    maximum = int(values["retry_backoff_max_seconds"])
                    delay = min(
                        values["retry_backoff_initial_seconds"]
                        * 2 ** min(step.attempts - 1, maximum.bit_length()),
                        maximum,
                    )
                    step.next_retry_at = instant + timedelta(seconds=delay)
                logger.warning(
                    "temporary_cleanup_failed",
                    extra={
                        "run_id": batch.run_id,
                        "batch_id": batch.pk,
                        "video_id": source.video_id,
                        "error_code": step.error_code,
                    },
                )
            else:
                step.status = "complete"
                step.retryable = False
                step.error_code = ""
                step.error_message = ""
                completed += 1
            step.finished_at = instant
            step.save()
        return completed


def cleanup_ready_batches(*, now: datetime | None = None) -> int:
    instant = now or timezone.now()
    retry_limit = SystemSetting.objects.get(key="retry_max_attempts").value
    limit = SystemSetting.objects.get(key="cleanup_batch_limit").value
    batches = list(
        _ready(instant, retry_limit)
        .order_by("batch_id")
        .values_list("batch_id", flat=True)
        .distinct()[:limit]
    )
    return sum(cleanup_batch(batch_id, now=instant) for batch_id in batches if batch_id is not None)
