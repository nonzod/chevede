"""Esegue un lotto phased isolato prima dell'abilitazione dei modelli."""

import os
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from chevede.core.batch_execution import execute_batch
from chevede.core.batch_runtime import ManagedBatchRuntime
from chevede.core.models import AnalysisBatch


class Command(BaseCommand):
    help = "Esegue un lotto phased di collaudo senza una verifica preventiva"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("batch_id", type=int)
        parser.add_argument("--gpu-index", type=int, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        gpu_index = options["gpu_index"]
        if os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() != str(gpu_index):
            raise CommandError("Il processo deve vedere solo la GPU fisica richiesta")
        try:
            batch = AnalysisBatch.objects.select_related("run__configuration").get(
                pk=options["batch_id"]
            )
        except AnalysisBatch.DoesNotExist as error:
            raise CommandError("Lotto non trovato") from error
        if batch.run.configuration.payload["hardware"]["strategy"] != "phased":
            raise CommandError("La run non usa la strategia phased")
        if (
            not batch.run.trial
            or batch.run.published
            or batch.status != AnalysisBatch.Status.PENDING
        ):
            raise CommandError("La prova richiede un lotto in attesa di una run non pubblicata")
        if batch.gpu_index is not None and batch.gpu_index != gpu_index:
            raise CommandError("Il lotto è assegnato a un'altra GPU")
        if AnalysisBatch.objects.filter(
            gpu_index=gpu_index, status=AnalysisBatch.Status.RUNNING
        ).exists():
            raise CommandError("Un altro lotto è in esecuzione su questa GPU")
        try:
            runtime = ManagedBatchRuntime(batch, gpu_index, require_validation=False)
            try:
                result = execute_batch(batch.pk, gpu_index, runtime)
            finally:
                runtime.close()
        except Exception as error:
            AnalysisBatch.objects.filter(pk=batch.pk).update(
                status=AnalysisBatch.Status.WITH_ERRORS,
                controller_error_code="phased_trial_failed",
                controller_error_message=str(error),
                controller_retryable=False,
                next_retry_at=None,
                finished_at=timezone.now(),
            )
            raise CommandError(f"Prova interrotta: {error}") from error
        self.stdout.write(f"Lotto {batch.pk}: {result.status}")
