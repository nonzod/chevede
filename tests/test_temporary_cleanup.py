from datetime import timedelta
from pathlib import Path

import pytest
from django.test import override_settings
from django.utils import timezone
from test_batch_execution import Runtime, prepared

from chevede.core import temporary_cleanup
from chevede.core.batch_execution import execute_batch
from chevede.core.models import AnalysisBatch, PipelineStep, Scene, SystemSetting
from chevede.core.preprocessing import audio_path
from chevede.core.temporary_cleanup import cleanup_batch, cleanup_ready_batches


@pytest.mark.django_db
def test_cleanup_uses_batch_policy_and_keeps_scene_frames(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path)
    SystemSetting.objects.filter(key="cleanup_temporary_files").update(value=True)
    audio = audio_path(tmp_path, batch.run_id, video.pk)
    provisional = audio.parent / f"audio-{'a' * 32}.wav"
    provisional.write_bytes(b"temporary")
    frames = [
        tmp_path / path
        for path in Scene.objects.filter(run=batch.run, video=video).values_list(
            "representative_frame", flat=True
        )
    ]

    execute_batch(batch.pk, 3, Runtime(), work_root=tmp_path)

    batch.refresh_from_db()
    assert batch.status == AnalysisBatch.Status.COMPLETE
    assert batch.cleanup_enabled is True
    assert not audio.exists()
    assert not provisional.exists()
    assert all(frame.exists() for frame in frames)
    assert PipelineStep.objects.get(run=batch.run, video=video, name="cleanup").status == "complete"
    assert cleanup_batch(batch.pk, work_root=tmp_path) == 0


@pytest.mark.django_db
def test_cleanup_rejects_symlink_without_following_it(tmp_path: Path) -> None:
    batch, video = prepared(tmp_path)
    batch.status = AnalysisBatch.Status.COMPLETE
    batch.cleanup_enabled = True
    batch.save(update_fields=["status", "cleanup_enabled"])
    PipelineStep.objects.create(
        run=batch.run,
        batch=batch,
        video=video,
        name="indexed",
        unit_key="video",
        status="complete",
        config_hash=batch.config_hash,
    )
    audio = audio_path(tmp_path, batch.run_id, video.pk)
    audio.unlink()
    audio.symlink_to(tmp_path / "outside.wav")
    instant = timezone.now()

    assert cleanup_batch(batch.pk, work_root=tmp_path, now=instant) == 0
    step = PipelineStep.objects.get(run=batch.run, video=video, name="cleanup")
    assert step.status == "failed"
    assert step.retryable is False
    assert step.error_code == "unsafe_cleanup_path"
    assert audio.is_symlink()
    assert cleanup_ready_batches(now=instant + timedelta(days=1)) == 0


@pytest.mark.django_db
def test_transient_cleanup_failure_retries_after_backoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    batch, video = prepared(tmp_path)
    batch.status = AnalysisBatch.Status.COMPLETE
    batch.cleanup_enabled = True
    batch.save(update_fields=["status", "cleanup_enabled"])
    PipelineStep.objects.create(
        run=batch.run,
        batch=batch,
        video=video,
        name="indexed",
        unit_key="video",
        status="complete",
        config_hash=batch.config_hash,
    )
    original = temporary_cleanup._remove_artifacts
    calls = 0

    def flaky(root: Path, run_id: int, video_id: int) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("volume non disponibile")
        original(root, run_id, video_id)

    monkeypatch.setattr(temporary_cleanup, "_remove_artifacts", flaky)
    instant = timezone.now()
    assert cleanup_batch(batch.pk, work_root=tmp_path, now=instant) == 0
    step = PipelineStep.objects.get(run=batch.run, video=video, name="cleanup")
    assert step.status == "failed" and step.retryable
    assert step.next_retry_at is not None
    assert cleanup_batch(batch.pk, work_root=tmp_path, now=instant) == 0
    assert calls == 1
    with override_settings(WORK_DIR=tmp_path):
        assert cleanup_ready_batches(now=step.next_retry_at) == 1
        assert cleanup_ready_batches(now=step.next_retry_at + timedelta(days=1)) == 0
    assert not audio_path(tmp_path, batch.run_id, video.pk).exists()
