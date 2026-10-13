"""Controlli in sola lettura prima della prova reale della chat."""

from typing import Any

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from chevede.core.models import AnalysisRun, PipelineStep, Scene, TranscriptChunk, TranscriptSegment
from chevede.core.permissions import accessible_videos


class Command(BaseCommand):
    help = "Mostra i prerequisiti della prova chat senza creare conversazioni o cambiare run."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--authorized-user", required=True)
        parser.add_argument("--denied-user", required=True)
        parser.add_argument("--video-id", type=int, action="append", required=True)
        parser.add_argument("--run-id", type=int)

    def handle(self, *args: Any, **options: Any) -> None:
        users = get_user_model().objects
        authorized = users.filter(username=options["authorized_user"], is_active=True).first()
        denied = users.filter(username=options["denied_user"], is_active=True).first()
        if authorized is None or denied is None:
            raise CommandError("Servono due utenti attivi già presenti nel database.")
        if authorized.pk == denied.pk:
            raise CommandError("Usare due utenti distinti.")

        selected_ids = set(options["video_id"])
        if options["run_id"] is None:
            published = list(
                AnalysisRun.objects.filter(published=True, status=AnalysisRun.Status.COMPLETE)
                .select_related("configuration")
                .order_by("pk")
            )
            self.stdout.write(f"Run complete pubblicate: {[run.pk for run in published]}")
            if len(published) != 1:
                raise CommandError(
                    "La prova chat richiede esattamente una run completa pubblicata."
                )
            run = published[0]
        else:
            run = (
                AnalysisRun.objects.filter(pk=options["run_id"], status=AnalysisRun.Status.COMPLETE)
                .select_related("configuration")
                .first()
            )
            if run is None:
                raise CommandError("La prova richiede una run completa esistente.")
        speech_only = (
            run.configuration.payload.get("settings", {}).get("analysis_sources", {}).get("value")
            == "speech"
        )
        embedding_model = run.configuration.model_references.filter(role="embedding").first()
        if embedding_model is None:
            raise CommandError(f"Run {run.pk}: modello embedding assente dallo snapshot.")
        run_ids = set(run.videos.values_list("pk", flat=True))
        if not selected_ids <= run_ids:
            missing_ids = sorted(selected_ids - run_ids)
            raise CommandError(f"Video assenti dalla run {run.pk}: {missing_ids}")

        allowed_ids = set(
            accessible_videos(authorized).filter(pk__in=selected_ids).values_list("pk", flat=True)
        )
        denied_ids = set(
            accessible_videos(denied).filter(pk__in=selected_ids).values_list("pk", flat=True)
        )
        self.stdout.write(f"Run {run.pk}: snapshot {run.configuration.digest}, trial={run.trial}")
        for video in (
            run.videos.filter(pk__in=selected_ids).select_related("archive").order_by("pk")
        ):
            first_scene = (
                Scene.objects.filter(
                    run=run,
                    video=video,
                    embedding__isnull=False,
                    embedding_model_id=embedding_model.model_id,
                    config_hash=run.configuration.digest,
                )
                .order_by("start_ms")
                .first()
            )
            visual = Scene.objects.filter(
                run=run,
                video=video,
                embedding__isnull=False,
                embedding_model_id=embedding_model.model_id,
                config_hash=run.configuration.digest,
            ).count()
            spoken = TranscriptChunk.objects.filter(
                run=run,
                video=video,
                embedding__isnull=False,
                embedding_model_id=embedding_model.model_id,
                config_hash=run.configuration.digest,
            ).count()
            first_chunk = (
                TranscriptChunk.objects.filter(
                    run=run,
                    video=video,
                    embedding__isnull=False,
                    embedding_model_id=embedding_model.model_id,
                    config_hash=run.configuration.digest,
                )
                .order_by("start_ms")
                .first()
            )
            first_artifact = first_chunk if speech_only else first_scene
            minute = (
                f"{first_artifact.start_ms // 60000}:{first_artifact.start_ms // 1000 % 60:02d}"
                if first_artifact
                else "—"
            )
            first_label = "primo blocco" if speech_only else "prima scena"
            self.stdout.write(
                f"Video {video.pk}: {video.title} | {video.filename} | {video.file_path} | "
                f"{first_label} {minute} | scene {visual} | blocchi parlato {spoken} | "
                f"accesso {authorized.username}={video.pk in allowed_ids}, "
                f"{denied.username}={video.pk in denied_ids}"
            )
            if speech_only and spoken == 0:
                has_text = TranscriptChunk.objects.filter(run=run, video=video).exists()
                has_text |= TranscriptSegment.objects.filter(run=run, video=video).exists()
                indexed = PipelineStep.objects.filter(
                    run=run,
                    video=video,
                    name=PipelineStep.Name.INDEXED,
                    status=PipelineStep.Status.COMPLETE,
                    config_hash=run.configuration.digest,
                ).exists()
                if has_text or not indexed:
                    raise CommandError(f"Video {video.pk}: manca un embedding del parlato valido.")
                self.stdout.write(f"Video {video.pk}: nessun parlato rilevato.")
            if (
                speech_only
                and Scene.objects.filter(run=run, video=video, embedding__isnull=False).exists()
            ):
                raise CommandError(f"Video {video.pk}: la run parlata contiene embedding visivi.")
            if not speech_only and visual == 0:
                raise CommandError(f"Video {video.pk}: manca un embedding visivo valido.")
        if allowed_ids != selected_ids or denied_ids:
            raise CommandError("Permessi non pronti per la prova autorizzato/negato.")
        self.stdout.write(self.style.SUCCESS("Preflight DB pronto; eseguire le domande nella UI."))
