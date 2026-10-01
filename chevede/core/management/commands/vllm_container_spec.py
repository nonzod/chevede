import json
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from chevede.core.models import HardwareGpu, ModelRecord
from chevede.core.vllm_control import command_for_model


class Command(BaseCommand):
    help = "Genera una specifica Compose JSON per un container vLLM, senza avviarlo"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("model_id", type=int)
        parser.add_argument("--gpu-index", type=int, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        record = ModelRecord.objects.get(pk=options["model_id"])
        gpu_index = options["gpu_index"]
        if not HardwareGpu.objects.filter(device_index=gpu_index).exists():
            raise ValueError("GPU non presente nei profili")
        service = {
            "build": {"context": ".", "dockerfile": "docker/vllm.Dockerfile"},
            "command": command_for_model(record),
            "environment": {"HF_HUB_OFFLINE": "1"},
            "volumes": [
                {
                    "type": "bind",
                    "source": "${CHEVEDE_MODELS_HOST_PATH}",
                    "target": "/models",
                    "read_only": True,
                    "bind": {"create_host_path": False},
                }
            ],
            "deploy": {
                "resources": {
                    "reservations": {
                        "devices": [
                            {
                                "driver": "nvidia",
                                "device_ids": [str(gpu_index)],
                                "capabilities": ["gpu"],
                            }
                        ]
                    }
                }
            },
            "labels": {
                "chevede.model_id": str(record.pk),
                "chevede.model_checksum": record.checksum,
                "chevede.gpu_index": str(gpu_index),
            },
            "restart": "no",
            "healthcheck": {
                "test": [
                    "CMD",
                    "python3",
                    "-c",
                    "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')",
                ]
            },
        }
        self.stdout.write(json.dumps({"services": {f"vllm-gpu-{gpu_index}": service}}, indent=2))
