from typing import Any

from django.core.management.base import BaseCommand

from chevede.core.chat_checkpoints import chat_checkpointer


class Command(BaseCommand):
    help = "Crea o aggiorna le tabelle PostgreSQL del checkpointer LangGraph"

    def handle(self, *args: Any, **options: Any) -> None:
        with chat_checkpointer() as saver:
            saver.setup()
        self.stdout.write(self.style.SUCCESS("Checkpoint della chat aggiornati"))
