"""Interfacce e dati validati degli adattatori di analisi."""

from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel, Field, model_validator


class Segment(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    text: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def ordered_times(self) -> "Segment":
        if self.end_ms <= self.start_ms:
            raise ValueError("La fine del segmento deve seguire l'inizio")
        return self


class Turn(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    speaker: str = Field(pattern=r"^Voce [1-9][0-9]*$")

    @model_validator(mode="after")
    def ordered_times(self) -> "Turn":
        if self.end_ms <= self.start_ms:
            raise ValueError("La fine del turno deve seguire l'inizio")
        return self


class Transcriber(Protocol):
    def transcribe(
        self, audio: Path, language: str, params: dict[str, object]
    ) -> list[Segment]: ...


class Diarizer(Protocol):
    def diarize(self, audio: Path, params: dict[str, object]) -> list[Turn]: ...


class Embedder(Protocol):
    def embed(self, texts: list[str], device: str) -> list[list[float]]: ...


SchemaT = TypeVar("SchemaT", bound=BaseModel)


class StructuredClient(Protocol):
    def complete(self, prompt: str, schema: type[SchemaT]) -> SchemaT: ...
