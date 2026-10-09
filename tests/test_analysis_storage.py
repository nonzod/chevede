from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError

from chevede.adapters.contracts import Segment, Turn
from chevede.adapters.fakes import FakeDiarizer, FakeEmbedder, FakeTranscriber
from chevede.adapters.runtime import AnalysisFailure
from chevede.core.analysis_operations import diarize_video, embed_video, transcribe_video
from chevede.core.analysis_storage import (
    VisualDescription,
    mark_video_indexed,
    save_absent_audio,
    save_diarization,
    save_document_embeddings,
    save_scene_description,
    save_transcription,
)
from chevede.core.configuration import ModelSnapshot
from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.embedding_schema import EMBEDDING_DIMENSION
from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    Archive,
    BatchVideo,
    HardwareProfile,
    ModelRecord,
    PipelineStep,
    RunVideo,
    Scene,
    TranscriptChunk,
    TranscriptSegment,
    Video,
)
from chevede.core.preprocessing import audio_path
from chevede.core.query_plan import QueryPlan
from chevede.core.run_service import publish_analysis_run
from chevede.core.search import QueryEmbeddings, hybrid_search
from chevede.core.setting_catalog import seed_system_settings


def vector() -> list[float]:
    return [1.0, *([0.0] * (EMBEDDING_DIMENSION - 1))]


def fixture() -> tuple[Any, AnalysisBatch, Video, ModelRecord, list[Scene]]:
    seed_system_settings()
    user = get_user_model().objects.create_user(username="reader")
    group = Group.objects.create(name="readers")
    user.groups.add(group)
    archive = Archive.objects.create(name="sample", mount_path="/archives/sample")
    archive.allowed_groups.add(group)
    video = Video.objects.create(
        archive=archive, title="Barca", filename="barca.mp4", relative_path="barca.mp4"
    )
    profile = HardwareProfile.objects.create(name="fixture")
    payload = build_configuration_payload(profile, model_records={}, prompt_versions={})
    records = {}
    for role, kind, runtime in [
        ("asr", "asr", "faster_whisper"),
        ("diarization", "diarization", "pyannote"),
        ("visual", "vlm", "vllm"),
        ("embedding", "embedding", "sentence_transformers"),
    ]:
        record = ModelRecord.objects.create(
            name=role,
            type=kind,
            runtime=runtime,
            local_path=f"/models/{role}",
            revision="test",
            checksum="a" * 64,
            license_name="fixture",
        )
        records[role] = record
        payload.models[role] = ModelSnapshot(
            record_id=record.pk,
            revision=record.revision,
            checksum=record.checksum,
            runtime=record.runtime,
            params=record.runtime_parameters,
        )
    run = AnalysisRun.objects.create(
        name="fixture", configuration=get_configuration_snapshot(payload)
    )
    RunVideo.objects.create(run=run, video=video)
    run.status = "running"
    run.save()
    batch = AnalysisBatch.objects.create(run=run, status="running")
    BatchVideo.objects.create(batch=batch, video=video, position=0)
    for unit in ["audio", "scenes"]:
        PipelineStep.objects.create(
            run=run, video=video, name="preprocessing", unit_key=unit, status="complete"
        )
    scenes = [
        Scene.objects.create(
            run=run,
            video=video,
            position=index,
            start_ms=index * 1000,
            end_ms=(index + 1) * 1000,
            representative_frame=f"{index}.jpg",
        )
        for index in range(2)
    ]
    return user, batch, video, records["embedding"], scenes


def description() -> VisualDescription:
    return VisualDescription(
        description="Una barca sul mare",
        environment="esterno, mare",
        visible_elements=["barca", "acqua"],
        people_count=0,
        actions=[],
        readable_text=[],
        certainty_level="alta",
    )


@pytest.mark.django_db
def test_persisted_analysis_becomes_searchable_only_after_indexing_and_publication() -> None:
    user, batch, video, embedding, scenes = fixture()
    segments = [
        Segment(start_ms=0, end_ms=900, text="mare", confidence=0.9),
        Segment(start_ms=1000, end_ms=1800, text="barca", confidence=0.8),
    ]
    save_transcription(batch.pk, video.pk, segments)
    save_transcription(batch.pk, video.pk, segments)
    assert TranscriptSegment.objects.count() == 2
    save_diarization(batch.pk, video.pk, [Turn(start_ms=0, end_ms=2000, speaker="Voce 1")])
    save_diarization(
        batch.pk, video.pk, []
    )  # Una ripetizione non modifica il risultato completato.
    chunks = list(TranscriptChunk.objects.order_by("position"))
    assert len(chunks) == 1 and chunks[0].text == "mare barca"
    assert set(TranscriptSegment.objects.values_list("speaker", flat=True)) == {"Voce 1"}
    with pytest.raises(ValidationError):
        mark_video_indexed(batch.pk, video.pk)
    save_document_embeddings(
        batch.pk, video.pk, "transcript", [chunks[0].pk], [vector()], embedding.pk
    )
    for scene in scenes:
        save_scene_description(batch.pk, video.pk, scene.pk, description())
    save_document_embeddings(
        batch.pk,
        video.pk,
        "visual",
        [scene.pk for scene in scenes],
        [vector(), vector()],
        embedding.pk,
    )
    mark_video_indexed(batch.pk, video.pk)
    mark_video_indexed(batch.pk, video.pk)
    run = batch.run
    run.status = "complete"
    run.save()
    publish_analysis_run(run.pk)
    plan = QueryPlan.model_validate(
        {
            "vincoli": [{"fonte": "parlato", "testo": "mare"}],
            "combinazione": "tutti_nello_stesso_video",
            "granularita": "scena",
            "filtri": {},
            "limite": 10,
        }
    )
    results = hybrid_search(
        user, plan, QueryEmbeddings(embedding.pk, lambda texts: [vector() for _ in texts])
    )
    assert results[0].evidence[0].text == "mare barca"
    assert results[0].path == video.file_path
    assert results[0].start_ms == 0 and results[0].end_ms == 1800
    with pytest.raises(ValidationError):
        save_transcription(batch.pk, video.pk, [])


