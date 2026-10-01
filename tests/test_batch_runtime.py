from pathlib import Path
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from test_batch_execution import prepared
from test_gpu_controller import Adapter, Memory

from chevede.adapters.gpu import LocalGpuController, RuntimeRequest
from chevede.adapters.runtime import AnalysisFailure
from chevede.core import batch_runtime
from chevede.core.models import ModelProfileValidation, SystemSetting
from chevede.core.runtime_factory import model_for_run


class DeviceMemory(Memory):
    device = "cuda:0"


def managed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, free: int = 1000
) -> tuple[batch_runtime.ManagedBatchRuntime, list[str]]:
    batch, _ = prepared(tmp_path)
    events: list[str] = []
    model = model_for_run(batch.run, "visual")
    user = get_user_model().objects.get(username="reader")
    now = timezone.now()
    ModelProfileValidation.objects.create(
        model=model,
        profile_id=batch.run.configuration.payload["hardware"]["profile_id"],
        measured_vram_mib=600,
        benchmark_passed=True,
        benchmarked_at=now,
        enabled=True,
        activated_by=user,
        activated_at=now,
        license_reviewed_by=user,
        license_reviewed_at=now,
    )
    setting = SystemSetting.objects.get(key="vllm_gpu_bindings")
    setting.value = {
        "3": {
            "container_id": "a" * 64,
            "model_id": model.pk,
            "api_base_url": "http://visual:8000/v1",
        }
    }
    setting.save()

    def load(model_id: int) -> Adapter:
        events.append("local:start")
        return Adapter(model_id, events)

    local = LocalGpuController(
        DeviceMemory(free, events), reserve_mib=100, load=load, should_stop=lambda: False
    )
    monkeypatch.setattr(
        batch_runtime,
        "local_controller_for_run",
        lambda *args, **kwargs: (local, {"asr": RuntimeRequest(1, 600)}),
    )

    class Process:
        running = False

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def inspect(self) -> dict[str, bool]:
            return {"running": self.running}

        def start(self) -> None:
            events.append("visual:start")
            self.running = True

        def stop(self) -> None:
            events.append("visual:stop")
            self.running = False

    monkeypatch.setattr(batch_runtime, "VllmProcess", Process)
    monkeypatch.setattr(batch_runtime, "client_for_run", lambda *args, **kwargs: object())
    return batch_runtime.ManagedBatchRuntime(batch, 3), events


@pytest.mark.django_db
def test_runtime_unloads_local_before_visual_and_stops_visual_before_local(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, events = managed(tmp_path, monkeypatch)
    for role in ["asr", "visual", "asr"]:
        with runtime.phase(role):
            events.append(f"unit:{role}")
    assert runtime.device == "cuda:0"
    assert events.index("unload:1") < events.index("visual:start")
    visual_end = events.index("unit:visual")
    assert events[visual_end + 1 : visual_end + 4] == ["visual:stop", "clear", "measure"]
    assert events.count("local:start") == 2
    assert events[-3:] == ["unload:1", "clear", "measure"]


@pytest.mark.django_db
@pytest.mark.parametrize("role", ["asr", "visual"])
def test_runtime_cleans_up_when_inference_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, role: str
) -> None:
    runtime, events = managed(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="inference"), runtime.phase(role):
        raise RuntimeError("inference")
    assert events[-3:] == ["visual:stop" if role == "visual" else "unload:1", "clear", "measure"]


@pytest.mark.django_db
def test_visual_memory_admission_rejects_before_server_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, events = managed(tmp_path, monkeypatch, free=650)
    with pytest.raises(AnalysisFailure) as error, runtime.phase("visual"):
        pytest.fail("memory admission was skipped")
    assert error.value.code == "insufficient_gpu_memory"
    assert "visual:start" not in events
    assert events[-3:] == ["visual:stop", "clear", "measure"]
