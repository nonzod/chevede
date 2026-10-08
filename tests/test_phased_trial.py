from io import StringIO
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from test_batch_execution import Runtime, prepared
from test_model_registry import model_record

from chevede.core.management.commands import run_phased_trial
from chevede.core.models import (
    AnalysisRun,
    Archive,
    HardwareProfile,
    ModelProfileValidation,
    PipelineStep,
    Video,
)
from chevede.core.run_service import (
    create_analysis_run,
    create_phased_trial_run,
    publish_analysis_run,
)


@pytest.mark.django_db
def test_trial_run_can_snapshot_measured_but_inactive_model() -> None:
    profile = HardwareProfile.objects.create(name="trial")
    model = model_record()
    model.save()
    ModelProfileValidation.objects.create(model=model, profile=profile, measured_vram_mib=1000)
    archive = Archive.objects.create(name="trial", mount_path="/archives/trial")
    video = Video.objects.create(
        archive=archive, relative_path="sample.mp4", filename="sample.mp4", title="Sample"
    )

    with pytest.raises(ValidationError, match="non è abilitato"):
        create_analysis_run(
            "ordinary",
            profile,
            model_records={"asr": model},
            prompt_versions={},
            video_ids=[video.pk],
        )
    run = create_phased_trial_run(
        "trial",
        profile,
        model_records={"asr": model},
        prompt_versions={},
        video_ids=[video.pk],
    )

    assert not run.published
    assert run.trial
    assert run.configuration.payload["models"]["asr"]["record_id"] == model.pk
    run.status = "complete"
    run.save()
    PipelineStep.objects.create(
        run=run,
        video=video,
        name="indexed",
        unit_key="video",
        status="complete",
        config_hash=run.configuration.digest,
    )
    with pytest.raises(ValidationError, match="devono essere abilitati"):
        publish_analysis_run(run.pk)


@pytest.mark.django_db
def test_phased_trial_executes_without_publishing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path)
    AnalysisRun.objects.filter(pk=batch.run_id).update(trial=True)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    class TrialRuntime(Runtime):
        closed = False

        def close(self) -> None:
            self.closed = True

    runtime = TrialRuntime()
    monkeypatch.setattr(
        run_phased_trial,
        "ManagedBatchRuntime",
        lambda selected, gpu_index, *, require_validation: runtime,
    )
    with override_settings(WORK_DIR=tmp_path):
        call_command("run_phased_trial", batch.pk, gpu_index=3, stdout=StringIO())

    batch.refresh_from_db()
    batch.run.refresh_from_db()
    assert batch.status == "complete"
    assert not batch.run.published
    assert runtime.closed


@pytest.mark.django_db
def test_phased_trial_rejects_other_gpu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    batch, _ = prepared(tmp_path)
    AnalysisRun.objects.filter(pk=batch.run_id).update(trial=True)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")
    with pytest.raises(CommandError, match="GPU fisica richiesta"):
        call_command("run_phased_trial", batch.pk, gpu_index=2, stdout=StringIO())
