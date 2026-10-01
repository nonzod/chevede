from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from chevede.jobs.tasks import enqueue_run_batch


class Command(BaseCommand):
    help = "Accoda un lotto sulla sotto-coda della GPU indicata"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("batch_id", type=int)
        parser.add_argument("--gpu-index", type=int, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        job_id = enqueue_run_batch(options["batch_id"], options["gpu_index"])
        self.stdout.write(self.style.SUCCESS(f"Lotto accodato, job {job_id}"))
