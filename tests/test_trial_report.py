import json
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.utils import timezone
from test_batch_execution import Runtime, prepared

from chevede.core.batch_execution import execute_batch
from chevede.core.management.commands import run_coresident_trial
from chevede.core.models import CoresidentValidation, PipelineStep
from chevede.core.run_service import publish_analysis_run


@pytest.mark.django_db
def test_trial_report_exports_snapshot_outputs_and_step_outcomes(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path)
    execute_batch(batch.pk, 3, Runtime(), work_root=tmp_path)
    PipelineStep.objects.create(
        run=batch.run,
        batch=batch,
        video=video,
        name="cleanup",
        unit_key="video",
        status="failed",
        error_code="cleanup_io_error",
        error_message="volume offline",
    )
    output = StringIO()

    call_command("export_trial_report", batch.run_id, stdout=output)

    report = json.loads(output.getvalue())
    assert report["configuration_hash"] == batch.config_hash
    assert report["configuration"]["hardware"]["gpus"] == [{"device_index": 3, "vram_mib": 10000}]
    assert {item["role"] for item in report["models"]} >= {"visual", "asr"}
    assert report["videos"][0]["id"] == video.pk
    assert report["videos"][0]["scenes"] == 2
    assert report["videos"][0]["descriptions"] == 2
    assert report["videos"][0]["segments"] > 0
    assert "evidence" not in report
    assert report["batches"][0]["status"] == "complete"
    assert any(
        step["name"] == "indexed" and step["status"] == "complete" for step in report["steps"]
    )
    assert any(step["error_message"] == "volume offline" for step in report["steps"])

    output = StringIO()
    call_command("export_trial_report", batch.run_id, include_evidence=True, stdout=output)
    evidence = json.loads(output.getvalue())["evidence"]
    assert len(evidence["scenes"]) == report["videos"][0]["scenes"]
    assert len(evidence["transcript_segments"]) == report["videos"][0]["segments"]
    assert all(scene["video_id"] == video.pk for scene in evidence["scenes"])
    assert all(
        scene["description"] and scene["structured_description"] for scene in evidence["scenes"]
    )
    assert all(
        segment["text"] and segment["start_ms"] < segment["end_ms"]
        for segment in evidence["transcript_segments"]
    )


@pytest.mark.django_db
def test_trial_report_rejects_unknown_run() -> None:
    with pytest.raises(CommandError, match="Run non trovata"):
        call_command("export_trial_report", 999999, stdout=StringIO())


@pytest.mark.django_db
def test_coresident_trial_runs_without_publishing_or_benchmark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path, strategy="coresident")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    class TrialRuntime(Runtime):
        closed = False

        def close(self) -> None:
            self.closed = True

    runtime = TrialRuntime()
    monkeypatch.setattr(
        run_coresident_trial,
        "ManagedBatchRuntime",
        lambda selected, gpu_index, *, require_validation: runtime,
    )
    output = StringIO()
    with override_settings(WORK_DIR=tmp_path):
        call_command("run_coresident_trial", batch.pk, gpu_index=3, stdout=output)

    batch.refresh_from_db()
    batch.run.refresh_from_db()
    assert batch.status == "complete"
    assert not batch.run.published
    assert runtime.closed
    assert f"Lotto {batch.pk}: complete" in output.getvalue()
    with pytest.raises(ValidationError, match="benchmark approvati"):
        publish_analysis_run(batch.run_id)
    CoresidentValidation.objects.create(
        snapshot=batch.run.configuration,
        gpu_index=3,
        measured_peak_vram_mib=9000,
        benchmark_passed=True,
        benchmarked_at=timezone.now(),
        verified_by=get_user_model().objects.get(username="reader"),
    )
    assert publish_analysis_run(batch.run_id).published


@pytest.mark.django_db
def test_coresident_trial_rejects_other_gpu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path, strategy="coresident")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")
    with pytest.raises(CommandError, match="GPU fisica richiesta"):
        call_command("run_coresident_trial", batch.pk, gpu_index=2, stdout=StringIO())


@pytest.mark.django_db
def test_coresident_trial_records_controller_crash_and_closes_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, _ = prepared(tmp_path, strategy="coresident")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")

    class TrialRuntime(Runtime):
        closed = False

        def close(self) -> None:
            self.closed = True

    runtime = TrialRuntime()
    monkeypatch.setattr(
        run_coresident_trial,
        "ManagedBatchRuntime",
        lambda selected, gpu_index, *, require_validation: runtime,
    )

    def crash(*args: object, **kwargs: object) -> None:
        raise RuntimeError("controller crash")

    monkeypatch.setattr(run_coresident_trial, "execute_batch", crash)
    with pytest.raises(CommandError, match="controller crash"):
        call_command("run_coresident_trial", batch.pk, gpu_index=3, stdout=StringIO())
    batch.refresh_from_db()
    assert batch.status == "with_errors"
    assert batch.controller_error_code == "coresident_trial_failed"
    assert runtime.closed
