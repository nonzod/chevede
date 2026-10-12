"""Creazione, assegnazione e accodamento dei lotti nella stessa transazione."""

import logging

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import transaction
from django.db.models import Sum

from chevede.core.batching import build_next_batch
from chevede.core.models import AnalysisBatch, AnalysisRun, ModelProfileValidation, SystemSetting
from chevede.core.runtime_factory import model_for_run

logger = logging.getLogger(__name__)


@transaction.atomic
def dispatch_next_batch(run_id: int) -> int | None:
    from chevede.jobs.tasks import enqueue_run_batch

    run = AnalysisRun.objects.select_for_update().select_related("configuration").get(pk=run_id)
    if run.status != "running" or run.published:
        return None
    payload = run.configuration.payload
    indices = [gpu["device_index"] for gpu in payload["hardware"]["gpus"]]
    speech_only = payload.get("settings", {}).get("analysis_sources", {}).get("value") == "speech"
    roles = {"asr", "diarization", "embedding"}
    if not speech_only:
        roles.add("visual")
    if (
        not indices
        or not roles.issubset(payload["models"])
        or (not speech_only and "visual" not in payload["prompts"])
    ):
        return None
    records = {model_for_run(run, role).pk for role in roles}
    validated = dict(
        ModelProfileValidation.objects.filter(
            model_id__in=records,
            profile_id=payload["hardware"]["profile_id"],
            enabled=True,
            benchmark_passed=True,
            measured_vram_mib__isnull=False,
        ).values_list("model_id", "measured_vram_mib")
    )
    if set(validated) != records:
        return None
    if payload["hardware"]["strategy"] == "phased":
        required = max(validated.values()) + int(
            SystemSetting.objects.get(key="gpu_memory_reserve_mib").value
        )
        indices = [
            gpu["device_index"]
            for gpu in payload["hardware"]["gpus"]
            if gpu["vram_mib"] >= required
        ]
        if not indices:
            return None
    # Riprende anche un lotto costruito manualmente ma mai assegnato.
    batch = (
        run.batches.filter(
            status="pending",
            gpu_index__isnull=True,
            pause_requested=False,
            stop_requested=False,
            controller_failures=0,
        )
        .order_by("pk")
        .first()
    )
    if batch is None:
        batch = build_next_batch(run.pk)
    if batch is None:
        return None
    load = dict(
        AnalysisBatch.objects.filter(
            gpu_index__in=indices, status__in=["pending", "running", "paused"]
        )
        .values("gpu_index")
        .annotate(total=Sum("duration_ms"))
        .values_list("gpu_index", "total")
    )
    gpu_index = min(indices, key=lambda index: (load.get(index) or 0, index))
    job_id = enqueue_run_batch(batch.pk, gpu_index)
    logger.info(
        "analysis_batch_dispatched",
        extra={
            "run_id": run.pk,
            "batch_id": batch.pk,
            "job_id": job_id,
            "gpu_index": gpu_index,
        },
    )
    return batch.pk


def dispatch_ready_batches() -> list[int]:
    """Un lotto per run a ogni giro, entro il limite configurato del passaggio."""
    remaining = int(SystemSetting.objects.get(key="batch_dispatch_limit").value)
    run_ids = list(
        AnalysisRun.objects.filter(status="running", published=False)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    dispatched = []
    while run_ids and remaining:
        ready_again = []
        for run_id in run_ids:
            if not remaining:
                break
            try:
                batch_id = dispatch_next_batch(run_id)
            except (ValueError, ValidationError, ObjectDoesNotExist) as error:
                logger.warning(
                    "batch_dispatch_rejected", extra={"run_id": run_id, "reason": str(error)}
                )
                continue
            if batch_id is not None:
                dispatched.append(batch_id)
                ready_again.append(run_id)
                remaining -= 1
        run_ids = ready_again
    return dispatched
