"""Rilegge le evidenze dal DB e riapplica i permessi anche alla cronologia."""

from typing import Any

from pydantic import ValidationError

from chevede.core.models import AnalysisRun, Scene, TranscriptChunk, TranscriptSegment
from chevede.core.permissions import accessible_videos
from chevede.core.search import SearchResult


def visible_results(
    user: Any, run_id: int | None, stored: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    run = (
        AnalysisRun.objects.filter(pk=run_id, published=True, status=AnalysisRun.Status.COMPLETE)
        .select_related("configuration")
        .first()
    )
    if run is None:
        return []
    visible = []
    for raw in stored:
        try:
            result = SearchResult.model_validate(raw)
        except ValidationError:
            continue
        if result.run_id != run.pk:
            continue
        video = accessible_videos(user).filter(pk=result.video_id).select_related("archive").first()
        if video is None:
            continue
        anchor = next(
            (
                index
                for index, item in enumerate(result.evidence)
                if item.start_ms == result.start_ms and item.end_ms == result.end_ms
            ),
            None,
        )
        if result.start_ms is not None and anchor is None:
            continue
        complete = True
        for item in result.evidence:
            if item.source != "parlato" and item.segment_id is not None:
                complete = False
                break
            if item.source == "catalogo":
                if item.artifact_id != video.pk:
                    complete = False
                    break
                item.text = video.title
                item.start_ms = item.end_ms = None
            else:
                model = Scene if item.source == "visivo" else TranscriptChunk
                artifact = model.objects.filter(
                    pk=item.artifact_id,
                    video=video,
                    run=run,
                    config_hash=run.configuration.digest,
                ).first()
                if artifact is None:
                    complete = False
                    break
                if isinstance(artifact, TranscriptChunk) and item.segment_id is not None:
                    segment = TranscriptSegment.objects.filter(
                        pk=item.segment_id,
                        chunk=artifact,
                        video=video,
                        run=run,
                        config_hash=run.configuration.digest,
                    ).first()
                    if segment is None:
                        complete = False
                        break
                    item.text = segment.text
                    item.start_ms, item.end_ms = segment.start_ms, segment.end_ms
                else:
                    item.text = (
                        artifact.description if isinstance(artifact, Scene) else artifact.text
                    )
                    item.start_ms, item.end_ms = artifact.start_ms, artifact.end_ms
        if not complete or not result.evidence:
            continue
        if result.start_ms is not None and anchor is not None:
            result.start_ms = result.evidence[anchor].start_ms
            result.end_ms = result.evidence[anchor].end_ms
        result.title, result.filename = video.title, video.filename
        result.path, result.archive = video.file_path, video.archive.name
        refreshed = result.model_dump(mode="json")
        rationale = raw.get("rationale")
        if isinstance(rationale, dict):
            index, quote = rationale.get("evidenza"), rationale.get("citazione")
            if (
                type(index) is int
                and 0 <= index < len(result.evidence)
                and isinstance(quote, str)
                and quote.strip()
                and quote in result.evidence[index].text
            ):
                refreshed["rationale"] = rationale
        visible.append(refreshed)
    return visible
