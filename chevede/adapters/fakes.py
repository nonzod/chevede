"""Sostituti deterministici per verificare pipeline e chat senza modelli reali."""

from pathlib import Path
from typing import Any

from chevede.adapters.contracts import SchemaT, Segment, Turn


class FakeTranscriber:
    def __init__(self, segments: list[Segment]) -> None:
        self.segments = segments

    def transcribe(self, audio: Path, language: str, params: dict[str, object]) -> list[Segment]:
        if params.get("vad_filter") is not True:
            raise ValueError("La trascrizione richiede sempre VAD")
        return list(self.segments)


class FakeDiarizer:
    def __init__(self, turns: list[Turn]) -> None:
        self.turns = turns

    def diarize(self, audio: Path, params: dict[str, object]) -> list[Turn]:
        return list(self.turns)


class FakeEmbedder:
    def __init__(self, vectors: list[list[float]]) -> None:
        self.vectors = vectors

    def embed(self, texts: list[str], device: str) -> list[list[float]]:
        if len(texts) != len(self.vectors):
            raise ValueError("Un embedding richiesto per ogni testo")
        return [list(vector) for vector in self.vectors]


class FakeStructuredClient:
    def __init__(self, responses: dict[str, dict[str, Any]]) -> None:
        self.responses = responses

    def complete(self, prompt: str, schema: type[SchemaT]) -> SchemaT:
        return schema.model_validate(self.responses[prompt])
