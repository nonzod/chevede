import pytest

from chevede.adapters.contracts import Segment, Turn
from chevede.core.transcript_processing import (
    ChunkSettings,
    align_speakers,
    build_transcript_blocks,
)


def segment(start: int, end: int, text: str = "parole") -> Segment:
    return Segment(start_ms=start, end_ms=end, text=text, confidence=0.8)


def test_speaker_assignment_uses_largest_overlap_and_does_not_invent_silence() -> None:
    result = align_speakers(
        [segment(500, 2000), segment(3000, 4000)],
        [
            Turn(start_ms=0, end_ms=1000, speaker="Voce 1"),
            Turn(start_ms=1000, end_ms=2500, speaker="Voce 2"),
        ],
    )
    assert [item.speaker for item in result] == ["Voce 2", ""]


def test_long_turn_is_preserved_even_when_it_exceeds_the_chunk_target() -> None:
    turns = [Turn(start_ms=0, end_ms=90000, speaker="Voce 1")]
    segments = align_speakers(
        [segment(0, 30000), segment(30000, 60000), segment(60000, 90000)], turns
    )
    blocks = build_transcript_blocks(
        segments, turns, ChunkSettings(target_seconds=30.0, max_seconds=60.0)
    )
    assert len(blocks) == 1
    assert blocks[0].segment_positions == [0, 1, 2]
    assert blocks[0].end_ms == 90000


def test_chunks_cover_all_segments_once_and_allow_boundaries_between_turns() -> None:
    turns = [
        Turn(start_ms=n * 20000, end_ms=(n + 1) * 20000, speaker=f"Voce {n % 2 + 1}")
        for n in range(5)
    ]
    segments = align_speakers(
        [segment(turn.start_ms, turn.end_ms, str(n)) for n, turn in enumerate(turns)], turns
    )
    blocks = build_transcript_blocks(
        segments, turns, ChunkSettings(target_seconds=30.0, max_seconds=60.0)
    )
    assert [block.segment_positions for block in blocks] == [[0, 1], [2, 3], [4]]
    assert blocks[0].text == "0 1"
    assert blocks[0].speakers == ["Voce 1", "Voce 2"]
    assert build_transcript_blocks([], [], ChunkSettings(target_seconds=1.0, max_seconds=2.0)) == []


def test_invalid_order_or_configuration_is_rejected() -> None:
    with pytest.raises(ValueError):
        align_speakers([segment(1000, 2000), segment(0, 1000)], [])
    with pytest.raises(ValueError):
        ChunkSettings(target_seconds=60.0, max_seconds=30.0)
