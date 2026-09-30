import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from chevede.adapters.loading import RuntimeSettings, load_local_adapter
from chevede.adapters.runtime import AnalysisFailure, FasterWhisperAdapter, PyannoteAdapter


def settings() -> RuntimeSettings:
    return RuntimeSettings(
        cpu_threads=3, asr_workers=2, embedding_batch_size=7, embedding_dimension=8
    )


def test_whisper_loading_is_local_and_uses_explicit_gpu_index(tmp_path: Path) -> None:
    received: dict[str, Any] = {}

    def constructor(path: str, **kwargs: Any) -> object:
        received.update(kwargs)
        assert os.environ["HF_HUB_OFFLINE"] == "1"
        assert path == str(tmp_path)
        return object()

    adapter = load_local_adapter(
        path=tmp_path,
        runtime="faster_whisper",
        device="cuda:3",
        quantization="float16",
        parameters={},
        settings=settings(),
        importer=lambda name: SimpleNamespace(WhisperModel=constructor),
    )
    assert isinstance(adapter, FasterWhisperAdapter)
    assert received == {
        "device": "cuda",
        "device_index": 3,
        "cpu_threads": 3,
        "num_workers": 2,
        "local_files_only": True,
        "compute_type": "float16",
    }


def test_pyannote_loads_local_pipeline_and_moves_to_selected_device(tmp_path: Path) -> None:
    devices: list[str] = []
    pipeline = SimpleNamespace(to=devices.append)

    def importer(name: str) -> Any:
        if name == "torch":
            return SimpleNamespace(device=lambda device: device)
        assert os.environ["PYANNOTE_METRICS_ENABLED"] == "0"
        return SimpleNamespace(Pipeline=SimpleNamespace(from_pretrained=lambda path: pipeline))

    adapter = load_local_adapter(
        path=tmp_path,
        runtime="pyannote",
        device="cuda:2",
        quantization="",
        parameters={},
        settings=settings(),
        importer=importer,
    )
    assert isinstance(adapter, PyannoteAdapter)
    assert devices == ["cuda:2"]


def test_embedding_loader_rejects_dimension_mismatch_and_disables_remote_code(
    tmp_path: Path,
) -> None:
    def constructor(path: str, **kwargs: Any) -> Any:
        assert kwargs == {"device": "cpu", "local_files_only": True, "trust_remote_code": False}
        return SimpleNamespace(get_sentence_embedding_dimension=lambda: 12)

    with pytest.raises(AnalysisFailure) as error:
        load_local_adapter(
            path=tmp_path,
            runtime="sentence_transformers",
            device="cpu",
            quantization="",
            parameters={},
            settings=settings(),
            importer=lambda name: SimpleNamespace(SentenceTransformer=constructor),
        )
    assert error.value.code == "embedding_dimension_mismatch"


def test_missing_runtime_is_explicit_and_never_installed_automatically(tmp_path: Path) -> None:
    def importer(name: str) -> Any:
        raise ImportError(name)

    with pytest.raises(AnalysisFailure) as error:
        load_local_adapter(
            path=tmp_path,
            runtime="faster_whisper",
            device="cpu",
            quantization="",
            parameters={},
            settings=settings(),
            importer=importer,
        )
    assert error.value.code == "runtime_not_installed"


def test_unsupported_quantization_is_not_silently_ignored(tmp_path: Path) -> None:
    with pytest.raises(AnalysisFailure) as error:
        load_local_adapter(
            path=tmp_path,
            runtime="sentence_transformers",
            device="cpu",
            quantization="int8",
            parameters={},
            settings=settings(),
            importer=lambda name: pytest.fail("should fail before loading"),
        )
    assert error.value.code == "unsupported_quantization"
