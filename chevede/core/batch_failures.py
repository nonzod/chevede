"""Errori del controllore distinti dagli errori delle singole unità."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from chevede.adapters.runtime import AnalysisFailure
from chevede.adapters.vllm import VllmFailure
from chevede.core.models import AnalysisBatch, SystemSetting


@transaction.atomic
def record_controller_failure(batch_id: int, error: Exception) -> AnalysisBatch:
    batch = AnalysisBatch.objects.select_for_update().get(pk=batch_id)
    values = dict(
        SystemSetting.objects.filter(key__startswith="retry_").values_list("key", "value")
    )
    batch.controller_failures += 1
    batch.controller_error_code = getattr(error, "code", "controller_error")
    batch.controller_error_message = str(error)
    batch.controller_retryable = (
        isinstance(error, (AnalysisFailure, VllmFailure)) and error.retryable
    )
    batch.next_retry_at = None
    batch.finished_at = timezone.now()
    batch.status = AnalysisBatch.Status.FAILED
    if batch.controller_retryable and batch.controller_failures < values["retry_max_attempts"]:
        maximum = int(values["retry_backoff_max_seconds"])
        delay = min(
            int(values["retry_backoff_initial_seconds"])
            * 2 ** min(batch.controller_failures - 1, maximum.bit_length()),
            maximum,
        )
        batch.next_retry_at = timezone.now() + timedelta(seconds=delay)
        batch.finished_at = None
        batch.status = AnalysisBatch.Status.PENDING
    batch.save()
    return batch
