from typing import Any
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from test_hybrid_search import fixture, plan, scene, vector

from chevede.core.chat_results import visible_results
from chevede.core.models import ChatTurn, Conversation
from chevede.core.search import QueryEmbeddings, hybrid_search


@pytest.mark.django_db
def test_chat_index_shows_when_search_is_available(client: Client) -> None:
    user = get_user_model().objects.create_user(username="visitor", password="unused")
    client.force_login(user)
    unavailable = client.get(reverse("chat"))
    assert "La ricerca sarà disponibile" in unavailable.content.decode()
    assert "Nuova conversazione</button>" not in unavailable.content.decode()

    fixture()
    available = client.get(reverse("chat"))
    assert "La ricerca sarà disponibile" not in available.content.decode()
    assert "Nuova conversazione</button>" in available.content.decode()


@pytest.mark.django_db
def test_chat_requires_login_owns_conversations_and_enforces_csrf() -> None:
    user, _, _, _, _ = fixture()
    client = Client(enforce_csrf_checks=True)
    assert client.get(reverse("chat")).status_code == 302
    client.force_login(user)
    assert client.post(reverse("chat")).status_code == 403
    page = client.get(reverse("chat"))
    assert page.status_code == 200
    response = client.post(
        reverse("chat"), {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}
    )
    assert response.status_code == 302
    conversation = Conversation.objects.get(owner=user)
    other = get_user_model().objects.create_user(username="other")
    client.force_login(other)
    url = reverse("conversation", args=[conversation.pk])
    assert client.get(url).status_code == 404
    assert (
        client.post(
            url,
            {
                "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
                "question": "mare",
                "request_id": uuid4(),
            },
        ).status_code
        == 404
    )


@pytest.mark.django_db
def test_history_rehydrates_metadata_and_hides_revoked_archives(client: Any) -> None:
    user, run, record, video, _ = fixture()
    scene(run, record, video, "mare <script>alert(1)</script>")
    results = hybrid_search(
        user, plan(), QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
    )
    stored = [item.model_dump(mode="json") for item in results]
    stored[0]["title"] = "Inventato dal modello"
    stored[0]["path"] = "/wrong/path"
    stored[0]["rationale"] = {"risultato": 0, "evidenza": 0, "citazione": "inventata"}
    refreshed = visible_results(user, run.pk, stored)
    assert refreshed[0]["title"] == video.title
    assert refreshed[0]["path"] == video.file_path
    assert "rationale" not in refreshed[0]
    conversation = Conversation.objects.create(owner=user)
    ChatTurn.objects.create(
        conversation=conversation,
        question="Trova il mare",
        run=run,
        status="complete",
        reduced_mode=True,
        results=stored,
    )
    client.force_login(user)
    url = reverse("conversation", args=[conversation.pk])
    page = client.get(url).content.decode()
    assert "Modalità ridotta" in page
    assert video.file_path in page
    assert "Inventato dal modello" not in page
    assert "<script>" not in page
    user.groups.clear()
    page = client.get(url).content.decode()
    assert video.file_path not in page
    assert "non sono più disponibili" in page


@pytest.mark.django_db
def test_history_rejects_unpublished_run_and_missing_evidence() -> None:
    user, run, record, video, _ = fixture()
    artifact = scene(run, record, video, "mare")
    stored = [
        item.model_dump(mode="json")
        for item in hybrid_search(
            user, plan(), QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts])
        )
    ]
    assert visible_results(user, run.pk, stored)
    artifact.delete()
    assert visible_results(user, run.pk, stored) == []
    run.published = False
    run.published_at = None
    run.save()
    assert visible_results(user, run.pk, stored) == []


@pytest.mark.django_db
def test_speech_run_explains_missing_visual_index(client: Client) -> None:
    user, run, _, _, _ = fixture(sources="speech")
    conversation = Conversation.objects.create(owner=user)
    ChatTurn.objects.create(
        conversation=conversation,
        question="Quali video contengono una scena con il mare?",
        run=run,
        status="complete",
        reduced_mode=True,
        plan={"vincoli": [{"fonte": "visivo", "testo": "mare"}]},
        results=[],
    )
    client.force_login(user)
    page = client.get(reverse("conversation", args=[conversation.pk])).content.decode()
    assert "le scene visive non sono ancora indicizzate" in page
    assert "Nessuna corrispondenza trovata" not in page
