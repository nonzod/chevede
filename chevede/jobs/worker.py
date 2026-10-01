"""Avvio worker senza l'output testuale della CLI Procrastinate."""

import logging
import os
from typing import cast

import django
from procrastinate.contrib.django.django_connector import DjangoConnector

from chevede.jobs.routing import worker_queues


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chevede.settings")
    django.setup()

    from chevede.core.models import SystemSetting
    from chevede.jobs import app

    queues = worker_queues(os.environ)
    key = "worker_gpu_parallel_jobs" if queues[0].startswith("gpu:") else "worker_cpu_parallel_jobs"
    concurrency = int(SystemSetting.objects.get(key=key).value)
    connector = cast(DjangoConnector, app.connector)
    try:
        with app.replace_connector(connector.get_worker_connector()):
            app.run_worker(queues=queues, concurrency=concurrency)
    except Exception:
        logging.getLogger(__name__).exception("Worker terminato con errore")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
