from django.core.management.base import BaseCommand

from chevede.core.setting_catalog import seed_system_settings


class Command(BaseCommand):
    help = "Installa i parametri operativi mancanti senza modificare i valori esistenti"

    def handle(self, *args: object, **options: object) -> None:
        created = seed_system_settings()
        self.stdout.write(self.style.SUCCESS(f"Impostazioni create: {created}"))
