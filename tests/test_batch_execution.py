from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone
from test_analysis_storage import description, fixture, vector

from chevede.adapters.contracts import Segment, Turn
from chevede.adapters.fakes import FakeDiarizer, FakeTranscriber
from chevede.adapters.runtime import AnalysisFailure
from chevede.core.analysis_storage import mark_video_indexed
from chevede.core.batch_execution import execute_batch
from chevede.core.configuration import GpuSnapshot
from chevede.core.configuration_service import get_configuration_snapshot
from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    BatchVideo,
    PipelineStep,
    RunVideo,
    Scene,
    TranscriptChunk,
    Video,
)
from chevede.core.preprocessing import audio_path


class Runtime:
    device = "cuda:0"

    def __init__(self) -> None:
        self.events: list[str] = []
        self.failures: dict[str, Exception] = {}
        self.calls: list[str] = []
        self.after_call: Any = None

    @contextmanager
    def phase(self, role: str) -> Iterator[Any]:
        self.events.append(f"load:{role}")
        try:
            yield self
        finally:
            self.events.append(f"unload:{role}")

    def _call(self, name: str) -> None:
        self.calls.append(name)
        if self.after_call is not None:
            self.after_call(name)
        error = self.failures.pop(name, None)
        if error is not None:
            raise error

    def transcribe(self, audio: Path, language: str, params: dict[str, object]) -> list[Segment]:
        self._call("asr")
        return FakeTranscriber(
            [Segment(start_ms=0, end_ms=1000, text="mare", confidence=0.9)]
        ).transcribe(audio, language, params)

    def diarize(self, audio: Path, params: dict[str, object]) -> list[Turn]:
        self._call("diarization")
        return FakeDiarizer([Turn(start_ms=0, end_ms=1000, speaker="Voce 1")]).diarize(
            audio, params
        )

    def embed(self, texts: list[str], device: str) -> list[list[float]]:
        self._call("embedding")
        return [vector() for _ in texts]

    def describe(self, prompt: str, schema: Any, frames: list[Path]) -> Any:
        self._call("visual")
        return description()


def prepared(
    tmp_path: Path,
    *,
    strategy: Literal["phased", "coresident"] = "phased",
    sources: Literal["full", "speech"] = "full",
) -> tuple[AnalysisBatch, Video]:
    from chevede.core.configuration import ConfigurationPayload

    _, original, video, _, scenes = fixture()
    payload = ConfigurationPayload.model_validate(original.run.configuration.payload)
    payload.hardware.gpus = [GpuSnapshot(device_index=3, vram_mib=10000)]
    payload.hardware.strategy = strategy
    if sources == "speech":
        from chevede.core.configuration import SettingSnapshot

        payload.settings["analysis_sources"] = SettingSnapshot(version=1, value="speech")
    run = AnalysisRun.objects.create(
        name="gpu-run", configuration=get_configuration_snapshot(payload)
    )
    RunVideo.objects.create(run=run, video=video)
    run.status = "running"
    run.save()
    batch = AnalysisBatch.objects.create(run=run)
    BatchVideo.objects.create(batch=batch, video=video, position=0)
    for unit in ["audio", "scenes"]:
        PipelineStep.objects.create(
            run=run, video=video, name="preprocessing", unit_key=unit, status="complete"
        )
    for scene in scenes:
        Scene.objects.create(
            run=run,
            video=video,
            position=scene.position,
            start_ms=scene.start_ms,
            end_ms=scene.end_ms,
            representative_frame=scene.representative_frame,
        )
        (tmp_path / scene.representative_frame).write_bytes(b"fake jpeg")
    audio = audio_path(tmp_path, run.pk, video.pk)
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"fake audio")
    return batch, video


@pytest.mark.django_db
def test_batch_runs_phases_and_repeated_execution_performs_no_inference(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path)
    runtime = Runtime()
    result = execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert result.status == "complete"
    assert result.gpu_index == 3
    assert runtime.events == [
        f"{action}:{role}"
        for role in ["asr", "diarization", "embedding", "visual", "embedding"]
        for action in ["load", "unload"]
    ]
    assert TranscriptChunk.objects.filter(run=batch.run).count() == 1
    assert PipelineStep.objects.get(run=batch.run, video=video, name="indexed").status == "complete"
    previous = list(runtime.calls)
    execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert runtime.calls == previous


@pytest.mark.django_db
def test_speech_run_indexes_transcript_without_visual_inference(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path, sources="speech")
    runtime = Runtime()

    result = execute_batch(batch.pk, 3, runtime, work_root=tmp_path)

    assert result.status == "complete"
    assert batch.run.scenes.filter(embedding__isnull=False).count() == 0
    assert TranscriptChunk.objects.filter(run=batch.run, embedding__isnull=False).exists()
    assert "visual" not in runtime.calls
    assert not PipelineStep.objects.filter(run=batch.run, name="visual_embedding").exists()
    assert PipelineStep.objects.get(run=batch.run, video=video, name="indexed").status == "complete"


@pytest.mark.django_db
def test_speech_run_cannot_index_video_without_transcript_chunks(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path, sources="speech")
    batch.status = AnalysisBatch.Status.RUNNING
    batch.save(update_fields=["status"])
    PipelineStep.objects.create(
        run=batch.run, video=video, name="transcript_embedding", status="complete"
    )

    with pytest.raises(ValidationError, match="blocchi di parlato"):
        mark_video_indexed(batch.pk, video.pk)


