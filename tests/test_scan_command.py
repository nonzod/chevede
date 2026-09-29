import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from chevede.core.management.commands import scan_archives
from chevede.core.models import Archive


@pytest.mark.django_db
def test_scan_command_queues_only_enabled_archives(monkeypatch: pytest.MonkeyPatch) -> None:
    enabled = Archive.objects.create(name="enabled", mount_path="/archives/enabled")
    disabled = Archive.objects.create(
        name="disabled", mount_path="/archives/disabled", enabled=False
    )
    queued: list[int] = []

    def enqueue(archive_id: int) -> int:
        queued.append(archive_id)
        return archive_id

    monkeypatch.setattr(scan_archives, "enqueue_archive_scan", enqueue)
    call_command("scan_archives")
    assert queued == [enabled.pk]
    with pytest.raises(CommandError, match="disabilitato"):
        call_command("scan_archives", archive_id=disabled.pk)
