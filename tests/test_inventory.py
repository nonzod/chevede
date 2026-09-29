import shutil
from pathlib import Path
from typing import Any

import pytest

from chevede.core import inventory
from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.inventory import ArchiveUnavailable, ProbeFailure, scan_archive
from chevede.core.models import (
    AnalysisRun,
    Archive,
    ArchiveScan,
    HardwareProfile,
    RunVideo,
    SystemSetting,
    Video,
)
from chevede.core.setting_catalog import seed_system_settings


def prepare_archive() -> Archive:
    seed_system_settings()
    extensions = SystemSetting.objects.get(key="inventory_extensions")
    extensions.value = [*extensions.value, "webm"]
    extensions.save()
    return Archive.objects.create(name="prova", mount_path="/archives/test")


@pytest.mark.django_db
def test_inventory_rescans_moves_and_recognizes_duplicates(tmp_path: Path) -> None:
    archive = prepare_archive()
    first_path = tmp_path / "first.webm"
    first_path.write_bytes(b"first video content")
    probes: list[Path] = []

    def fake_probe(path: Path, timeout: int) -> dict[str, Any]:
        probes.append(path)
        return {"duration_ms": 1000, "streams": [{"codec_type": "video"}]}

    first_scan = scan_archive(archive.pk, root_override=tmp_path, probe=fake_probe)
    assert first_scan.status == ArchiveScan.Status.COMPLETE
    original = Video.objects.get(archive=archive)
    assert original.relative_path == "first.webm"
    assert original.last_seen_scan_id == first_scan.pk
    assert original.size_bytes == len(b"first video content")

    scan_archive(archive.pk, root_override=tmp_path, probe=fake_probe)
    assert len(probes) == 1
    assert Video.objects.count() == 1

    moved_path = tmp_path / "moved.webm"
    first_path.rename(moved_path)
    scan_archive(archive.pk, root_override=tmp_path, probe=fake_probe)
    original.refresh_from_db()
    assert original.relative_path == "moved.webm"
    assert Video.objects.count() == 1

    copied_path = tmp_path / "copy.webm"
    shutil.copy2(moved_path, copied_path)
    scan_archive(archive.pk, root_override=tmp_path, probe=fake_probe)
    duplicate = Video.objects.get(relative_path="copy.webm")
    assert duplicate.duplicate_of_id == original.pk
    assert duplicate.present


@pytest.mark.django_db
def test_mount_failure_never_marks_existing_video_missing(tmp_path: Path) -> None:
    archive = prepare_archive()
    (tmp_path / "video.webm").write_bytes(b"sample")
    scan_archive(archive.pk, root_override=tmp_path, probe=lambda path, timeout: {})
    missing_mount = tmp_path / "unavailable"
    with pytest.raises(ArchiveUnavailable):
        scan_archive(archive.pk, root_override=missing_mount)
    video = Video.objects.get(archive=archive)
    assert video.present
    assert archive.scans.order_by("-pk").first().status == ArchiveScan.Status.FAILED


@pytest.mark.django_db
def test_bad_media_does_not_stop_other_files(tmp_path: Path) -> None:
    archive = prepare_archive()
    (tmp_path / "good.webm").write_bytes(b"good")
    (tmp_path / "bad.webm").write_bytes(b"bad")

    def fake_probe(path: Path, timeout: int) -> dict[str, Any]:
        if path.name == "bad.webm":
            raise ProbeFailure("invalid_media")
        return {"duration_ms": 1000, "streams": [{"codec_type": "video"}]}

    scan = scan_archive(archive.pk, root_override=tmp_path, probe=fake_probe)
    assert scan.status == ArchiveScan.Status.COMPLETE
    assert scan.probe_errors == 1
    assert Video.objects.get(relative_path="bad.webm").probe_error == "invalid_media"
    assert Video.objects.get(relative_path="good.webm").technical_metadata["duration_ms"] == 1000


@pytest.mark.django_db
def test_interrupted_walk_preserves_presence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = prepare_archive()
    (tmp_path / "first.webm").write_bytes(b"first")
    (tmp_path / "second.webm").write_bytes(b"second")
    scan_archive(archive.pk, root_override=tmp_path, probe=lambda path, timeout: {})

    def interrupted(root: Path) -> Any:
        yield root / "first.webm"
        raise OSError("mount disconnected")

    monkeypatch.setattr(inventory, "iter_archive_files", interrupted)
    with pytest.raises(ArchiveUnavailable):
        scan_archive(archive.pk, root_override=tmp_path, probe=lambda path, timeout: {})
    assert Video.objects.filter(present=True).count() == 2
    assert archive.scans.order_by("-pk").first().status == ArchiveScan.Status.FAILED


@pytest.mark.django_db
def test_transient_probe_error_retries_on_next_scan(tmp_path: Path) -> None:
    archive = prepare_archive()
    (tmp_path / "video.webm").write_bytes(b"content")
    attempts = 0

    def flaky_probe(path: Path, timeout: int) -> dict[str, Any]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ProbeFailure("timeout")
        return {"duration_ms": 500, "streams": [{"codec_type": "video"}]}

    first = scan_archive(archive.pk, root_override=tmp_path, probe=flaky_probe)
    assert first.probe_errors == 1
    second = scan_archive(archive.pk, root_override=tmp_path, probe=flaky_probe)
    assert second.probe_errors == 0
    assert attempts == 2
    assert Video.objects.get(archive=archive).probe_error == ""


@pytest.mark.django_db
def test_replaced_file_keeps_old_run_linked_to_old_video(tmp_path: Path) -> None:
    archive = prepare_archive()
    path = tmp_path / "video.webm"
    path.write_bytes(b"first revision")
    scan_archive(archive.pk, root_override=tmp_path, probe=lambda path, timeout: {})
    original = Video.objects.get(archive=archive)
    profile = HardwareProfile.objects.create(name="test")
    snapshot = get_configuration_snapshot(
        build_configuration_payload(profile, model_records={}, prompt_versions={})
    )
    run = AnalysisRun.objects.create(name="test", configuration=snapshot)
    RunVideo.objects.create(run=run, video=original)

    path.write_bytes(b"different replacement content")
    scan_archive(archive.pk, root_override=tmp_path, probe=lambda path, timeout: {})
    original.refresh_from_db()
    replacement = Video.objects.get(archive=archive, relative_path="video.webm")
    assert replacement.pk != original.pk
    assert not original.present
    assert original.relative_path.startswith(".chevede-replaced/")
    assert RunVideo.objects.get(run=run).video_id == original.pk
