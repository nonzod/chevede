"""Esporta evidenze di una prova senza leggere archivi o avviare modelli."""

from datetime import datetime
from typing import Any

from django.db.models import Count, Q

from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    CoresidentValidation,
    ModelProfileValidation,
    ModelRecord,
    PipelineStep,
    Scene,
    TranscriptSegment,
)


def _timestamp(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _elapsed(start: datetime | None, finish: datetime | None) -> float | None:
    return (finish - start).total_seconds() if start is not None and finish is not None else None


def build_trial_report(run_id: int, *, include_evidence: bool = False) -> dict[str, Any]:
    run = AnalysisRun.objects.select_related("configuration").get(pk=run_id)
    payload = run.configuration.payload
    profile_id = payload["hardware"]["profile_id"]
    model_ids = {item["record_id"] for item in payload["models"].values()}
    records = ModelRecord.objects.in_bulk(model_ids)
    validations = {
        item.model_id: item
        for item in ModelProfileValidation.objects.filter(
            profile_id=profile_id, model_id__in=model_ids
        )
    }
    models = []
    for role, selected in sorted(payload["models"].items()):
        record = records[selected["record_id"]]
        validation = validations.get(record.pk)
        models.append(
            {
                "role": role,
                "record_id": record.pk,
                "local_path": record.local_path,
                "revision": selected["revision"],
                "checksum": selected["checksum"],
                "runtime": selected["runtime"],
                "validation": None
                if validation is None
                else {
                    "enabled": validation.enabled,
                    "benchmark_passed": validation.benchmark_passed,
                    "measured_vram_mib": validation.measured_vram_mib,
                    "benchmarked_at": _timestamp(validation.benchmarked_at),
                },
            }
        )
    combined = {
        item.gpu_index: {
            "benchmark_passed": item.benchmark_passed,
            "measured_peak_vram_mib": item.measured_peak_vram_mib,
            "benchmarked_at": _timestamp(item.benchmarked_at),
        }
        for item in CoresidentValidation.objects.filter(snapshot=run.configuration)
    }
    scene_counts = {
        item["video_id"]: {
            "scenes": item["scenes"],
            "descriptions": item["descriptions"],
        }
        for item in Scene.objects.filter(run=run)
        .values("video_id")
        .annotate(
            scenes=Count("id"),
            descriptions=Count("id", filter=~Q(description="")),
        )
    }
    segment_counts = {
        item["video_id"]: item["segments"]
        for item in TranscriptSegment.objects.filter(run=run)
        .values("video_id")
        .annotate(segments=Count("id"))
    }
    videos = []
    for selected in run.run_videos.select_related("video__archive").order_by("video_id"):
        video = selected.video
        videos.append(
            {
                "id": video.pk,
                "title": video.title,
                "filename": video.filename,
                "path": video.file_path,
                "duration_ms": video.technical_metadata.get("duration_ms"),
                "segments": segment_counts.get(video.pk, 0),
                **scene_counts.get(video.pk, {"scenes": 0, "descriptions": 0}),
            }
        )
    batches = [
        {
            "id": batch.pk,
            "status": batch.status,
            "gpu_index": batch.gpu_index,
            "started_at": _timestamp(batch.started_at),
            "finished_at": _timestamp(batch.finished_at),
            "elapsed_seconds": _elapsed(batch.started_at, batch.finished_at),
            "controller_error_code": batch.controller_error_code,
            "controller_error_message": batch.controller_error_message,
            "controller_failures": batch.controller_failures,
        }
        for batch in AnalysisBatch.objects.filter(run=run).order_by("pk")
    ]
    steps = [
        {
            "video_id": step.video_id,
            "batch_id": step.batch_id,
            "name": step.name,
            "unit_key": step.unit_key,
            "status": step.status,
            "attempts": step.attempts,
            "error_code": step.error_code,
            "error_message": step.error_message,
            "retryable": step.retryable,
            "started_at": _timestamp(step.started_at),
            "finished_at": _timestamp(step.finished_at),
            "elapsed_seconds": _elapsed(step.started_at, step.finished_at),
            "config_hash": step.config_hash,
        }
        for step in PipelineStep.objects.filter(run=run).order_by("video_id", "name", "unit_key")
    ]
    report = {
        "run_id": run.pk,
        "run_status": run.status,
        "published": run.published,
        "configuration_hash": run.configuration.digest,
        "configuration": payload,
        "models": models,
        "coresident_validations": combined,
        "videos": videos,
        "batches": batches,
        "steps": steps,
    }
    if include_evidence:
        report["evidence"] = {
            "transcript_segments": list(
                TranscriptSegment.objects.filter(run=run)
                .order_by("video_id", "start_ms", "pk")
                .values("id", "video_id", "start_ms", "end_ms", "text", "speaker", "confidence")
            ),
            "scenes": list(
                Scene.objects.filter(run=run)
                .order_by("video_id", "position", "pk")
                .values(
                    "id",
                    "video_id",
                    "position",
                    "start_ms",
                    "end_ms",
                    "representative_frame",
                    "description",
                    "structured_description",
                )
            ),
        }
    return report
