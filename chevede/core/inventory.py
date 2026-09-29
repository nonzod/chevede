"""Inventario incrementale di archivi montati in sola lettura."""

import hashlib
import json
import os
import subprocess
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from pydantic import BaseModel, Field, field_validator

from chevede.core.models import Archive, ArchiveScan, SystemSetting, Video


class ArchiveUnavailable(OSError):
    """Il mount non è consultabile: nessun video va marcato come mancante."""


class FileChangedDuringScan(OSError):
    """Un file è cambiato mentre veniva letta la sua impronta."""


class ProbeFailure(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class InventorySettings(BaseModel):
    fingerprint_bytes: int = Field(gt=0)
    ffprobe_timeout_seconds: int = Field(gt=0)
    extensions: list[str] = Field(min_length=1)

    @field_validator("extensions")
    @classmethod
    def valid_extensions(cls, values: list[str]) -> list[str]:
        if any(not value or value != value.lower().lstrip(".") for value in values):
            raise ValueError("Le estensioni devono essere in minuscolo senza punto")
        return values


@dataclass(frozen=True)
class FileFingerprint:
    size_bytes: int
    modified_ns: int
    edge_checksum: str


def load_inventory_settings() -> tuple[InventorySettings, dict[str, Any]]:
    keys = {
        "inventory_fingerprint_bytes": "fingerprint_bytes",
        "inventory_ffprobe_timeout_seconds": "ffprobe_timeout_seconds",
        "inventory_extensions": "extensions",
    }
    saved = {setting.key: setting for setting in SystemSetting.objects.filter(key__in=keys)}
    missing = keys.keys() - saved.keys()
    if missing:
        raise ValidationError(f"Impostazioni inventario mancanti: {', '.join(sorted(missing))}")
    values = {alias: saved[key].value for key, alias in keys.items()}
    snapshot = {key: {"version": saved[key].version, "value": saved[key].value} for key in keys}
    return InventorySettings.model_validate(values), snapshot


def fingerprint_file(path: Path, sample_bytes: int) -> FileFingerprint:
    before = path.stat()
    digest = hashlib.sha256()
    digest.update(before.st_size.to_bytes(8, "big"))
    with path.open("rb") as source:
        digest.update(source.read(sample_bytes))
        source.seek(max(0, before.st_size - sample_bytes))
        digest.update(source.read(sample_bytes))
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise FileChangedDuringScan(path)
    return FileFingerprint(before.st_size, before.st_mtime_ns, digest.hexdigest())


def probe_video(path: Path, timeout_seconds: int) -> dict[str, Any]:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as error:
        raise ProbeFailure("timeout") from error
    except OSError as error:
        raise ProbeFailure("ffprobe_unavailable") from error
    if result.returncode != 0:
        raise ProbeFailure("invalid_media")
    try:
        raw = json.loads(result.stdout)
        streams = raw["streams"]
        duration_ms = round(float(raw["format"]["duration"]) * 1000)
        if not any(stream.get("codec_type") == "video" for stream in streams):
            raise ProbeFailure("no_video_stream")
        return {
            "duration_ms": duration_ms,
            "streams": [
                {
                    "codec_type": stream.get("codec_type"),
                    "codec_name": stream.get("codec_name"),
                    "width": stream.get("width"),
                    "height": stream.get("height"),
                    "r_frame_rate": stream.get("r_frame_rate"),
                    "avg_frame_rate": stream.get("avg_frame_rate"),
                    "language": stream.get("tags", {}).get("language"),
                }
                for stream in streams
            ],
        }
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ProbeFailure("invalid_probe_output") from error


def iter_archive_files(root: Path) -> Iterator[Path]:
    with os.scandir(root) as entries:
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir(follow_symlinks=False):
                yield from iter_archive_files(Path(entry.path))
            elif entry.is_file(follow_symlinks=False):
                yield Path(entry.path)


@transaction.atomic
def _save_video(
    archive: Archive,
    scan: ArchiveScan,
    root: Path,
    path: Path,
    fingerprint: FileFingerprint,
    probe: Callable[[Path, int], dict[str, Any]],
    timeout_seconds: int,
) -> bool:
    relative_path = path.relative_to(root).as_posix()
    video = Video.objects.filter(archive=archive, relative_path=relative_path).first()
    unchanged = (
        video is not None
        and video.size_bytes == fingerprint.size_bytes
        and video.modified_ns == fingerprint.modified_ns
        and video.edge_checksum == fingerprint.edge_checksum
    )
    if (
        unchanged
        and video is not None
        and video.probe_error
        not in {
            "timeout",
            "ffprobe_unavailable",
        }
    ):
        video.present = True
        video.last_seen_scan = scan
        video.save()
        return bool(video.probe_error)

    if video is not None and video.edge_checksum and video.run_videos.exists():
        video.relative_path = f".chevede-replaced/{video.pk}-{uuid.uuid4().hex}/{video.filename}"
        video.present = False
        video.save()
        video = None

    if video is None:
        for candidate in Video.objects.filter(
            archive=archive,
            size_bytes=fingerprint.size_bytes,
            edge_checksum=fingerprint.edge_checksum,
            present=True,
        ).exclude(last_seen_scan=scan):
            previous = root / candidate.relative_path
            try:
                previous.stat()
            except FileNotFoundError:
                video = candidate
                break
            except OSError as error:
                raise ArchiveUnavailable(previous) from error

    duplicate = (
        Video.objects.filter(
            size_bytes=fingerprint.size_bytes,
            edge_checksum=fingerprint.edge_checksum,
            present=True,
        )
        .exclude(pk=video.pk if video is not None else None)
        .order_by("pk")
        .first()
    )
    if video is None:
        video = Video(
            archive=archive,
            relative_path=relative_path,
            filename=path.name,
            title=path.stem,
        )
    else:
        video.relative_path = relative_path
        video.filename = path.name

    changed = (
        video.size_bytes != fingerprint.size_bytes
        or video.modified_ns != fingerprint.modified_ns
        or video.edge_checksum != fingerprint.edge_checksum
    )
    if changed or not video.technical_metadata:
        try:
            video.technical_metadata = probe(path, timeout_seconds)
            video.probe_error = ""
        except ProbeFailure as error:
            video.technical_metadata = {}
            video.probe_error = error.code
    video.size_bytes = fingerprint.size_bytes
    video.modified_ns = fingerprint.modified_ns
    video.edge_checksum = fingerprint.edge_checksum
    video.present = True
    video.duplicate_of = duplicate.duplicate_of or duplicate if duplicate is not None else None
    video.last_seen_scan = scan
    video.save()
    return bool(video.probe_error)


def scan_archive(
    archive_id: int,
    *,
    root_override: Path | None = None,
    probe: Callable[[Path, int], dict[str, Any]] = probe_video,
) -> ArchiveScan:
    archive = Archive.objects.get(pk=archive_id)
    if not archive.enabled:
        raise ValidationError("L'archivio non è abilitato")
    settings, snapshot = load_inventory_settings()
    config_hash = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    scan = ArchiveScan.objects.create(
        archive=archive, settings_snapshot=snapshot, config_hash=config_hash
    )
    root = root_override or Path(archive.mount_path)
    if not root.is_dir():
        scan.status = ArchiveScan.Status.FAILED
        scan.error_code = "mount_unavailable"
        scan.finished_at = timezone.now()
        scan.save()
        raise ArchiveUnavailable(root)

    incomplete = False
    try:
        for path in iter_archive_files(root):
            if path.suffix.lower().lstrip(".") not in settings.extensions:
                continue
            try:
                fingerprint = fingerprint_file(path, settings.fingerprint_bytes)
            except OSError:
                incomplete = True
                continue
            if _save_video(
                archive, scan, root, path, fingerprint, probe, settings.ffprobe_timeout_seconds
            ):
                scan.probe_errors += 1
            scan.files_seen += 1
    except OSError as error:
        scan.status = ArchiveScan.Status.FAILED
        scan.error_code = "archive_io_error"
        scan.finished_at = timezone.now()
        scan.save()
        raise ArchiveUnavailable(root) from error

    scan.finished_at = timezone.now()
    if incomplete:
        scan.status = ArchiveScan.Status.FAILED
        scan.error_code = "files_changed_or_unreadable"
    else:
        scan.status = ArchiveScan.Status.COMPLETE
        included = Q()
        for extension in settings.extensions:
            included |= Q(filename__iendswith=f".{extension}")
        Video.objects.filter(archive=archive, present=True).exclude(last_seen_scan=scan).filter(
            included
        ).update(present=False)
    scan.save()
    return scan
