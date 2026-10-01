"""Unità di inferenza riprendibili, invocate dal controllore con runtime già caricato."""

from pathlib import Path
from typing import Literal

from django.conf import settings

from chevede.adapters.contracts import Diarizer, Embedder, Transcriber
from chevede.adapters.runtime import AnalysisFailure
from chevede.core.analysis_storage import (
    save_absent_audio,
    save_diarization,
    save_document_embeddings,
    save_transcription,
)
from chevede.core.models import (
    AnalysisBatch,
    PipelineStep,
    Scene,
    TranscriptChunk,
    TranscriptSegment,
)
from chevede.core.preprocessing import audio_path
from chevede.core.runtime_factory import model_for_run


def completed_unit(
    batch: AnalysisBatch, video_id: int, name: str, unit: str = "video"
) -> PipelineStep | None:
    return PipelineStep.objects.filter(
        batch=batch,
        run_id=batch.run_id,
        video_id=video_id,
        name=name,
        unit_key=unit,
        status=PipelineStep.Status.COMPLETE,
        config_hash=batch.config_hash,
    ).first()


def transcribe_video(
    batch: AnalysisBatch,
    video_id: int,
    adapter: Transcriber,
    *,
    work_root: Path | None = None,
) -> PipelineStep:
    previous = completed_unit(batch, video_id, "audio", "asr") or completed_unit(
        batch, video_id, "audio"
    )
    if previous is not None:
        return previous
    if PipelineStep.objects.filter(
        run_id=batch.run_id,
        video_id=video_id,
        name="preprocessing",
        unit_key="audio",
        status="skipped",
        error_code="no_audio_stream",
    ).exists():
        return save_absent_audio(batch.pk, video_id)
    record = model_for_run(batch.run, "asr")
    source = audio_path(work_root or settings.WORK_DIR, batch.run_id, video_id)
    if not source.is_file():
        raise AnalysisFailure("missing_audio_artifact", retryable=True)
    language = batch.run.configuration.payload["settings"]["asr_language"]["value"]
    segments = adapter.transcribe(
        source, language, {**record.runtime_parameters, "vad_filter": True}
    )
    return save_transcription(batch.pk, video_id, segments)


def diarize_video(
    batch: AnalysisBatch,
    video_id: int,
    adapter: Diarizer,
    *,
    work_root: Path | None = None,
) -> PipelineStep:
    previous = completed_unit(batch, video_id, "audio")
    if previous is not None:
        return previous
    record = model_for_run(batch.run, "diarization")
    if completed_unit(batch, video_id, "audio", "asr") is None:
        raise AnalysisFailure("transcription_not_ready")
    if not TranscriptSegment.objects.filter(run_id=batch.run_id, video_id=video_id).exists():
        return save_diarization(batch.pk, video_id, [])
    source = audio_path(work_root or settings.WORK_DIR, batch.run_id, video_id)
    if not source.is_file():
        raise AnalysisFailure("missing_audio_artifact", retryable=True)
    turns = adapter.diarize(source, record.runtime_parameters)
    return save_diarization(batch.pk, video_id, turns)


def embed_video(
    batch: AnalysisBatch,
    video_id: int,
    source: Literal["transcript", "visual"],
    adapter: Embedder,
    *,
    device: str,
) -> PipelineStep:
    if source not in {"transcript", "visual"}:
        raise ValueError("Fonte embedding non valida")
    previous = completed_unit(batch, video_id, f"{source}_embedding")
    if previous is not None:
        return previous
    record = model_for_run(batch.run, "embedding")
    model = TranscriptChunk if source == "transcript" else Scene
    documents = list(
        model.objects.filter(run_id=batch.run_id, video_id=video_id).order_by("position")
    )
    texts = [
        document.text if isinstance(document, TranscriptChunk) else document.description
        for document in documents
    ]
    if any(not text.strip() for text in texts):
        raise AnalysisFailure("document_text_missing")
    vectors = adapter.embed(texts, device) if texts else []
    return save_document_embeddings(
        batch.pk, video_id, source, [item.pk for item in documents], vectors, record.pk
    )
