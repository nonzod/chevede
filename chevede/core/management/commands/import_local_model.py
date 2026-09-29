"""Accoda la registrazione offline di una cartella già copiata in ./models."""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from pydantic import ValidationError as PydanticValidationError

from chevede.core.model_import import LocalModelImport
from chevede.jobs.tasks import enqueue_local_model_import


class Command(BaseCommand):
    help = "Accoda l'importazione di una cartella modello locale sulla coda maintenance"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("metadata_file", help="File JSON con i dati del modello")

    def handle(self, *args: Any, **options: Any) -> None:
        path = Path(options["metadata_file"])
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            request = LocalModelImport.model_validate(payload)
        except (OSError, ValueError, PydanticValidationError) as error:
            raise CommandError(f"Metadati del modello non validi: {error}") from error
        job_id = enqueue_local_model_import(request.model_dump(mode="json"))
        self.stdout.write(self.style.SUCCESS(f"Importazione accodata: job {job_id}"))
