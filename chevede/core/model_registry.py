"""Schemi dei parametri per i runtime supportati dal registro."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RuntimeParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FasterWhisperParameters(RuntimeParameters):
    beam_size: int = Field(default=5, gt=0)
    vad_filter: Literal[True] = True


class PyannoteParameters(RuntimeParameters):
    pass


class VllmParameters(RuntimeParameters):
    gpu_memory_utilization: float | None = Field(default=None, gt=0, le=1, allow_inf_nan=False)
    max_model_len: int | None = Field(default=None, gt=0)
    max_num_seqs: int | None = Field(default=None, gt=0)


class SentenceTransformersParameters(RuntimeParameters):
    normalize_embeddings: bool = True
    query_prompt: str = ""
    document_prompt: str = ""


RUNTIME_SCHEMAS: dict[str, type[RuntimeParameters]] = {
    "faster_whisper": FasterWhisperParameters,
    "pyannote": PyannoteParameters,
    "vllm": VllmParameters,
    "sentence_transformers": SentenceTransformersParameters,
}

MODEL_RUNTIMES: dict[str, frozenset[str]] = {
    "asr": frozenset({"faster_whisper"}),
    "diarization": frozenset({"pyannote"}),
    "vlm": frozenset({"vllm"}),
    "llm": frozenset({"vllm"}),
    "embedding": frozenset({"sentence_transformers"}),
}


def validate_runtime_parameters(runtime: str, parameters: dict[str, object]) -> dict[str, object]:
    schema = RUNTIME_SCHEMAS[runtime]
    return schema.model_validate(parameters).model_dump(mode="json", exclude_unset=True)
