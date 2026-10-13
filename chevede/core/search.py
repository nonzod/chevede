"""Ricerca ibrida con filtri prima del ranking e RRF eseguita in PostgreSQL."""

import json
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from django.db import connection, transaction
from pydantic import BaseModel

from chevede.adapters.runtime import validate_embeddings
from chevede.core.embedding_schema import EMBEDDING_DIMENSION
from chevede.core.models import AnalysisRun, Scene, SystemSetting, TranscriptChunk
from chevede.core.permissions import accessible_archives, accessible_videos
from chevede.core.query_plan import Constraint, QueryPlan


class SearchUnavailable(Exception):
    pass


@dataclass(frozen=True)
class QueryEmbeddings:
    model_id: int
    encode: Callable[[list[str]], list[list[float]]]


class Evidence(BaseModel):
    constraint_index: int
    source: Literal["visivo", "parlato", "catalogo"]
    artifact_id: int
    segment_id: int | None = None
    start_ms: int | None
    end_ms: int | None
    text: str
    score: float


class SearchResult(BaseModel):
    video_id: int
    run_id: int
    title: str
    archive: str
    filename: str
    path: str
    start_ms: int | None
    end_ms: int | None
    score: float
    uncertain: bool
    evidence: list[Evidence]


def _configuration() -> dict[str, Any]:
    keys = [
        "search_candidates_per_constraint",
        "search_rrf_k",
        "search_max_cosine_distance",
        "search_hnsw_ef_search",
        "search_hnsw_max_scan_tuples",
        "search_uncertain_score",
        "chat_max_constraints",
        "chat_max_results",
    ]
    result = dict(SystemSetting.objects.filter(key__in=keys).values_list("key", "value"))
    if set(result) != set(keys):
        raise SearchUnavailable("Impostazioni di ricerca incomplete")
    return result


def _filters(plan: QueryPlan, archive_ids: list[int]) -> tuple[str, dict[str, Any]]:
    clauses = ["v.present", "v.archive_id = ANY(%(archive_ids)s)"]
    params: dict[str, Any] = {"archive_ids": archive_ids}
    filters = plan.filtri
    if filters.archivio is not None:
        clauses.append("v.archive_id = %(archive_id)s")
        params["archive_id"] = filters.archivio
    if filters.titolo is not None:
        clauses.append("position(lower(%(title)s) in lower(v.title)) > 0")
        params["title"] = filters.titolo
    if filters.categoria is not None:
        clauses.append("v.catalog_metadata->'categories' ? %(category)s")
        params["category"] = filters.categoria
    if filters.luogo is not None:
        clauses.append(
            "unaccent(lower(v.catalog_metadata->>'location')) = unaccent(lower(%(location)s))"
        )
        params["location"] = filters.luogo
    if filters.periodo is not None:
        if filters.periodo.da is not None:
            clauses.append("v.catalog_metadata->>'recorded_on' >= %(date_from)s")
            params["date_from"] = filters.periodo.da.isoformat()
        if filters.periodo.a is not None:
            clauses.append("v.catalog_metadata->>'recorded_on' <= %(date_to)s")
            params["date_to"] = filters.periodo.a.isoformat()
    return " AND ".join(clauses), params


