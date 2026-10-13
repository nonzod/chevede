from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from test_hybrid_search import fixture, scene, vector

from chevede.core.models import ChatTurn, Conversation, TranscriptChunk


@pytest.mark.django_db
def test_preflight_reports_catalog_and_permissions_without_writing_chat() -> None:
    allowed, run, record, video, _ = fixture()
    scene(run, record, video, "mare", position=61)
    get_user_model().objects.create_user(username="denied")
    output = StringIO()

    call_command(
        "preflight_chat_smoke",
        authorized_user=allowed.username,
        denied_user="denied",
        video_id=[video.pk],
        stdout=output,
    )

    report = output.getvalue()
    assert f"Run {run.pk}" in report
    assert video.title in report and video.filename in report and video.file_path in report
    assert "prima scena 1:01" in report
    assert "reader=True, denied=False" in report
    assert not Conversation.objects.exists() and not ChatTurn.objects.exists()


@pytest.mark.django_db
def test_preflight_rejects_unpublished_run() -> None:
    allowed, run, _, video, _ = fixture()
    get_user_model().objects.create_user(username="denied")
    run.published = False
    run.published_at = None
    run.save(update_fields=["published", "published_at"])

    with pytest.raises(CommandError, match="esattamente una run"):
        call_command(
            "preflight_chat_smoke",
            authorized_user=allowed.username,
            denied_user="denied",
            video_id=[video.pk],
            stdout=StringIO(),
        )


@pytest.mark.django_db
def test_preflight_rejects_missing_visual_embedding() -> None:
    allowed, _, _, video, _ = fixture()
    get_user_model().objects.create_user(username="denied")

    with pytest.raises(CommandError, match="manca un embedding visivo valido"):
        call_command(
            "preflight_chat_smoke",
            authorized_user=allowed.username,
            denied_user="denied",
            video_id=[video.pk],
            stdout=StringIO(),
        )


@pytest.mark.django_db
def test_preflight_rejects_embedding_from_another_model() -> None:
    allowed, run, record, video, _ = fixture()
    get_user_model().objects.create_user(username="denied")
    embedded_scene = scene(run, record, video, "mare")
    embedded_scene.embedding_model = None
    embedded_scene.save(update_fields=["embedding_model"])

    with pytest.raises(CommandError, match="manca un embedding visivo valido"):
        call_command(
            "preflight_chat_smoke",
            authorized_user=allowed.username,
            denied_user="denied",
            video_id=[video.pk],
            stdout=StringIO(),
        )


@pytest.mark.django_db
def test_preflight_accepts_speech_run_with_matching_transcript_embedding() -> None:
    allowed, run, record, video, _ = fixture(sources="speech")
    get_user_model().objects.create_user(username="denied")
    TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=62000,
        end_ms=64000,
        text="Tu la firmi senza date",
        speakers=["Voce 1"],
        embedding=vector(),
        embedding_model=record,
    )
    output = StringIO()

    call_command(
        "preflight_chat_smoke",
        authorized_user=allowed.username,
        denied_user="denied",
        video_id=[video.pk],
        stdout=output,
    )

    assert "primo blocco 1:02" in output.getvalue()
    assert "scene 0 | blocchi parlato 1" in output.getvalue()


@pytest.mark.django_db
def test_preflight_can_check_complete_unpublished_run_by_id() -> None:
    allowed, run, record, video, _ = fixture(sources="speech")
    get_user_model().objects.create_user(username="denied")
    TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=62000,
        end_ms=64000,
        text="Tu la firmi senza data",
        speakers=["Voce 1"],
        embedding=vector(),
        embedding_model=record,
    )
    run.published = False
    run.published_at = None
    run.save()
    output = StringIO()

    call_command(
        "preflight_chat_smoke",
        authorized_user=allowed.username,
        denied_user="denied",
        video_id=[video.pk],
        run_id=run.pk,
        stdout=output,
    )

    assert f"Run {run.pk}" in output.getvalue()
    assert "reader=True, denied=False" in output.getvalue()
    assert "primo blocco 1:02" in output.getvalue()
    assert not Conversation.objects.exists() and not ChatTurn.objects.exists()


@pytest.mark.django_db
def test_preflight_rejects_incomplete_selected_run() -> None:
    allowed, run, _, video, _ = fixture()
    get_user_model().objects.create_user(username="denied")
    run.published = False
    run.published_at = None
    run.status = run.Status.RUNNING
    run.save()

    with pytest.raises(CommandError, match="run completa"):
        call_command(
            "preflight_chat_smoke",
            authorized_user=allowed.username,
            denied_user="denied",
            video_id=[video.pk],
            run_id=run.pk,
            stdout=StringIO(),
        )


@pytest.mark.django_db
def test_preflight_accepts_indexed_video_without_speech() -> None:
    allowed, run, _, video, _ = fixture(sources="speech")
    get_user_model().objects.create_user(username="denied")
    output = StringIO()

    call_command(
        "preflight_chat_smoke",
        authorized_user=allowed.username,
        denied_user="denied",
        video_id=[video.pk],
        run_id=run.pk,
        stdout=output,
    )

    assert f"Video {video.pk}: nessun parlato rilevato." in output.getvalue()


@pytest.mark.django_db
def test_preflight_rejects_unembedded_transcript() -> None:
    allowed, run, _, video, _ = fixture(sources="speech")
    get_user_model().objects.create_user(username="denied")
    TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=62000,
        end_ms=64000,
        text="Parlato presente",
        speakers=["Voce 1"],
    )

    with pytest.raises(CommandError, match="manca un embedding del parlato valido"):
        call_command(
            "preflight_chat_smoke",
            authorized_user=allowed.username,
            denied_user="denied",
            video_id=[video.pk],
            run_id=run.pk,
            stdout=StringIO(),
        )


@pytest.mark.django_db
def test_preflight_rejects_visual_embedding_in_speech_run() -> None:
    allowed, run, record, video, _ = fixture(sources="speech")
    get_user_model().objects.create_user(username="denied")
    TranscriptChunk.objects.create(
        run=run,
        video=video,
        position=0,
        start_ms=62000,
        end_ms=64000,
        text="Tu la firmi senza data",
        speakers=["Voce 1"],
        embedding=vector(),
        embedding_model=record,
    )
    scene(run, record, video, "descrizione non revisionata")

    with pytest.raises(CommandError, match="contiene embedding visivi"):
        call_command(
            "preflight_chat_smoke",
            authorized_user=allowed.username,
            denied_user="denied",
            video_id=[video.pk],
            stdout=StringIO(),
        )
