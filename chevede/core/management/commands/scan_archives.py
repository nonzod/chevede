"""Accoda la scansione degli archivi abilitati sulla coda CPU."""

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from chevede.core.models import Archive
from chevede.jobs.tasks import enqueue_archive_scan


class Command(BaseCommand):
    help = "Accoda la scansione di tutti gli archivi abilitati o di uno specifico archivio"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--archive-id", type=int, help="ID dell'archivio da scansionare")

    def handle(self, *args: Any, **options: Any) -> None:
        archives = Archive.objects.filter(enabled=True).order_by("pk")
        archive_id = options["archive_id"]
        if archive_id is not None:
            archives = archives.filter(pk=archive_id)
            if not archives.exists():
                raise CommandError("Archivio non trovato o disabilitato")
        queued = 0
        for archive in archives:
            job_id = enqueue_archive_scan(archive.pk)
            self.stdout.write(f"{archive.name}: job {job_id}")
            queued += 1
        self.stdout.write(self.style.SUCCESS(f"Scansioni accodate: {queued}"))