def _rank_source(
    source: Literal["visivo", "parlato"],
    text: str,
    vector: list[float],
    *,
    filters: str,
    params: dict[str, Any],
) -> list[tuple[int, float]]:
    table = {"visivo": "core_scene", "parlato": "core_transcriptchunk"}[source]
    # Gli identificatori sono una whitelist interna; ogni valore del piano
    # viene passato separatamente al driver PostgreSQL.
    common = f"""
        FROM {table} d JOIN core_video v ON v.id = d.video_id
        JOIN core_analysisrun r ON r.id = d.run_id
        WHERE d.run_id = %(run_id)s AND r.published AND r.status = 'complete'
          AND d.config_hash = %(config_hash)s AND {filters}
    """
    sql = f"""
        WITH dense_candidates AS (
            SELECT d.id, d.embedding <=> %(vector)s::vector AS distance
            {common}
              AND d.embedding_model_id = %(model_id)s AND d.embedding IS NOT NULL
              AND d.embedding <=> %(vector)s::vector <= %(max_distance)s
            ORDER BY d.embedding <=> %(vector)s::vector LIMIT %(candidates)s
        ), dense AS (
            SELECT id, row_number() OVER (ORDER BY distance, id) AS rank FROM dense_candidates
        ), lexical_candidates AS (
            SELECT d.id, ts_rank_cd(d.search_document, websearch_to_tsquery('public.chevede_italian', %(text)s)) AS relevance
            {common}
              AND d.search_document @@ websearch_to_tsquery('public.chevede_italian', %(text)s)
            ORDER BY relevance DESC, d.id LIMIT %(candidates)s
        ), lexical AS (
            SELECT id, row_number() OVER (ORDER BY relevance DESC, id) AS rank FROM lexical_candidates
        ), ranked AS (
            SELECT id, rank FROM dense UNION ALL SELECT id, rank FROM lexical
        )
        SELECT id, sum(1.0 / (%(rrf_k)s + rank)) AS score FROM ranked
        GROUP BY id ORDER BY score DESC, id LIMIT %(candidates)s
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, {**params, "text": text, "vector": json.dumps(vector)})
        return [(row[0], float(row[1])) for row in cursor.fetchall()]


def _catalog_hits(text: str, *, filters: str, params: dict[str, Any]) -> list[tuple[int, float]]:
    sql = f"""
        WITH candidates AS (
            SELECT v.id, ts_rank_cd(to_tsvector('public.chevede_italian', v.title || ' ' || v.filename),
                websearch_to_tsquery('public.chevede_italian', %(text)s)) AS relevance
            FROM core_video v JOIN core_runvideo rv ON rv.video_id = v.id
            JOIN core_analysisrun r ON r.id = rv.run_id
            WHERE rv.run_id = %(run_id)s AND r.published AND r.status = 'complete'
              AND {filters}
              AND to_tsvector('public.chevede_italian', v.title || ' ' || v.filename)
                  @@ websearch_to_tsquery('public.chevede_italian', %(text)s)
            ORDER BY relevance DESC, v.id LIMIT %(candidates)s
        ), ranked AS (
            SELECT id, row_number() OVER (ORDER BY relevance DESC, id) AS rank FROM candidates
        ) SELECT id, 1.0 / (%(rrf_k)s + rank) AS score FROM ranked ORDER BY score DESC, id
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, {**params, "text": text})
        return [(row[0], float(row[1])) for row in cursor.fetchall()]