@pytest.mark.django_db
def test_transient_failure_waits_then_resumes_without_repeating_completed_phase(
    tmp_path: Path,
) -> None:
    batch, video = prepared(tmp_path)
    runtime = Runtime()
    runtime.failures["diarization"] = AnalysisFailure("runtime_unavailable", retryable=True)
    now = timezone.now()
    first = execute_batch(batch.pk, 3, runtime, work_root=tmp_path, clock=lambda: now)
    assert first.status == "pending" and first.next_retry_at > now
    previous = list(runtime.calls)
    execute_batch(batch.pk, 3, runtime, work_root=tmp_path, clock=lambda: now)
    assert runtime.calls == previous
    later = first.next_retry_at + timedelta(seconds=1)
    result = execute_batch(batch.pk, 3, runtime, work_root=tmp_path, clock=lambda: later)
    assert result.status == "complete"
    assert runtime.calls.count("asr") == 1
    step = PipelineStep.objects.get(run=batch.run, video=video, name="audio", unit_key="video")
    assert step.attempts == 2 and not step.retryable and step.next_retry_at is None


@pytest.mark.django_db
def test_unexpected_crash_leaves_resumable_state_and_unloads_phase(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    runtime = Runtime()
    runtime.failures["visual"] = RuntimeError("process interruption")
    with pytest.raises(RuntimeError):
        execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert runtime.events[-1] == "unload:visual"
    batch.refresh_from_db()
    assert batch.status == "running"
    assert execute_batch(batch.pk, 3, runtime, work_root=tmp_path).status == "complete"
    assert runtime.calls.count("asr") == 1


@pytest.mark.django_db
def test_pause_is_observed_after_unit_commits_and_resume_skips_it(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path)
    runtime = Runtime()
    runtime.after_call = lambda name: AnalysisBatch.objects.filter(pk=batch.pk).update(
        pause_requested=True
    )
    result = execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert result.status == "paused"
    assert (
        PipelineStep.objects.get(run=batch.run, video=video, name="audio", unit_key="asr").status
        == "complete"
    )
    assert runtime.events[-1] == "unload:asr"
    AnalysisBatch.objects.filter(pk=batch.pk).update(pause_requested=False)
    runtime.after_call = None
    assert execute_batch(batch.pk, 3, runtime, work_root=tmp_path).status == "complete"
    assert runtime.calls.count("asr") == 1


@pytest.mark.django_db
def test_permanent_format_error_finishes_with_errors_and_never_retries(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    runtime = Runtime()
    runtime.failures["asr"] = ValueError("invalid output")
    assert execute_batch(batch.pk, 3, runtime, work_root=tmp_path).status == "with_errors"
    execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert runtime.calls == ["asr"]


@pytest.mark.django_db
def test_one_bad_video_does_not_prevent_other_video_from_being_indexed(tmp_path: Path) -> None:
    batch, first = prepared(tmp_path)
    run = batch.run
    run.status = "draft"
    run.save()
    second = Video.objects.create(
        archive=first.archive, filename="second.mp4", relative_path="second.mp4", title="Secondo"
    )
    RunVideo.objects.create(run=run, video=second)
    run.status = "running"
    run.save()
    BatchVideo.objects.create(batch=batch, video=second, position=1)
    for unit in ["audio", "scenes"]:
        PipelineStep.objects.create(
            run=run, video=second, name="preprocessing", unit_key=unit, status="complete"
        )
    Scene.objects.create(
        run=run, video=second, position=0, start_ms=0, end_ms=1000, representative_frame="0.jpg"
    )
    path = audio_path(tmp_path, run.pk, second.pk)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"fake audio")
    runtime = Runtime()
    runtime.failures["asr"] = ValueError("bad first video")
    result = execute_batch(batch.pk, 3, runtime, work_root=tmp_path)
    assert result.status == "with_errors"
    assert not PipelineStep.objects.filter(run=run, video=first, name="indexed").exists()
    assert PipelineStep.objects.get(run=run, video=second, name="indexed").status == "complete"


@pytest.mark.django_db
def test_stop_before_work_can_be_resumed_explicitly(tmp_path: Path) -> None:
    batch, _ = prepared(tmp_path)
    AnalysisBatch.objects.filter(pk=batch.pk).update(stop_requested=True)
    runtime = Runtime()
    assert execute_batch(batch.pk, 3, runtime, work_root=tmp_path).status == "stopped"
    assert runtime.calls == []
    AnalysisBatch.objects.filter(pk=batch.pk).update(stop_requested=False)
    assert execute_batch(batch.pk, 3, runtime, work_root=tmp_path).status == "complete"


@pytest.mark.django_db
def test_run_batch_job_connects_queue_to_execution_and_finishes_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from django.conf import settings
    from django.db import connection

    from chevede.core import batch_runtime
    from chevede.jobs.tasks import enqueue_run_batch, run_batch

    batch, _ = prepared(tmp_path)
    runtime = Runtime()
    monkeypatch.setattr(batch_runtime, "ManagedBatchRuntime", lambda batch, gpu_index: runtime)
    monkeypatch.setattr(settings, "WORK_DIR", tmp_path)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "3")
    job_id = enqueue_run_batch(batch.pk, 3)
    with connection.cursor() as cursor:
        cursor.execute("SELECT queue_name, lock FROM procrastinate_jobs WHERE id = %s", [job_id])
        assert cursor.fetchone() == ("gpu:3", "gpu:3")
    result = run_batch(batch.pk, 3)
    assert result["status"] == "complete"
    batch.run.refresh_from_db()
    assert batch.run.status == "complete" and not batch.run.published
