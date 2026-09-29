"""Avvio worker senza l'output testuale della CLI Procrastinate."""

import logging
import os
from typing import cast

import django
from procrastinate.contrib.django.django_connector import DjangoConnector


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chevede.settings")
    django.setup()

    from chevede.jobs import app

    queues = [name.strip() for name in os.environ["CHEVEDE_WORKER_QUEUES"].split(",")]
    if not queues or "" in queues:
        raise ValueError("CHEVEDE_WORKER_QUEUES deve elencare code non vuote")
    connector = cast(DjangoConnector, app.connector)
    try:
        with app.replace_connector(connector.get_worker_connector()):
            app.run_worker(queues=queues)
    except Exception:
        logging.getLogger(__name__).exception("Worker terminato con errore")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
