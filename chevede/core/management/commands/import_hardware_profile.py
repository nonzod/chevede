"""Importa un profilo hardware locale, senza sovrascrivere profili esistenti."""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from pydantic import ValidationError

from chevede.core.models import HardwareGpu, HardwareProfile
from chevede.core.profile_schema import load_hardware_profile


class Command(BaseCommand):
    help = "Importa un nuovo profilo hardware da JSON"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("path", type=Path)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            data = load_hardware_profile(options["path"])
        except (OSError, ValidationError) as exc:
            raise CommandError(f"Profilo non valido: {exc}") from exc
        try:
            with transaction.atomic():
                profile = HardwareProfile.objects.create(
                    name=data.name, strategy=data.strategy, active=data.active
                )
                HardwareGpu.objects.bulk_create(
                    [
                        HardwareGpu(
                            profile=profile,
                            device_index=gpu.device_index,
                            vram_mib=gpu.vram_mib,
                        )
                        for gpu in data.gpus
                    ]
                )
        except IntegrityError as exc:
            raise CommandError("Un profilo con questo nome o un profilo attivo esiste già") from exc
        self.stdout.write(f"Profilo importato: {profile.name} ({len(data.gpus)} GPU)")
