"""Stampa su stdout il rapporto JSON di una run per il collaudo riproducibile."""

import json
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from chevede.core.models import AnalysisRun
from chevede.core.trial_report import build_trial_report


class Command(BaseCommand):
    help = "Esporta configurazione, stati, tempi ed evidenze opzionali di una run in JSON"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("run_id", type=int)
        parser.add_argument("--include-evidence", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            report = build_trial_report(
                options["run_id"], include_evidence=options["include_evidence"]
            )
        except AnalysisRun.DoesNotExist as error:
            raise CommandError("Run non trovata") from error
        self.stdout.write(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