@pytest.mark.django_db
def test_embedding_commit_rejects_missing_descriptions_wrong_model_and_bad_vectors() -> None:
    _, batch, video, embedding, scenes = fixture()
    ids = [scene.pk for scene in scenes]
    save_scene_description(batch.pk, video.pk, scenes[0].pk, description())
    with pytest.raises(ValidationError):
        save_document_embeddings(
            batch.pk, video.pk, "visual", ids, [vector(), vector()], embedding.pk
        )
    save_scene_description(batch.pk, video.pk, scenes[1].pk, description())
    with pytest.raises(ValidationError):
        save_document_embeddings(
            batch.pk, video.pk, "visual", ids, [vector(), vector()], embedding.pk + 1
        )
    with pytest.raises(ValidationError):
        save_document_embeddings(
            batch.pk, video.pk, "visual", ids[::-1], [vector(), vector()], embedding.pk
        )
    with pytest.raises((AnalysisFailure, ValueError)):
        save_document_embeddings(
            batch.pk, video.pk, "visual", ids, [vector(), [float("nan")]], embedding.pk
        )
    assert Scene.objects.filter(embedding__isnull=False).count() == 0
    assert not PipelineStep.objects.filter(name="visual_embedding").exists()


@pytest.mark.django_db
def test_failed_segment_write_rolls_back_data_and_completion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, batch, video, _, _ = fixture()
    original = TranscriptSegment.save

    def fail_second(self: TranscriptSegment, *args: Any, **kwargs: Any) -> None:
        if self.position == 1:
            raise RuntimeError("database failure")
        original(self, *args, **kwargs)

    segments = [
        Segment(start_ms=n * 1000, end_ms=n * 1000 + 900, text="mare", confidence=0.9)
        for n in range(2)
    ]
    with monkeypatch.context() as patch:
        patch.setattr(TranscriptSegment, "save", fail_second)
        with pytest.raises(RuntimeError):
            save_transcription(batch.pk, video.pk, segments)
    assert TranscriptSegment.objects.count() == 0
    assert not PipelineStep.objects.filter(name="audio").exists()
    save_transcription(batch.pk, video.pk, segments)
    assert TranscriptSegment.objects.count() == 2


@pytest.mark.django_db
def test_missing_audio_requires_evidence_and_creates_no_fake_transcription() -> None:
    _, batch, video, embedding, _ = fixture()
    with pytest.raises(ValidationError):
        save_absent_audio(batch.pk, video.pk)
    PipelineStep.objects.filter(run=batch.run, name="preprocessing", unit_key="audio").update(
        status="skipped", error_code="no_audio_stream"
    )
    save_absent_audio(batch.pk, video.pk)
    save_document_embeddings(batch.pk, video.pk, "transcript", [], [], embedding.pk)
    assert not TranscriptSegment.objects.exists()
    assert not TranscriptChunk.objects.exists()


@pytest.mark.django_db
def test_runtime_operations_skip_completed_inference_and_use_saved_texts(tmp_path: Path) -> None:
    _, batch, video, _, _ = fixture()
    audio = audio_path(tmp_path, batch.run_id, video.pk)
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"fake audio consumed only by fake adapters")
    transcriber = Mock(
        wraps=FakeTranscriber([Segment(start_ms=0, end_ms=1000, text="mare", confidence=0.8)])
    )
    diarizer = Mock(wraps=FakeDiarizer([Turn(start_ms=0, end_ms=1000, speaker="Voce 1")]))
    embedder = Mock(wraps=FakeEmbedder([vector()]))
    for _ in range(2):
        transcribe_video(batch, video.pk, transcriber, work_root=tmp_path)
        diarize_video(batch, video.pk, diarizer, work_root=tmp_path)
        embed_video(batch, video.pk, "transcript", embedder, device="cuda:0")
    transcriber.transcribe.assert_called_once_with(audio, "auto", {"vad_filter": True})
    diarizer.diarize.assert_called_once_with(audio, {})
    embedder.embed.assert_called_once_with(["mare"], "cuda:0")
    assert TranscriptChunk.objects.get().embedding_model_id is not None


@pytest.mark.django_db
def test_silence_completes_without_diarization_or_embedding_calls(tmp_path: Path) -> None:
    _, batch, video, _, _ = fixture()
    audio = audio_path(tmp_path, batch.run_id, video.pk)
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"fake silence")
    transcriber = FakeTranscriber([])
    diarizer, embedder = Mock(), Mock()
    transcribe_video(batch, video.pk, transcriber, work_root=tmp_path)
    diarize_video(batch, video.pk, diarizer, work_root=tmp_path)
    embed_video(batch, video.pk, "transcript", embedder, device="cpu")
    diarizer.diarize.assert_not_called()
    embedder.embed.assert_not_called()
    assert not TranscriptChunk.objects.exists()
