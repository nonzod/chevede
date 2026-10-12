"""Runtime effettivi per il controllore: modelli locali e server vLLM separato."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from chevede.adapters.runtime import AnalysisFailure
from chevede.core.gpu_runtime import local_controller_for_run
from chevede.core.models import (
    AnalysisBatch,
    CoresidentValidation,
    ModelProfileValidation,
    SystemSetting,
)
from chevede.core.runtime_factory import model_for_run
from chevede.core.vllm_client import client_for_run
from chevede.core.vllm_control import VllmBinding, VllmProcess


class ManagedBatchRuntime:
    def __init__(
        self, batch: AnalysisBatch, gpu_index: int, *, require_validation: bool = True
    ) -> None:
        self.strategy = batch.run.configuration.payload["hardware"]["strategy"]
        if (
            self.strategy == "coresident"
            and require_validation
            and not CoresidentValidation.objects.filter(
                snapshot_id=batch.run.configuration_id,
                gpu_index=gpu_index,
                benchmark_passed=True,
            ).exists()
        ):
            raise AnalysisFailure("coresident_profile_not_validated")
        values = dict(SystemSetting.objects.values_list("key", "value"))
        self.speech_only = (
            batch.run.configuration.payload.get("settings", {})
            .get("analysis_sources", {})
            .get("value")
            == "speech"
        )
        self.batch = batch
        self.local, self.requests = local_controller_for_run(
            batch.run,
            gpu_index,
            should_stop=lambda: False,
            require_validation=require_validation,
        )
        self.device = self.local.memory.device  # type: ignore[attr-defined]
        self.visual: VllmProcess | None = None
        self.client: Any = None
        self.visual_vram = 0
        if not self.speech_only:
            binding = VllmBinding.model_validate(
                values["vllm_gpu_bindings"].get(str(gpu_index), {})
            )
            record = model_for_run(batch.run, "visual")
            candidates = ModelProfileValidation.objects.filter(
                model=record,
                profile_id=batch.run.configuration.payload["hardware"]["profile_id"],
                measured_vram_mib__isnull=False,
            )
            if require_validation:
                candidates = candidates.filter(enabled=True, benchmark_passed=True)
            validation = candidates.first()
            if validation is None:
                raise AnalysisFailure("model_profile_not_validated")
            self.visual_vram = validation.measured_vram_mib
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

    def _start_visual(self) -> None:
        if self.visual is None:
            raise AnalysisFailure("visual_source_disabled")
        running = self.visual.inspect()["running"]
        if not running and self.local.memory.free_mib() < self.visual_vram + self.local.reserve_mib:
            raise AnalysisFailure("insufficient_gpu_memory")
        if not running:
            self.visual.start()
        if self.local.memory.free_mib() < self.local.reserve_mib:
            raise AnalysisFailure("insufficient_gpu_memory")

    def close(self) -> None:
        try:
            if self.visual is not None:
                self.visual.stop()
        finally:
            self.local.close()

    @contextmanager
    def phase(self, role: str) -> Iterator[Any]:
        if role == "visual" and self.visual is None:
            raise AnalysisFailure("visual_source_disabled")
        if self.strategy == "coresident":
            if role == "visual":
                self.local.close()
                if self.visual is not None:
                    self._start_visual()
                yield self.client
            else:
                if self.visual is not None:
                    self._start_visual()
                try:
                    with self.local.unit(self.requests[role]) as adapter:
                        yield adapter
                finally:
                    self.local.close()
            return
        if role == "visual":
            self.local.close()
            try:
                self._start_visual()
                yield self.client
            finally:
                assert self.visual is not None
                self.visual.stop()
                self.local.close()
        else:
            if self.visual is not None:
                self.visual.stop()
            try:
                with self.local.unit(self.requests[role]) as adapter:
                    yield adapter
            finally:
                self.local.close()
