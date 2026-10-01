"""Ciclo di vita dei runtime locali, con cambi solo ai confini delle unità."""

import gc
import importlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Protocol

from chevede.adapters.runtime import AnalysisFailure, LocalAdapter


class GpuMemory(Protocol):
    def free_mib(self) -> int: ...
    def clear(self) -> None: ...


class TorchGpuMemory:
    def __init__(
        self, physical_index: int, visible_devices: str | None, *, torch: Any = None
    ) -> None:
        if physical_index < 0:
            raise ValueError("Indice GPU non valido")
        if visible_devices is None:
            logical_index = physical_index
        else:
            entries = [entry.strip() for entry in visible_devices.split(",") if entry.strip()]
            # Gli indici del profilo sono ordinali fisici: non reinterpretare UUID come indici.
            if any(not entry.isdecimal() for entry in entries) or len(set(entries)) != len(entries):
                raise ValueError("CUDA_VISIBLE_DEVICES deve elencare indici fisici univoci")
            try:
                logical_index = [int(entry) for entry in entries].index(physical_index)
            except ValueError as error:
                raise AnalysisFailure("gpu_not_visible") from error
        self.torch = torch if torch is not None else importlib.import_module("torch")
        if logical_index >= self.torch.cuda.device_count():
            raise AnalysisFailure("gpu_not_available")
        self.device = f"cuda:{logical_index}"

    def free_mib(self) -> int:
        free, _ = self.torch.cuda.mem_get_info(self.device)
        return int(free) // (1024 * 1024)

    def clear(self) -> None:
        with self.torch.cuda.device(self.device):
            self.torch.cuda.synchronize()
            gc.collect()
            self.torch.cuda.empty_cache()


@dataclass(frozen=True)
class RuntimeRequest:
    model_id: int
    measured_vram_mib: int

    def __post_init__(self) -> None:
        if self.model_id <= 0 or self.measured_vram_mib < 0:
            raise ValueError("Modello e misura VRAM non validi")


class UnitInterrupted(Exception):
    """Stop o sospensione richiesti prima di iniziare una nuova unità."""


class LocalGpuController:
    """Un solo runtime locale pesante alla volta; il lock di coda resta al chiamante.

    Eventuali container vLLM devono essere fermati dal controllore di lotto
    prima di entrare in una fase locale. La memoria viene misurata comunque.
    """

    def __init__(
        self,
        memory: GpuMemory,
        *,
        reserve_mib: int,
        load: Callable[[int], LocalAdapter],
        should_stop: Callable[[], bool],
    ) -> None:
        if reserve_mib < 0:
            raise ValueError("La riserva VRAM non può essere negativa")
        self.memory = memory
        self.reserve_mib = reserve_mib
        self.load = load
        self.should_stop = should_stop
        self._active: tuple[RuntimeRequest, LocalAdapter] | None = None
        self._busy = False
        self._unsafe = False

    def close(self) -> None:
        if self._busy:
            raise RuntimeError("Non è consentito scaricare il modello durante un'unità")
        self._unsafe = True
        if self._active is not None:
            self._active[1].unload()
            self._active = None
        self.memory.clear()
        if self.memory.free_mib() < self.reserve_mib:
            raise AnalysisFailure("gpu_memory_not_released")
        self._unsafe = False

    @contextmanager
    def unit(self, request: RuntimeRequest) -> Iterator[LocalAdapter]:
        if self._busy:
            raise RuntimeError("Non è consentita una seconda unità sulla stessa GPU")
        if self._unsafe:
            raise AnalysisFailure("gpu_cleanup_required")
        if self.should_stop():
            self.close()
            raise UnitInterrupted("Elaborazione sospesa al confine dell'unità")
        if self._active is None or self._active[0] != request:
            self.close()
            if self.memory.free_mib() < request.measured_vram_mib + self.reserve_mib:
                raise AnalysisFailure("insufficient_gpu_memory")
            try:
                adapter = self.load(request.model_id)
            except BaseException:
                # Non tentare un altro modello dopo un caricamento parziale.
                # La pulizia esplicita o il riavvio del processo sono necessari.
                self._unsafe = True
                raise
            self._active = (request, adapter)
            if self.memory.free_mib() < self.reserve_mib:
                self.close()
                raise AnalysisFailure("insufficient_gpu_memory")
        self._busy = True
        try:
            assert self._active is not None
            yield self._active[1]
        finally:
            self._busy = False
