"""Pubblicazione atomica dell'unica esecuzione visibile alla chat."""

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from chevede.core.models import AnalysisRun


def publish_analysis_run(run_id: int) -> AnalysisRun:
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ["chevede:publish-run"])
        run = AnalysisRun.objects.select_for_update().get(pk=run_id)
        if run.status != AnalysisRun.Status.COMPLETE:
            raise ValidationError("Solo una run completata può essere pubblicata")
        if not run.run_videos.exists():
            raise ValidationError("La run deve contenere almeno un video")
        AnalysisRun.objects.filter(published=True).exclude(pk=run.pk).update(
            published=False, published_at=None
        )
        run.published = True
        run.published_at = timezone.now()
        run.save()
        return run
