"""Runtime effettivi per il controllore: modelli locali e server vLLM separato."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from chevede.adapters.runtime import AnalysisFailure
from chevede.core.gpu_runtime import local_controller_for_run
from chevede.core.models import AnalysisBatch, ModelProfileValidation, SystemSetting
from chevede.core.runtime_factory import model_for_run
from chevede.core.vllm_client import client_for_run
from chevede.core.vllm_control import VllmBinding, VllmProcess


class ManagedBatchRuntime:
    def __init__(self, batch: AnalysisBatch, gpu_index: int) -> None:
        strategy = batch.run.configuration.payload["hardware"]["strategy"]
        if strategy != "phased":
            raise AnalysisFailure("coresident_profile_not_supported_yet")
        values = dict(SystemSetting.objects.values_list("key", "value"))
        binding = VllmBinding.model_validate(values["vllm_gpu_bindings"].get(str(gpu_index), {}))
        record = model_for_run(batch.run, "visual")
        validation = ModelProfileValidation.objects.filter(
            model=record,
            profile_id=batch.run.configuration.payload["hardware"]["profile_id"],
            enabled=True,
            benchmark_passed=True,
            measured_vram_mib__isnull=False,
        ).first()
        if validation is None:
            raise AnalysisFailure("model_profile_not_validated")
        self.visual_vram = validation.measured_vram_mib
        self.batch = batch
        self.local, self.requests = local_controller_for_run(
            batch.run, gpu_index, should_stop=lambda: False
        )
        self.device = self.local.memory.device  # type: ignore[attr-defined]
        self.visual = VllmProcess(
            binding,
            record,
            gpu_index,
            proxy_url=values["docker_proxy_base_url"],
            timeout=values["docker_proxy_request_timeout_seconds"],
            startup_timeout=values["vllm_startup_timeout_seconds"],
            poll_seconds=values["vllm_startup_poll_seconds"],
        )
        self.client = client_for_run(batch.run, "visual", base_url=binding.api_base_url)

    @contextmanager
    def phase(self, role: str) -> Iterator[Any]:
        if role == "visual":
            self.local.close()
            try:
                if (
                    not self.visual.inspect()["running"]
                    and self.local.memory.free_mib() < self.visual_vram + self.local.reserve_mib
                ):
                    raise AnalysisFailure("insufficient_gpu_memory")
                self.visual.start()
                if self.local.memory.free_mib() < self.local.reserve_mib:
                    raise AnalysisFailure("insufficient_gpu_memory")
                yield self.client
            finally:
                self.visual.stop()
                self.local.close()
        else:
            self.visual.stop()
            try:
                with self.local.unit(self.requests[role]) as adapter:
                    yield adapter
            finally:
                self.local.close()
