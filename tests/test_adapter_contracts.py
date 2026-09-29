from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError

from chevede.adapters.contracts import Segment, Turn
from chevede.adapters.fakes import FakeEmbedder, FakeStructuredClient, FakeTranscriber


class Description(BaseModel):
    visible_content: str


def test_segment_and_turn_times_are_ordered() -> None:
    with pytest.raises(ValidationError):
        Segment(start_ms=50, end_ms=50, text="ciao", confidence=1)
    with pytest.raises(ValidationError):
        Turn(start_ms=0, end_ms=10, speaker="Mario")


def test_fakes_require_vad_and_validate_structured_output() -> None:
    transcriber = FakeTranscriber([Segment(start_ms=0, end_ms=50, text="ciao", confidence=0.9)])
    assert len(transcriber.transcribe(Path("/work/audio.wav"), "it", {"vad_filter": True})) == 1
    with pytest.raises(ValueError, match="VAD"):
        transcriber.transcribe(Path("/work/audio.wav"), "it", {"vad_filter": False})

    assert FakeEmbedder([[0.1, 0.2]]).embed(["ciao"], "cpu") == [[0.1, 0.2]]
    with pytest.raises(ValueError, match="ogni testo"):
        FakeEmbedder([[0.1, 0.2]]).embed([], "cpu")

    client = FakeStructuredClient({"describe": {"visible_content": "una strada"}})
    assert client.complete("describe", Description).visible_content == "una strada"
    with pytest.raises(ValidationError):
        FakeStructuredClient({"describe": {}}).complete("describe", Description)
