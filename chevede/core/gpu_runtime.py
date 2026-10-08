"""Collega il controllore ai modelli immutabili e alle misure del profilo."""

import os
from collections.abc import Callable

from chevede.adapters.gpu import LocalGpuController, RuntimeRequest, TorchGpuMemory
from chevede.adapters.runtime import AnalysisFailure, LocalAdapter
from chevede.core.configuration import ConfigurationPayload
from chevede.core.models import AnalysisRun, ModelProfileValidation, SystemSetting
from chevede.core.runtime_factory import adapter_for_run, model_for_run


def local_controller_for_run(
    run: AnalysisRun,
    gpu_index: int,
    *,
    should_stop: Callable[[], bool],
    require_validation: bool = True,
) -> tuple[LocalGpuController, dict[str, RuntimeRequest]]:
    payload = ConfigurationPayload.model_validate(run.configuration.payload)
    if gpu_index not in {gpu.device_index for gpu in payload.hardware.gpus}:
        raise AnalysisFailure("gpu_not_in_profile")
    memory = TorchGpuMemory(gpu_index, os.environ.get("CUDA_VISIBLE_DEVICES"))
    requests = {}
    roles = {}
    for role in payload.models:
        record = model_for_run(run, role)
        if record.runtime == "vllm":
            continue
        candidates = ModelProfileValidation.objects.filter(
            model=record,
            profile_id=payload.hardware.profile_id,
            measured_vram_mib__isnull=False,
        )
        if require_validation:
            candidates = candidates.filter(enabled=True, benchmark_passed=True)
        validation = candidates.first()
        if validation is None:
            raise AnalysisFailure("model_profile_not_validated")
        requests[role] = RuntimeRequest(record.pk, validation.measured_vram_mib)
        roles[record.pk] = role

    def load(model_id: int) -> LocalAdapter:
        return adapter_for_run(run, roles[model_id], memory.device)

    return LocalGpuController(
        memory,
        reserve_mib=int(SystemSetting.objects.get(key="gpu_memory_reserve_mib").value),
        load=load,
        should_stop=should_stop,
    ), requests
