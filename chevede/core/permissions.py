"""Permessi applicativi aggiunti dal codice a ricerche e dettagli."""

from typing import Any

from django.db.models import QuerySet

from chevede.core.models import Archive, Video


def accessible_archives(user: Any) -> QuerySet:
    archives = Archive.objects.filter(enabled=True)
    if not user.is_authenticated or not user.is_active:
        return archives.none()
    if user.is_superuser:
        return archives
    return archives.filter(allowed_groups__in=user.groups.all()).distinct()


def accessible_videos(user: Any) -> QuerySet:
    return Video.objects.filter(present=True, archive__in=accessible_archives(user))
