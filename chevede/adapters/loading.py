"""Caricamento offline dai percorsi del registro, senza nomi di modelli nel codice."""

import importlib
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from chevede.adapters.runtime import (
    AnalysisFailure,
    FasterWhisperAdapter,
    LocalAdapter,
    PyannoteAdapter,
    SentenceTransformersAdapter,
    classify_runtime_error,
)
from chevede.core.model_registry import validate_runtime_parameters


class RuntimeSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    cpu_threads: int = Field(gt=0)
    asr_workers: int = Field(gt=0)
    embedding_batch_size: int = Field(gt=0)
    embedding_dimension: int = Field(gt=0)


def load_local_adapter(
    *,
    path: Path,
    runtime: Literal["faster_whisper", "pyannote", "sentence_transformers"],
    device: str,
    quantization: str,
    parameters: dict[str, object],
    settings: RuntimeSettings,
    importer: Callable[[str], Any] = importlib.import_module,
) -> LocalAdapter:
    if not path.is_absolute() or not path.is_dir():
        raise AnalysisFailure("model_path_unavailable")
    if device != "cpu" and not (
        device.startswith("cuda:") and device.removeprefix("cuda:").isdigit()
    ):
        raise ValueError("Serve cpu oppure cuda con indice esplicito")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["PYANNOTE_METRICS_ENABLED"] = "0"
    try:
        validate_runtime_parameters(runtime, parameters)
        if runtime != "faster_whisper" and quantization:
            raise AnalysisFailure("unsupported_quantization")
        if runtime == "faster_whisper":
            kwargs: dict[str, object] = {
                "device": "cpu" if device == "cpu" else "cuda",
                "cpu_threads": settings.cpu_threads,
                "num_workers": settings.asr_workers,
                "local_files_only": True,
            }
            if device != "cpu":
                kwargs["device_index"] = int(device.split(":")[1])
            if quantization:
                kwargs["compute_type"] = quantization
            return FasterWhisperAdapter(
                importer("faster_whisper").WhisperModel(str(path), **kwargs)
            )
        if runtime == "pyannote":
            backend = importer("pyannote.audio").Pipeline.from_pretrained(str(path))
            if backend is None:
                raise AnalysisFailure("model_path_unavailable")
            backend.to(importer("torch").device(device))
            return PyannoteAdapter(backend)
        if runtime == "sentence_transformers":
            backend = importer("sentence_transformers").SentenceTransformer(
                str(path),
                device=device,
                local_files_only=True,
                trust_remote_code=False,
            )
            if backend.get_sentence_embedding_dimension() != settings.embedding_dimension:
                raise AnalysisFailure("embedding_dimension_mismatch")
            return SentenceTransformersAdapter(
                backend,
                params=parameters,
                dimension=settings.embedding_dimension,
                batch_size=settings.embedding_batch_size,
            )
        raise AnalysisFailure("unsupported_runtime")
    except AnalysisFailure:
        raise
    except ImportError as error:
        raise AnalysisFailure("runtime_not_installed") from error
    except (ValueError, TypeError) as error:
        raise AnalysisFailure("invalid_model_configuration") from error
    except (RuntimeError, OSError, MemoryError) as error:
        raise classify_runtime_error(error) from error
