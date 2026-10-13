from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.db import connection
from pydantic import ValidationError

from chevede.core.chat_results import visible_results
from chevede.core.configuration import ModelSnapshot
from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.embedding_schema import EMBEDDING_DIMENSION
from chevede.core.models import (
    AnalysisRun,
    Archive,
    HardwareProfile,
    ModelRecord,
    PipelineStep,
    RunVideo,
    Scene,
    SystemSetting,
    TranscriptChunk,
    TranscriptSegment,
    Video,
)
from chevede.core.query_plan import Constraint, Filters, QueryPlan
from chevede.core.run_service import publish_analysis_run
from chevede.core.search import QueryEmbeddings, SearchUnavailable, hybrid_search
from chevede.core.setting_catalog import seed_system_settings


def vector(axis: int = 0) -> list[float]:
    values = [0.0] * EMBEDDING_DIMENSION
    values[axis] = 1.0
    return values


def plan(source: str = "visivo", text: str = "mare") -> QueryPlan:
    return QueryPlan.model_validate(
        {
            "vincoli": [{"fonte": source, "testo": text}],
            "combinazione": "tutti_nello_stesso_video",
            "granularita": "scena",
            "filtri": {},
            "limite": 10,
        }
    )


def fixture(*, sources: str = "full") -> tuple[Any, AnalysisRun, ModelRecord, Video, Video]:
    seed_system_settings()
    profile = HardwareProfile.objects.create(name="search-test")
    group = Group.objects.create(name="readers")
    user = get_user_model().objects.create_user(username="reader")
    user.groups.add(group)
    allowed = Archive.objects.create(name="allowed", mount_path="/archives/allowed")
    allowed.allowed_groups.add(group)
    hidden = Archive.objects.create(name="hidden", mount_path="/archives/hidden")
    hidden_video = Video.objects.create(
        archive=hidden, relative_path="hidden.mp4", filename="hidden.mp4", title="Segreto"
    )
    video = Video.objects.create(
        archive=allowed,
        relative_path="boat.mp4",
        filename="boat.mp4",
        title="Barca al mare",
        catalog_metadata={
            "recorded_on": "2025-06-01",
            "categories": ["viaggi"],
            "location": "Città",
        },
    )
    record = ModelRecord.objects.create(
        name="fixture",
        type="embedding",
        runtime="sentence_transformers",
        local_path="/models/embedding-fixture",
        revision="one",
        checksum="a" * 64,
        license_name="fixture",
    )
    payload = build_configuration_payload(profile, model_records={}, prompt_versions={})
    if sources == "speech":
        from chevede.core.configuration import SettingSnapshot

        payload.settings["analysis_sources"] = SettingSnapshot(version=2, value="speech")
    payload.models["embedding"] = ModelSnapshot(
        record_id=record.pk,
        revision=record.revision,
        checksum=record.checksum,
        runtime=record.runtime,
        params={},
    )
    run = AnalysisRun.objects.create(
        name="search", configuration=get_configuration_snapshot(payload)
    )
    for selected in [hidden_video, video]:
        RunVideo.objects.create(run=run, video=selected)
        PipelineStep.objects.create(run=run, video=selected, name="indexed", status="complete")
    run.status = AnalysisRun.Status.COMPLETE
    run.save()
    publish_analysis_run(run.pk)
    return user, run, record, video, hidden_video


def scene(
    run: AnalysisRun,
    record: ModelRecord,
    video: Video,
    text: str,
    *,
    position: int = 0,
    axis: int | None = 0,
) -> Scene:
    return Scene.objects.create(
        run=run,
        video=video,
        position=position,
        start_ms=position * 1000,
        end_ms=(position + 1) * 1000,
        representative_frame=f"frame-{position}.jpg",
        description=text,
        embedding=vector(axis) if axis is not None else None,
        embedding_model=record if axis is not None else None,
    )


