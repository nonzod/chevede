"""Allineamento delle voci e blocchi di ricerca senza spezzare i turni."""

from itertools import pairwise

from pydantic import BaseModel, Field, model_validator

from chevede.adapters.contracts import Segment, Turn


class SpeakerSegment(Segment):
    speaker: str = Field(default="", pattern=r"^(Voce [1-9][0-9]*)?$")


class TranscriptBlock(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    text: str = Field(min_length=1)
    speakers: list[str]
    segment_positions: list[int] = Field(min_length=1)


class ChunkSettings(BaseModel):
    target_seconds: float = Field(gt=0, allow_inf_nan=False)
    max_seconds: float = Field(gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def valid_durations(self) -> "ChunkSettings":
        if self.target_seconds > self.max_seconds:
            raise ValueError("La durata obiettivo supera la durata massima dei blocchi")
        return self


def align_speakers(segments: list[Segment], turns: list[Turn]) -> list[SpeakerSegment]:
    if any(a.start_ms > b.start_ms for a, b in pairwise(segments)):
        raise ValueError("Segmenti non ordinati")
    if any(a.end_ms > b.start_ms for a, b in pairwise(turns)):
        raise ValueError("Servono turni esclusivi ordinati")
    result = []
    for segment in segments:
        overlap = [
            (max(0, min(segment.end_ms, turn.end_ms) - max(segment.start_ms, turn.start_ms)), turn)
            for turn in turns
        ]
        winner = max(overlap, key=lambda item: item[0], default=None)
        speaker = winner[1].speaker if winner is not None and winner[0] > 0 else ""
        result.append(SpeakerSegment(**segment.model_dump(), speaker=speaker))
    return result


def build_transcript_blocks(
    segments: list[SpeakerSegment], turns: list[Turn], settings: ChunkSettings
) -> list[TranscriptBlock]:
    if not segments:
        return []
    if any(a.start_ms > b.start_ms for a, b in pairwise(segments)):
        raise ValueError("Segmenti non ordinati")
    if any(a.end_ms > b.start_ms for a, b in pairwise(turns)):
        raise ValueError("Servono turni esclusivi ordinati")
    target = settings.target_seconds * 1000
    maximum = settings.max_seconds * 1000
    # Un turno attraversato da più segmenti è indivisibile. Anche un segmento
    # ASR che attraversa il confine fra due voci resta integro.
    units: list[list[int]] = [[0]]
    for position in range(1, len(segments)):
        previous_end = max(segments[index].end_ms for index in units[-1])
        current_start = segments[position].start_ms
        shared_turn = any(
            turn.start_ms < previous_end and turn.end_ms > current_start for turn in turns
        )
        if previous_end > current_start or shared_turn:
            units[-1].append(position)
        else:
            units.append([position])
    groups: list[list[int]] = []
    current: list[int] = []
    for unit in units:
        candidate_end = max(segments[index].end_ms for index in unit)
        if current and candidate_end - segments[current[0]].start_ms > maximum:
            groups.append(current)
            current = []
        current.extend(unit)
        if (
            max(segments[index].end_ms for index in current) - segments[current[0]].start_ms
            >= target
        ):
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return [
        TranscriptBlock(
            start_ms=segments[group[0]].start_ms,
            end_ms=max(segments[index].end_ms for index in group),
            text=" ".join(segments[index].text for index in group),
            speakers=list(
                dict.fromkeys(segments[index].speaker for index in group if segments[index].speaker)
            ),
            segment_positions=group,
        )
        for group in groups
    ]
