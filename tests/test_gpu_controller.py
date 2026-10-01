from contextlib import nullcontext
from types import SimpleNamespace
from typing import Any

import pytest

from chevede.adapters.gpu import LocalGpuController, RuntimeRequest, TorchGpuMemory, UnitInterrupted
from chevede.adapters.runtime import AnalysisFailure, LocalAdapter


class Memory:
    def __init__(self, free: int, events: list[str]) -> None:
        self.free = free
        self.events = events

    def free_mib(self) -> int:
        self.events.append("measure")
        return self.free

    def clear(self) -> None:
        self.events.append("clear")


class Adapter(LocalAdapter):
    def __init__(self, model_id: int, events: list[str]) -> None:
        super().__init__(object())
        self.model_id = model_id
        self.events = events

    def unload(self) -> None:
        self.events.append(f"unload:{self.model_id}")
        super().unload()


def controller(events: list[str], *, free: int = 1000) -> LocalGpuController:
    def load(model_id: int) -> LocalAdapter:
        events.append(f"load:{model_id}")
        return Adapter(model_id, events)

    return LocalGpuController(
        Memory(free, events), reserve_mib=100, load=load, should_stop=lambda: False
    )


def test_switch_unloads_clears_and_measures_before_loading_next_model() -> None:
    events: list[str] = []
    gpu = controller(events)
    with gpu.unit(RuntimeRequest(1, 600)):
        events.append("file:1")
    with gpu.unit(RuntimeRequest(1, 600)):
        events.append("file:2")
    with gpu.unit(RuntimeRequest(2, 700)):
        events.append("file:3")
    gpu.close()
    assert events.count("load:1") == 1
    assert events.count("load:2") == 1
    start = events.index("unload:1")
    assert events[start : start + 5] == ["unload:1", "clear", "measure", "measure", "load:2"]
    assert events[-3:] == ["unload:2", "clear", "measure"]


def test_not_enough_memory_never_loads_model() -> None:
    events: list[str] = []
    gpu = controller(events, free=500)
    with pytest.raises(AnalysisFailure) as error, gpu.unit(RuntimeRequest(1, 600)):
        pytest.fail("unit must not start")
    assert error.value.code == "insufficient_gpu_memory"
    assert not any(event.startswith("load:") for event in events)


def test_no_switch_or_stop_halfway_through_unit() -> None:
    events: list[str] = []
    gpu = controller(events)
    stop = False
    gpu.should_stop = lambda: stop
    with gpu.unit(RuntimeRequest(1, 600)):
        stop = True
        with pytest.raises(RuntimeError):
            gpu.close()
        with pytest.raises(RuntimeError), gpu.unit(RuntimeRequest(2, 600)):
            pytest.fail("nested unit")
        assert "unload:1" not in events
    with pytest.raises(UnitInterrupted), gpu.unit(RuntimeRequest(2, 600)):
        pytest.fail("stop ignored")
    assert "unload:1" in events
    assert "load:2" not in events


def test_failed_load_blocks_further_work_until_explicit_cleanup() -> None:
    events: list[str] = []
    gpu = controller(events)
    original = gpu.load

    def fail(model_id: int) -> LocalAdapter:
        raise RuntimeError("allocation failed")

    gpu.load = fail
    with pytest.raises(RuntimeError), gpu.unit(RuntimeRequest(1, 600)):
        pass
    gpu.load = original
    with pytest.raises(AnalysisFailure) as error, gpu.unit(RuntimeRequest(2, 600)):
        pass
    assert error.value.code == "gpu_cleanup_required"
    gpu.close()
    with gpu.unit(RuntimeRequest(2, 600)):
        pass
    gpu.close()


def test_file_error_does_not_leave_controller_busy() -> None:
    events: list[str] = []
    gpu = controller(events)
    with pytest.raises(ValueError), gpu.unit(RuntimeRequest(1, 600)):
        raise ValueError("bad file")
    gpu.close()
    assert events[-3:] == ["unload:1", "clear", "measure"]


@pytest.mark.parametrize(
    "count,physical,visible,expected",
    [
        (1, 3, "3", "cuda:0"),
        (2, 5, "3,5", "cuda:1"),
        (4, 2, None, "cuda:2"),
        (1, 0, None, "cuda:0"),
    ],
)
def test_physical_gpu_maps_to_visible_logical_device(
    count: int,
    physical: int,
    visible: str | None,
    expected: str,
) -> None:
    events: list[str] = []

    def device(name: str) -> Any:
        events.append(name)
        return nullcontext()

    torch = SimpleNamespace(
        cuda=SimpleNamespace(
            device_count=lambda: count,
            device=device,
            synchronize=lambda: events.append("sync"),
            empty_cache=lambda: events.append("empty"),
            mem_get_info=lambda name: (1234 * 1024 * 1024, 2000 * 1024 * 1024),
        )
    )
    memory = TorchGpuMemory(physical, visible, torch=torch)
    assert memory.device == expected
    memory.clear()
    assert events == [expected, "sync", "empty"]
    assert memory.free_mib() == 1234


@pytest.mark.parametrize(
    "count,physical,visible", [(0, 0, None), (1, 1, None), (1, 2, "3"), (0, 0, "")]
)
def test_missing_gpu_is_rejected(count: int, physical: int, visible: str | None) -> None:
    torch = SimpleNamespace(cuda=SimpleNamespace(device_count=lambda: count))
    with pytest.raises(AnalysisFailure):
        TorchGpuMemory(physical, visible, torch=torch)