@pytest.mark.django_db
def test_rrf_combines_dense_and_lexical_ranks_and_keeps_db_metadata() -> None:
    user, run, record, video, hidden = fixture()
    scene(run, record, hidden, "mare mare mare")
    best = scene(run, record, video, "mare")
    scene(run, record, video, "mare lontano", position=1, axis=None)
    results = hybrid_search(
        user, plan(), QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
    )
    assert results[0].evidence[0].artifact_id == best.pk
    assert results[0].score == pytest.approx(2 / 61)
    assert len(results) == 2
    assert results[0].title == "Barca al mare"
    assert results[0].path == "/archives/allowed/boat.mp4"
    assert results[0].start_ms == 0
    assert all(result.video_id == video.pk for result in results)
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('hnsw.iterative_scan')")
        assert cursor.fetchone()[0] == "strict_order"


@pytest.mark.django_db
def test_video_granularity_keeps_evidence_minute() -> None:
    user, run, record, video, _ = fixture()
    scene(run, record, video, "mare", position=61)
    query = plan()
    query.granularita = "video"
    embeddings = QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])

    results = hybrid_search(user, query, embeddings)
    assert len(results) == 1
    assert results[0].start_ms == 61_000
    assert results[0].evidence[0].start_ms == 61_000

    catalog_query = plan("catalogo", "Barca")
    catalog_query.granularita = "video"
    catalog_results = hybrid_search(user, catalog_query, None)
    assert len(catalog_results) == 1
    assert catalog_results[0].start_ms is None


@pytest.mark.django_db
def test_video_granularity_uses_highest_scoring_timed_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, run, record, video, _ = fixture()
    weaker = scene(run, record, video, "primo", position=61)
    stronger = scene(run, record, video, "secondo", position=120)

    def rank_source(
        source: str, text: str, vector: list[float], **kwargs: Any
    ) -> list[tuple[int, float]]:
        return [(weaker.pk, 0.1)] if text == "primo" else [(stronger.pk, 0.5)]

    monkeypatch.setattr("chevede.core.search._rank_source", rank_source)
    query = plan("visivo", "primo")
    query.vincoli.append(Constraint(fonte="visivo", testo="secondo"))
    query.granularita = "video"

    results = hybrid_search(
        user, query, QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
    )
    assert len(results) == 1
    assert results[0].start_ms == 120_000
    assert {item.start_ms for item in results[0].evidence} == {61_000, 120_000}


@pytest.mark.django_db
def test_filters_and_permissions_are_applied_before_candidate_limit() -> None:
    user, run, record, video, hidden = fixture()
    for n in range(5):
        scene(run, record, hidden, "mare", position=n)
    scene(run, record, video, "mare")
    limit = SystemSetting.objects.get(key="search_candidates_per_constraint")
    limit.value = 1
    limit.save()
    query = plan()
    query.filtri = Filters.model_validate(
        {
            "categoria": "viaggi",
            "luogo": "citta",
            "periodo": {"da": "2025-01-01", "a": "2025-12-31"},
        }
    )
    encoded = QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
    assert [result.video_id for result in hybrid_search(user, query, encoded)] == [video.pk]
    query.filtri.archivio = hidden.archive_id
    assert hybrid_search(user, query, encoded) == []
    assert hybrid_search(AnonymousUser(), plan(), encoded) == []
    user.groups.clear()
    assert hybrid_search(user, plan(), encoded) == []


@pytest.mark.django_db
def test_visual_and_spoken_constraints_intersect_per_video_without_crossing_sources() -> None:
    user, run, record, video, _ = fixture()
    scene(run, record, video, "montagna", axis=1)
    TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=5000,
        end_ms=10000,
        text="mare",
        speakers=["Voce 1"],
        embedding=vector(),
        embedding_model=record,
    )
    encoded = QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
    assert hybrid_search(user, plan("visivo"), encoded) == []
    assert hybrid_search(user, plan("parlato"), encoded)[0].evidence[0].source == "parlato"
    query = plan("parlato")
    query.vincoli.append(Constraint(fonte="visivo", testo="mare"))
    assert hybrid_search(user, query, encoded) == []
    scene(run, record, video, "mare", position=1)
    results = hybrid_search(user, query, encoded)
    assert results
    assert all({item.constraint_index for item in result.evidence} == {0, 1} for result in results)


