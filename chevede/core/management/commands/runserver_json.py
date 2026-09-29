"""Server Django di sviluppo con avvio registrato in JSON."""

import logging

from django.core.management.commands.runserver import Command as RunserverCommand


class Command(RunserverCommand):
    help = "Avvia il server di sviluppo con log JSON"

    def on_bind(self, server_port: int) -> None:
        logging.getLogger("chevede.web").info(
            "Server di sviluppo in ascolto",
            extra={"address": self.addr, "port": server_port},
        )
