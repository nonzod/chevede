from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from pydantic import ValidationError

from chevede.adapters.runtime import (
    AnalysisFailure,
    FasterWhisperAdapter,
    PyannoteAdapter,
    SentenceTransformersAdapter,
    validate_embeddings,
)


def test_whisper_consumes_generator_with_vad_and_automatic_language() -> None:
    backend = MagicMock()
    backend.transcribe.return_value = (
        iter(
            [
                SimpleNamespace(start=0.25, end=1.75, text=" mare ", avg_logprob=-0.5),
                SimpleNamespace(start=2, end=3, text="  ", avg_logprob=-1),
            ]
        ),
        None,
    )
    adapter = FasterWhisperAdapter(backend)
    segments = adapter.transcribe(Path("audio.wav"), "auto", {"beam_size": 2})
    assert len(segments) == 1
    assert segments[0].start_ms == 250
    assert segments[0].end_ms == 1750
    assert segments[0].text == "mare"
    assert 0 < segments[0].confidence < 1
    assert backend.transcribe.call_args.kwargs == {
        "language": None,
        "vad_filter": True,
        "beam_size": 2,
    }
    with pytest.raises(ValidationError):
        adapter.transcribe(Path("audio.wav"), "it", {"vad_filter": False})
    adapter.unload()
    with pytest.raises(AnalysisFailure, match="model_unloaded"):
        adapter.transcribe(Path("audio.wav"), "it", {})


def test_whisper_lazy_errors_are_not_silently_returned_as_partial_output() -> None:
    def broken_segments() -> Iterator[SimpleNamespace]:
        yield SimpleNamespace(start=0, end=1, text="ciao", avg_logprob=0)
        raise RuntimeError("CUDA out of memory")

    backend = MagicMock()
    backend.transcribe.return_value = (broken_segments(), None)
    with pytest.raises(AnalysisFailure, match="insufficient_memory") as caught:
        FasterWhisperAdapter(backend).transcribe(Path("audio.wav"), "it", {})
    assert not caught.value.retryable


def test_pyannote_uses_exclusive_turns_and_names_by_first_appearance() -> None:
    annotation = MagicMock()
    annotation.itertracks.return_value = [
        (SimpleNamespace(start=3, end=4), "track", "named-speaker"),
        (SimpleNamespace(start=0, end=1), "track", "another-speaker"),
        (SimpleNamespace(start=1, end=3), "track", "named-speaker"),
    ]
    backend = MagicMock(return_value=SimpleNamespace(exclusive_speaker_diarization=annotation))
    result = PyannoteAdapter(backend).diarize(Path("audio.wav"), {})
    assert [turn.speaker for turn in result] == ["Voce 1", "Voce 2", "Voce 2"]
    assert result[1].start_ms == 1000
    annotation.itertracks.assert_called_once_with(yield_label=True)
    annotation.itertracks.return_value = [
        (SimpleNamespace(start=0, end=2), "track", "a"),
        (SimpleNamespace(start=1, end=3), "track", "b"),
    ]
    with pytest.raises(AnalysisFailure, match="nonexclusive_diarization"):
        PyannoteAdapter(backend).diarize(Path("audio.wav"), {})


def test_legacy_diarization_is_rejected_instead_of_inventing_exclusive_turns() -> None:
    with pytest.raises(AnalysisFailure, match="invalid_diarization_output"):
        PyannoteAdapter(lambda audio: SimpleNamespace()).diarize(Path("audio.wav"), {})


@pytest.mark.parametrize(
    "vectors", [[[0.0, 0.0]], [[float("nan"), 1.0]], [[1.0]], [[True, 1.0]], []]
)
def test_invalid_embeddings_are_rejected(vectors: object) -> None:
    with pytest.raises(AnalysisFailure, match="invalid_embedding_output"):
        validate_embeddings(vectors, count=1, dimension=2)


def test_embeddings_receive_configured_device_and_batch_size() -> None:
    backend = MagicMock()
    backend.encode.return_value = np.array([[0.1, 0.2]])
    adapter = SentenceTransformersAdapter(backend, params={}, dimension=2, batch_size=7)
    assert adapter.embed(["mare"], "cpu") == [[0.1, 0.2]]
    assert backend.encode.call_args.kwargs["device"] == "cpu"
    assert backend.encode.call_args.kwargs["batch_size"] == 7
    assert backend.encode.call_args.kwargs["normalize_embeddings"] is True
    backend.reset_mock()
    assert adapter.embed([], "cuda:3") == []
    backend.encode.assert_not_called()


def test_transient_runtime_failure_is_distinct_from_invalid_output() -> None:
    backend = MagicMock(side_effect=TimeoutError())
    with pytest.raises(AnalysisFailure) as caught:
        PyannoteAdapter(backend).diarize(Path("audio.wav"), {})
    assert caught.value.retryable