@transaction.atomic
def _matched_segments(
    run_id: int, config_hash: str, chunk_ids: list[int], text: str
) -> dict[int, tuple[int, int, int, str]]:
    if not chunk_ids:
        return {}
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT DISTINCT ON (chunk_id) chunk_id, id, start_ms, end_ms, text
            FROM core_transcriptsegment
            WHERE run_id = %s AND config_hash = %s AND chunk_id = ANY(%s)
              AND to_tsvector('public.chevede_italian', text)
                  @@ websearch_to_tsquery('public.chevede_italian', %s)
            ORDER BY chunk_id,
              ts_rank_cd(to_tsvector('public.chevede_italian', text),
                         websearch_to_tsquery('public.chevede_italian', %s)) DESC,
              start_ms, id
            """,
            [run_id, config_hash, chunk_ids, text, text],
        )
        return {row[0]: (row[1], row[2], row[3], row[4]) for row in cursor.fetchall()}


def hybrid_search(
    user: Any,
    plan: QueryPlan,
    embeddings: QueryEmbeddings | None,
    *,
    expected_run_id: int | None = None,
    configuration: dict[str, Any] | None = None,
) -> list[SearchResult]:
    config = _configuration() if configuration is None else configuration
    if (
        len(plan.vincoli) > config["chat_max_constraints"]
        or plan.limite > config["chat_max_results"]
    ):
        raise ValueError("Il piano supera i limiti configurati")
    archive_ids = list(accessible_archives(user).values_list("pk", flat=True))
    if not archive_ids:
        return []
    run = (
        AnalysisRun.objects.filter(published=True, status=AnalysisRun.Status.COMPLETE)
        .select_related("configuration")
        .first()
    )
    if run is None:
        raise SearchUnavailable("Non è ancora disponibile una run pubblicata")
    if expected_run_id is not None and run.pk != expected_run_id:
        raise SearchUnavailable("La run pubblicata è cambiata: ripetere la ricerca")
    speech_only = (
        run.configuration.payload.get("settings", {}).get("analysis_sources", {}).get("value")
        == "speech"
    )
    if speech_only and all(item.fonte == "visivo" for item in plan.vincoli):
        return []
    model = run.configuration.model_references.filter(role="embedding").first()
    semantic = [item for item in plan.vincoli if item.fonte != "catalogo"]
    if semantic and (model is None or embeddings is None or embeddings.model_id != model.model_id):
        raise SearchUnavailable("Serve il modello embedding della run pubblicata")
    vectors: dict[str, list[float]] = {}
    if semantic and embeddings is not None:
        texts = list(dict.fromkeys(item.testo for item in semantic))
        encoded = validate_embeddings(
            embeddings.encode(texts), count=len(texts), dimension=EMBEDDING_DIMENSION
        )
        vectors = dict(zip(texts, encoded, strict=True))
    filters, params = _filters(plan, archive_ids)
    params.update(
        run_id=run.pk,
        config_hash=run.configuration.digest,
        model_id=model.model_id if model is not None else None,
        candidates=config["search_candidates_per_constraint"],
        rrf_k=config["search_rrf_k"],
        max_distance=config["search_max_cosine_distance"],
    )
    with connection.cursor() as cursor:
        for key, value in (
            ("hnsw.iterative_scan", "strict_order"),
            ("hnsw.ef_search", config["search_hnsw_ef_search"]),
            ("hnsw.max_scan_tuples", config["search_hnsw_max_scan_tuples"]),
        ):
            cursor.execute("SELECT set_config(%s, %s, true)", [key, str(value)])
    matches: dict[int, list[Evidence]] = defaultdict(list)
    allowed_videos = accessible_videos(user)
    for index, constraint in enumerate(plan.vincoli):
        sources = _sources(constraint)
        for source in sources:
            if speech_only and source == "visivo":
                continue
            if source == "catalogo":
                hits = _catalog_hits(constraint.testo, filters=filters, params=params)
                videos = {
                    video.pk: video
                    for video in allowed_videos.filter(pk__in=[pk for pk, _ in hits])
                }
                for pk, score in hits:
                    if pk in videos:
                        matches[pk].append(
                            Evidence(
                                constraint_index=index,
                                source=source,
                                artifact_id=pk,
                                start_ms=None,
                                end_ms=None,
                                text=videos[pk].title,
                                score=score,
                            )
                        )
            else:
                hits = _rank_source(
                    source,
                    constraint.testo,
                    vectors[constraint.testo],
                    filters=filters,
                    params=params,
                )
                queryset = (
                    Scene.objects.all() if source == "visivo" else TranscriptChunk.objects.all()
                )
                documents = {
                    doc.pk: doc
                    for doc in queryset.filter(
                        pk__in=[pk for pk, _ in hits],
                        video__in=allowed_videos,
                        run=run,
                        run__published=True,
                    )
                }
                segments = (
                    _matched_segments(
                        run.pk, run.configuration.digest, list(documents), constraint.testo
                    )
                    if source == "parlato"
                    else {}
                )
                for pk, score in hits:
                    if pk in documents:
                        doc = documents[pk]
                        segment = segments.get(pk)
                        matches[doc.video_id].append(
                            Evidence(
                                constraint_index=index,
                                source=source,
                                artifact_id=pk,
                                segment_id=segment[0] if segment else None,
                                start_ms=segment[1] if segment else doc.start_ms,
                                end_ms=segment[2] if segment else doc.end_ms,
                                text=(
                                    segment[3]
                                    if segment
                                    else doc.description
                                    if source == "visivo"
                                    else doc.text
                                ),
                                score=score,
                            )
                        )
    results = []
    for video in allowed_videos.filter(pk__in=matches).select_related("archive"):
        evidence = sorted(
            matches[video.pk], key=lambda item: (-item.score, item.source, item.artifact_id)
        )
        best: dict[int, Evidence] = {}
        for item in evidence:
            best.setdefault(item.constraint_index, item)
        if plan.combinazione == "tutti_nello_stesso_video" and len(best) != len(plan.vincoli):
            continue
        anchors: list[Evidence | None] = (
            [None]
            if plan.granularita == "video"
            else list({(item.source, item.artifact_id): item for item in evidence}.values())
        )
        for anchor in anchors:
            selected = dict(best)
            if anchor is not None:
                selected[anchor.constraint_index] = anchor
            display_anchor = anchor or max(
                (item for item in selected.values() if item.start_ms is not None),
                key=lambda item: item.score,
                default=None,
            )
            score = sum(item.score for item in selected.values())
            results.append(
                SearchResult(
                    video_id=video.pk,
                    run_id=run.pk,
                    title=video.title,
                    archive=video.archive.name,
                    filename=video.filename,
                    path=video.file_path,
                    start_ms=display_anchor.start_ms if display_anchor is not None else None,
                    end_ms=display_anchor.end_ms if display_anchor is not None else None,
                    score=score,
                    uncertain=any(
                        item.score < config["search_uncertain_score"] for item in selected.values()
                    ),
                    evidence=list(selected.values()),
                )
            )
    return sorted(results, key=lambda item: (-item.score, item.video_id, item.start_ms or 0))[
        : plan.limite
    ]


def _sources(constraint: Constraint) -> list[Literal["visivo", "parlato", "catalogo"]]:
    if constraint.fonte == "parlato_o_catalogo":
        return ["parlato", "catalogo"]
    return [constraint.fonte]