@pytest.mark.django_db
def test_speech_run_never_returns_visual_evidence() -> None:
    user, run, record, video, _ = fixture(sources="speech")
    scene(run, record, video, "mare")
    TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=5000,
        end_ms=10000,
        text="mare",
        speakers=["Voce 1"],
        embedding=vector(),
        embedding_model=record,
    )
    encoded = QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])

    assert hybrid_search(user, plan("visivo"), encoded) == []
    assert hybrid_search(user, plan("visivo"), None) == []
    mixed = plan("visivo")
    mixed.vincoli.append(Constraint(fonte="parlato", testo="mare"))
    mixed.combinazione = "almeno_uno"
    results = hybrid_search(user, mixed, encoded)
    assert len(results) == 1
    assert {item.source for item in results[0].evidence} == {"parlato"}


@pytest.mark.django_db
def test_spoken_phrase_uses_segment_minute_and_survives_history_refresh() -> None:
    user, run, record, video, _ = fixture(sources="speech")
    chunk = TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=58140,
        end_ms=82830,
        text="Dai, tu la firmi senza data, arrivederci",
        speakers=["Voce 1"],
        embedding=vector(),
        embedding_model=record,
    )
    segment = TranscriptSegment.objects.create(
        run=run,
        video=video,
        chunk=chunk,
        position=0,
        start_ms=63080,
        end_ms=70880,
        text="Tu la firmi senza data",
        speaker="Voce 1",
        confidence=0.9,
    )
    encoded = QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])

    result = hybrid_search(user, plan("parlato", "Tu la firmi senza date"), encoded)[0]
    assert result.start_ms == segment.start_ms
    assert result.evidence[0].segment_id == segment.pk
    shown = visible_results(user, run.pk, [result.model_dump(mode="json")])
    assert shown[0]["start_ms"] == segment.start_ms
    assert shown[0]["evidence"][0]["text"] == segment.text


@pytest.mark.django_db
def test_unpublished_run_and_wrong_embedding_model_are_not_used() -> None:
    user, run, record, video, _ = fixture()
    scene(run, record, video, "mare")
    encoded = QueryEmbeddings(record.pk + 1, lambda texts: [vector() for _ in texts])
    with pytest.raises(SearchUnavailable):
        hybrid_search(user, plan(), encoded)
    run.published = False
    run.published_at = None
    run.save()
    with pytest.raises(SearchUnavailable):
        hybrid_search(
            user, plan(), QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
        )


@pytest.mark.django_db
def test_catalog_search_does_not_require_an_embedding_and_sql_text_is_data() -> None:
    user, _, _, video, _ = fixture()
    query = plan("catalogo", "Barca")
    assert hybrid_search(user, query, None)[0].video_id == video.pk
    query.vincoli[0].testo = "'; DROP TABLE core_video; --"
    assert hybrid_search(user, query, None) == []
    assert Video.objects.count() == 2


def test_plan_rejects_sql_permissions_and_invalid_periods() -> None:
    data = plan().model_dump()
    for forbidden in ["sql", "allowed_archive_ids", "user_id"]:
        with pytest.raises(ValidationError):
            QueryPlan.model_validate({**data, forbidden: "untrusted"})
    with pytest.raises(ValidationError):
        Filters.model_validate({"periodo": {"da": "2026-01-01", "a": "2025-01-01"}})
    with pytest.raises(ValidationError):
        Constraint(fonte="visivo", testo="  ")
