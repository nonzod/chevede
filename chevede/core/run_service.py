"""Pubblicazione atomica dell'unica esecuzione visibile alla chat."""

from collections.abc import Mapping, Sequence

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import (
    AnalysisRun,
    CoresidentValidation,
    HardwareProfile,
    ModelProfileValidation,
    ModelRecord,
    PipelineStep,
    PromptVersion,
    RunVideo,
    Video,
)


@transaction.atomic
def create_analysis_run(
    name: str,
    profile: HardwareProfile,
    *,
    model_records: Mapping[str, ModelRecord],
    prompt_versions: Mapping[str, PromptVersion],
    video_ids: Sequence[int],
    created_by_id: int | None = None,
) -> AnalysisRun:
    return _create_run(
        name,
        profile,
        model_records=model_records,
        prompt_versions=prompt_versions,
        video_ids=video_ids,
        created_by_id=created_by_id,
        require_enabled=True,
        trial=False,
    )


@transaction.atomic
def create_phased_trial_run(
    name: str,
    profile: HardwareProfile,
    *,
    model_records: Mapping[str, ModelRecord],
    prompt_versions: Mapping[str, PromptVersion],
    video_ids: Sequence[int],
    created_by_id: int | None = None,
) -> AnalysisRun:
    """Prepara una prova isolata senza dichiarare validi i modelli del profilo."""
    if profile.strategy != HardwareProfile.Strategy.PHASED:
        raise ValidationError("La prova richiede un profilo phased")
    return _create_run(
        name,
        profile,
        model_records=model_records,
        prompt_versions=prompt_versions,
        video_ids=video_ids,
        created_by_id=created_by_id,
        require_enabled=False,
        trial=True,
    )


def _create_run(
    name: str,
    profile: HardwareProfile,
    *,
    model_records: Mapping[str, ModelRecord],
    prompt_versions: Mapping[str, PromptVersion],
    video_ids: Sequence[int],
    created_by_id: int | None,
    require_enabled: bool,
    trial: bool,
) -> AnalysisRun:
    if not video_ids or len(video_ids) != len(set(video_ids)):
        raise ValidationError("La run richiede video esistenti e senza duplicati")
    available = set(Video.objects.filter(pk__in=video_ids).values_list("pk", flat=True))
    if available != set(video_ids):
        raise ValidationError("Uno o più video della run non esistono")
    payload = build_configuration_payload(
        profile,
        model_records=model_records,
        prompt_versions=prompt_versions,
        require_enabled=require_enabled,
    )
    snapshot = get_configuration_snapshot(payload)
    run = AnalysisRun.objects.create(
        name=name, configuration=snapshot, created_by_id=created_by_id, trial=trial
    )
    for video_id in video_ids:
        RunVideo.objects.create(run=run, video_id=video_id)
    return run


def publish_analysis_run(run_id: int) -> AnalysisRun:
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ["chevede:publish-run"])
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status != AnalysisRun.Status.COMPLETE:
            raise ValidationError("Solo una run completata può essere pubblicata")
        if not run.run_videos.exists():
            raise ValidationError("La run deve contenere almeno un video")
        selected_video_ids = set(run.run_videos.values_list("video_id", flat=True))
        indexed_video_ids = set(
            PipelineStep.objects.filter(
                run=run,
                video_id__in=selected_video_ids,
                name=PipelineStep.Name.INDEXED,
                unit_key="video",
                status=PipelineStep.Status.COMPLETE,
                config_hash=run.configuration.digest,
            ).values_list("video_id", flat=True)
        )
        if indexed_video_ids != selected_video_ids:
            raise ValidationError("Tutti i video della run devono essere indicizzati")
        if PipelineStep.objects.filter(
            run=run,
            video_id__in=selected_video_ids,
            status=PipelineStep.Status.FAILED,
        ).exists():
            raise ValidationError("La run contiene passi della pipeline in errore")
        if run.configuration.payload["hardware"]["strategy"] == "coresident":
            used_gpus = set(run.batches.values_list("gpu_index", flat=True))
            validated_gpus = set(
                CoresidentValidation.objects.filter(
                    snapshot=run.configuration,
                    gpu_index__in=used_gpus,
                    benchmark_passed=True,
                ).values_list("gpu_index", flat=True)
            )
            if not used_gpus or used_gpus != validated_gpus:
                raise ValidationError(
                    "La prova co-residente richiede benchmark approvati per le GPU usate"
                )
        if run.trial:
            model_ids = set(run.configuration.model_references.values_list("model_id", flat=True))
            profile_id = run.configuration.payload["hardware"]["profile_id"]
            approved_ids = set(
                ModelProfileValidation.objects.filter(
                    model_id__in=model_ids, profile_id=profile_id, enabled=True
                ).values_list("model_id", flat=True)
            )
            if model_ids != approved_ids:
                raise ValidationError(
                    "Tutti i modelli della run devono essere abilitati sul profilo"
                )
        AnalysisRun.objects.filter(published=True).exclude(pk=run.pk).update(
            published=False, published_at=None
        )
        run.published = True
        run.published_at = timezone.now()
        run.save()
        return run
