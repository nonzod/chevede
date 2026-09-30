"""Adattatori dei runtime locali; i backend sono iniettabili senza GPU nei test."""

import math
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from chevede.adapters.contracts import Segment, Turn
from chevede.core.model_registry import (
    FasterWhisperParameters,
    PyannoteParameters,
    SentenceTransformersParameters,
)


class AnalysisFailure(Exception):
    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


def classify_runtime_error(error: Exception) -> AnalysisFailure:
    if isinstance(error, (TimeoutError, ConnectionError)):
        return AnalysisFailure("runtime_unavailable", retryable=True)
    if isinstance(error, MemoryError) or "out of memory" in str(error).lower():
        return AnalysisFailure("insufficient_memory")
    return AnalysisFailure("runtime_error")


class LocalAdapter:
    def __init__(self, backend: Any) -> None:
        self.backend = backend

    def require_backend(self) -> Any:
        if self.backend is None:
            raise AnalysisFailure("model_unloaded")
        return self.backend

    def unload(self) -> None:
        self.backend = None


class FasterWhisperAdapter(LocalAdapter):
    def transcribe(self, audio: Path, language: str, params: dict[str, object]) -> list[Segment]:
        options = FasterWhisperParameters.model_validate(params)
        backend = self.require_backend()
        try:
            raw, _ = backend.transcribe(
                str(audio),
                language=None if language == "auto" else language,
                **options.model_dump(),
            )
            result: list[Segment] = []
            for item in raw:
                if not math.isfinite(item.avg_logprob):
                    raise AnalysisFailure("invalid_asr_output")
                text = item.text.strip()
                if not text:
                    continue
                segment = Segment(
                    start_ms=round(item.start * 1000),
                    end_ms=round(item.end * 1000),
                    text=text,
                    confidence=math.exp(min(0.0, item.avg_logprob)),
                )
                if result and segment.start_ms < result[-1].start_ms:
                    raise AnalysisFailure("invalid_asr_output")
                result.append(segment)
            return result
        except AnalysisFailure:
            raise
        except (AttributeError, TypeError, ValueError, OverflowError) as error:
            raise AnalysisFailure("invalid_asr_output") from error
        except (RuntimeError, OSError, MemoryError) as error:
            raise classify_runtime_error(error) from error


class PyannoteAdapter(LocalAdapter):
    def diarize(self, audio: Path, params: dict[str, object]) -> list[Turn]:
        options = PyannoteParameters.model_validate(params)
        backend = self.require_backend()
        try:
            output = backend(str(audio), **options.model_dump(exclude_none=True))
            annotation = output.exclusive_speaker_diarization
            raw = sorted(annotation.itertracks(yield_label=True), key=lambda item: item[0].start)
            speakers: dict[str, str] = {}
            result: list[Turn] = []
            for span, _, label in raw:
                if label not in speakers:
                    speakers[label] = f"Voce {len(speakers) + 1}"
                turn = Turn(
                    start_ms=round(span.start * 1000),
                    end_ms=round(span.end * 1000),
                    speaker=speakers[label],
                )
                if result and turn.start_ms < result[-1].end_ms:
                    raise AnalysisFailure("nonexclusive_diarization")
                result.append(turn)
            return result
        except AnalysisFailure:
            raise
        except (AttributeError, TypeError, ValueError, OverflowError) as error:
            raise AnalysisFailure("invalid_diarization_output") from error
        except (RuntimeError, OSError, MemoryError) as error:
            raise classify_runtime_error(error) from error


def validate_embeddings(vectors: Any, *, count: int, dimension: int) -> list[list[float]]:
    try:
        parsed = TypeAdapter(list[list[float]]).validate_python(vectors, strict=True)
    except ValidationError as error:
        raise AnalysisFailure("invalid_embedding_output") from error
    if len(parsed) != count or any(
        len(vector) != dimension
        or not all(math.isfinite(value) for value in vector)
        or not any(value != 0 for value in vector)
        for vector in parsed
    ):
        raise AnalysisFailure("invalid_embedding_output")
    return parsed


class SentenceTransformersAdapter(LocalAdapter):
    def __init__(
        self, backend: Any, *, params: dict[str, object], dimension: int, batch_size: int
    ) -> None:
        super().__init__(backend)
        if dimension <= 0 or batch_size <= 0:
            raise ValueError("Dimensione e lotto embedding devono essere positivi")
        self.options = SentenceTransformersParameters.model_validate(params)
        self.dimension = dimension
        self.batch_size = batch_size

    def embed(self, texts: list[str], device: str) -> list[list[float]]:
        return self._embed(texts, device, self.options.document_prompt)

    def embed_queries(self, texts: list[str], device: str) -> list[list[float]]:
        return self._embed(texts, device, self.options.query_prompt)

    def _embed(self, texts: list[str], device: str, prompt: str) -> list[list[float]]:
        backend = self.require_backend()
        if not texts:
            return []
        try:
            result = backend.encode(
                texts,
                device=device,
                batch_size=self.batch_size,
                normalize_embeddings=self.options.normalize_embeddings,
                convert_to_numpy=True,
                show_progress_bar=False,
                prompt=prompt,
            )
            return validate_embeddings(result.tolist(), count=len(texts), dimension=self.dimension)
        except AnalysisFailure:
            raise
        except (AttributeError, TypeError, ValueError) as error:
            raise AnalysisFailure("invalid_embedding_output") from error
        except (RuntimeError, OSError, MemoryError) as error:
            raise classify_runtime_error(error) from error
