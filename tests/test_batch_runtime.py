from pathlib import Path
from typing import Any, Literal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from test_batch_execution import prepared
from test_gpu_controller import Adapter, Memory

from chevede.adapters.gpu import LocalGpuController, RuntimeRequest
from chevede.adapters.runtime import AnalysisFailure
from chevede.core import batch_runtime
from chevede.core.models import CoresidentValidation, ModelProfileValidation, SystemSetting
from chevede.core.runtime_factory import model_for_run


class DeviceMemory(Memory):
    device = "cuda:0"


def managed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    free: int = 1000,
    strategy: Literal["phased", "coresident"] = "phased",
    validated: bool = True,
    require_validation: bool = True,
    model_validated: bool = True,
) -> tuple[batch_runtime.ManagedBatchRuntime, list[str]]:
    batch, _ = prepared(tmp_path, strategy=strategy)
    events: list[str] = []
    model = model_for_run(batch.run, "visual")
    user = get_user_model().objects.get(username="reader")
    now = timezone.now()
    if strategy == "coresident" and validated:
        CoresidentValidation.objects.create(
            snapshot=batch.run.configuration,
            gpu_index=3,
            measured_peak_vram_mib=1400,
            benchmark_passed=True,
            benchmarked_at=now,
            verified_by=user,
        )
    ModelProfileValidation.objects.create(
        model=model,
        profile_id=batch.run.configuration.payload["hardware"]["profile_id"],
        measured_vram_mib=600,
        benchmark_passed=model_validated,
        benchmarked_at=now if model_validated else None,
        enabled=model_validated,
        activated_by=user if model_validated else None,
        activated_at=now if model_validated else None,
        license_reviewed_by=user if model_validated else None,
        license_reviewed_at=now if model_validated else None,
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

    memory = DeviceMemory(free, events)
    local = LocalGpuController(memory, reserve_mib=100, load=load, should_stop=lambda: False)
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
            if strategy == "coresident":
                memory.free -= 600

        def stop(self) -> None:
            events.append("visual:stop")
            if self.running and strategy == "coresident":
                memory.free += 600
            self.running = False

    monkeypatch.setattr(batch_runtime, "VllmProcess", Process)
    monkeypatch.setattr(batch_runtime, "client_for_run", lambda *args, **kwargs: object())
    return batch_runtime.ManagedBatchRuntime(
        batch, 3, require_validation=require_validation
    ), events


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


@pytest.mark.django_db
def test_coresident_keeps_visual_running_across_local_units(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, events = managed(tmp_path, monkeypatch, free=1600, strategy="coresident")
    for role in ["asr", "visual", "asr"]:
        with runtime.phase(role):
            events.append(f"unit:{role}")
    assert events.count("visual:start") == 1
    assert events.count("local:start") == 2
    assert "visual:stop" not in events
    runtime.close()
    assert events.count("visual:stop") == 1
    assert events.index("visual:start") < events.index("local:start")


@pytest.mark.django_db
def test_coresident_rejects_combined_memory_shortage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, events = managed(tmp_path, monkeypatch, free=1000, strategy="coresident")
    with pytest.raises(AnalysisFailure) as error, runtime.phase("asr"):
        pytest.fail("combined memory admission was skipped")
    assert error.value.code == "insufficient_gpu_memory"
    assert "local:start" not in events
    runtime.close()


@pytest.mark.django_db
def test_coresident_requires_benchmark_for_exact_snapshot_and_gpu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(AnalysisFailure) as error:
        managed(tmp_path, monkeypatch, strategy="coresident", validated=False)
    assert error.value.code == "coresident_profile_not_validated"


@pytest.mark.django_db
def test_unvalidated_coresident_can_be_loaded_for_exclusive_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runtime, _ = managed(
        tmp_path,
        monkeypatch,
        strategy="coresident",
        validated=False,
        require_validation=False,
        model_validated=False,
    )
    runtime.close()


@pytest.mark.django_db
def test_inactive_measured_model_is_rejected_outside_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(AnalysisFailure) as error:
        managed(tmp_path, monkeypatch, model_validated=False)
    assert error.value.code == "model_profile_not_validated"


@pytest.mark.django_db
def test_coresident_benchmark_rejects_other_gpu_and_excessive_peak(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path, strategy="coresident")
    user = get_user_model().objects.get(username="reader")
    evidence = CoresidentValidation(
        snapshot=batch.run.configuration,
        gpu_index=4,
        measured_peak_vram_mib=9000,
        benchmark_passed=True,
        benchmarked_at=timezone.now(),
        verified_by=user,
    )
    with pytest.raises(ValidationError):
        evidence.save()
    evidence.gpu_index = 3
    evidence.measured_peak_vram_mib = 10001
    with pytest.raises(ValidationError):
        evidence.save()
