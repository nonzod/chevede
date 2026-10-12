"""Commit atomici delle unità di analisi; nessuna inferenza nelle transazioni."""

from itertools import pairwise
from typing import Literal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from pydantic import BaseModel, ConfigDict, Field

from chevede.adapters.contracts import Segment, Turn
from chevede.adapters.runtime import validate_embeddings
from chevede.core.embedding_schema import EMBEDDING_DIMENSION
from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    BatchVideo,
    PipelineStep,
    Scene,
    TranscriptChunk,
    TranscriptSegment,
)
from chevede.core.runtime_factory import model_for_run
from chevede.core.transcript_processing import (
    ChunkSettings,
    align_speakers,
    build_transcript_blocks,
)


class VisualDescription(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    description: str = Field(min_length=1)
    environment: str = Field(min_length=1)
    visible_elements: list[str]
    people_count: int | None = Field(ge=0)
    actions: list[str]
    readable_text: list[str]
    certainty_level: Literal["bassa", "media", "alta"]

    def search_text(self) -> str:
        return "\n".join(
            [
                self.description,
                self.environment,
                *self.visible_elements,
                *self.actions,
                *self.readable_text,
            ]
        )


def _step(batch_id: int, video_id: int, name: str, unit: str = "video") -> PipelineStep:
    batch = AnalysisBatch.objects.select_related("run__configuration").get(pk=batch_id)
    run = AnalysisRun.objects.select_for_update().get(pk=batch.run_id)
    batch = AnalysisBatch.objects.select_for_update().get(pk=batch_id)
    if run.status != AnalysisRun.Status.RUNNING or run.published:
        raise ValidationError("La run non ammette nuovi risultati")
    if batch.status != AnalysisBatch.Status.RUNNING:
        raise ValidationError("Il lotto non è in esecuzione")
    if not BatchVideo.objects.filter(batch=batch, video_id=video_id).exists():
        raise ValidationError("Il video non appartiene al lotto")
    step, _ = PipelineStep.objects.select_for_update().get_or_create(
        run=run,
        video_id=video_id,
        name=name,
        unit_key=unit,
        defaults={"batch": batch, "config_hash": batch.config_hash},
    )
    if step.batch_id != batch.pk or step.config_hash != run.configuration.digest:
        raise ValidationError("Il passo appartiene a un altro lotto o configurazione")
    return step


def _require(step: PipelineStep, name: str, unit: str = "video") -> None:
    if not PipelineStep.objects.filter(
        run_id=step.run_id,
        video_id=step.video_id,
        name=name,
        unit_key=unit,
        status=PipelineStep.Status.COMPLETE,
        config_hash=step.config_hash,
    ).exists():
        raise ValidationError(f"Passo richiesto non completato: {name}/{unit}")


def _finish(step: PipelineStep) -> PipelineStep:
    step.status = PipelineStep.Status.COMPLETE
    step.started_at = step.started_at or timezone.now()
    step.finished_at = timezone.now()
    step.attempts = max(step.attempts, 1)
    step.error_code = step.error_message = ""
    step.retryable = False
    step.next_retry_at = None
    step.save()
    return step


@transaction.atomic
def save_transcription(batch_id: int, video_id: int, segments: list[Segment]) -> PipelineStep:
    step = _step(batch_id, video_id, "audio", "asr")
    if step.status == PipelineStep.Status.COMPLETE:
        return step
    _require(step, "preprocessing", "audio")
    if model_for_run(step.run, "asr").type != "asr":
        raise ValidationError("Il ruolo ASR non contiene un modello di trascrizione")
    validated = [Segment.model_validate(item.model_dump()) for item in segments]
    if any(a.start_ms > b.start_ms for a, b in pairwise(validated)):
        raise ValueError("Segmenti non ordinati")
    if any(not item.text.strip() for item in validated):
        raise ValueError("Segmento senza testo")
    for position, item in enumerate(validated):
        TranscriptSegment.objects.update_or_create(
            run_id=step.run_id,
            video_id=video_id,
            position=position,
            defaults={
                **item.model_dump(),
                "speaker": "",
                "chunk": None,
                "config_hash": step.config_hash,
            },
        )
    TranscriptSegment.objects.filter(
        run_id=step.run_id, video_id=video_id, position__gte=len(validated)
    ).delete()
    return _finish(step)


@transaction.atomic
def save_diarization(batch_id: int, video_id: int, turns: list[Turn]) -> PipelineStep:
    step = _step(batch_id, video_id, "audio")
    if step.status == PipelineStep.Status.COMPLETE:
        return step
    _require(step, "audio", "asr")
    if model_for_run(step.run, "diarization").type != "diarization":
        raise ValidationError("Il ruolo diarizzazione non contiene un modello appropriato")
    validated = [Turn.model_validate(item.model_dump()) for item in turns]
    rows = list(
        TranscriptSegment.objects.filter(run_id=step.run_id, video_id=video_id).order_by("position")
    )
    if [row.position for row in rows] != list(range(len(rows))):
        raise ValueError("Posizioni dei segmenti non contigue")
    segments = [
        Segment(start_ms=row.start_ms, end_ms=row.end_ms, text=row.text, confidence=row.confidence)
        for row in rows
    ]
    aligned = align_speakers(segments, validated)
    values = step.run.configuration.payload["settings"]
    blocks = build_transcript_blocks(
        aligned,
        validated,
        ChunkSettings(
            target_seconds=values["transcript_chunk_target_seconds"]["value"],
            max_seconds=values["transcript_chunk_max_seconds"]["value"],
        ),
    )
    for position, block in enumerate(blocks):
        chunk, _ = TranscriptChunk.objects.update_or_create(
            run_id=step.run_id,
            video_id=video_id,
            position=position,
            defaults={
                "start_ms": block.start_ms,
                "end_ms": block.end_ms,
                "text": block.text,
                "speakers": block.speakers,
                "config_hash": step.config_hash,
                "embedding": None,
                "embedding_model": None,
            },
        )
        for index in block.segment_positions:
            rows[index].speaker = aligned[index].speaker
            rows[index].chunk = chunk
            rows[index].save()
    TranscriptChunk.objects.filter(
        run_id=step.run_id, video_id=video_id, position__gte=len(blocks)
    ).delete()
    return _finish(step)


@transaction.atomic
def save_absent_audio(batch_id: int, video_id: int) -> PipelineStep:
    step = _step(batch_id, video_id, "audio")
    if step.status == PipelineStep.Status.COMPLETE:
        return step
    if not PipelineStep.objects.filter(
        run_id=step.run_id,
        video_id=video_id,
        name="preprocessing",
        unit_key="audio",
        status="skipped",
        error_code="no_audio_stream",
        config_hash=step.config_hash,
    ).exists():
        raise ValidationError("L'assenza audio non è confermata dal preprocessing")
    if (
        TranscriptSegment.objects.filter(run_id=step.run_id, video_id=video_id).exists()
        or TranscriptChunk.objects.filter(run_id=step.run_id, video_id=video_id).exists()
    ):
        raise ValidationError("Il video senza audio contiene segmenti")
    return _finish(step)


@transaction.atomic
def save_scene_description(
    batch_id: int, video_id: int, scene_id: int, output: VisualDescription
) -> PipelineStep:
    step = _step(batch_id, video_id, "visual", f"scene:{scene_id}")
    if step.status == PipelineStep.Status.COMPLETE:
        return step
    _require(step, "preprocessing", "scenes")
    if model_for_run(step.run, "visual").type != "vlm":
        raise ValidationError("Il ruolo visivo non contiene un modello multimodale")
    parsed = VisualDescription.model_validate(output.model_dump())
    scene = Scene.objects.get(
        pk=scene_id, run_id=step.run_id, video_id=video_id, config_hash=step.config_hash
    )
    scene.description = parsed.search_text()
    scene.structured_description = parsed.model_dump(mode="json")
    scene.embedding = None
    scene.embedding_model = None
    scene.save()
    return _finish(step)


@transaction.atomic
def save_document_embeddings(
    batch_id: int,
    video_id: int,
    source: Literal["transcript", "visual"],
    document_ids: list[int],
    vectors: list[list[float]],
    model_id: int,
) -> PipelineStep:
    if source not in {"transcript", "visual"}:
        raise ValueError("Fonte embedding non valida")
    step = _step(batch_id, video_id, f"{source}_embedding")
    if step.status == PipelineStep.Status.COMPLETE:
        return step
    record = model_for_run(step.run, "embedding")
    if record.pk != model_id or record.type != "embedding":
        raise ValidationError("Il modello embedding non corrisponde alla run")
    if source == "transcript":
        _require(step, "audio")
        documents = list(
            TranscriptChunk.objects.filter(run_id=step.run_id, video_id=video_id).order_by(
                "position"
            )
        )
    else:
        _require(step, "preprocessing", "scenes")
        documents = list(
            Scene.objects.filter(run_id=step.run_id, video_id=video_id).order_by("position")
        )
        for document in documents:
            _require(step, "visual", f"scene:{document.pk}")
    if document_ids != [document.pk for document in documents]:
        raise ValidationError("Gli embedding non corrispondono ai documenti ordinati del video")
    checked = validate_embeddings(vectors, count=len(documents), dimension=EMBEDDING_DIMENSION)
    for document, vector in zip(documents, checked, strict=True):
        document.embedding = vector
        document.embedding_model = record
        document.save()
    return _finish(step)


@transaction.atomic
def mark_video_indexed(batch_id: int, video_id: int) -> PipelineStep:
    step = _step(batch_id, video_id, "indexed")
    if step.status == PipelineStep.Status.COMPLETE:
        return step
    _require(step, "transcript_embedding")
    speech_only = (
        step.run.configuration.payload.get("settings", {}).get("analysis_sources", {}).get("value")
        == "speech"
    )
    if not speech_only:
        _require(step, "visual_embedding")
    if (
        speech_only
        and not TranscriptChunk.objects.filter(
            run_id=step.run_id, video_id=video_id, config_hash=step.config_hash
        ).exists()
    ):
        raise ValidationError("Il video non contiene blocchi di parlato indicizzabili")
    record = model_for_run(step.run, "embedding")
    for model in (TranscriptChunk,) if speech_only else (TranscriptChunk, Scene):
        for document in model.objects.filter(run_id=step.run_id, video_id=video_id):
            if document.embedding is None or document.embedding_model_id != record.pk:
                raise ValidationError("Documento privo di embedding della run")
            if document.config_hash != step.config_hash:
                raise ValidationError("Documento di un'altra configurazione")
    return _finish(step)
