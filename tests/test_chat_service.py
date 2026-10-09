from typing import Any
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from test_hybrid_search import fixture, plan, scene, vector

from chevede.core.chat_service import ChatServices, ConversationBusy, ask_question
from chevede.core.models import AnalysisRun, ChatTurn, Conversation
from chevede.core.query_plan import QueryPlan
from chevede.core.search import QueryEmbeddings, SearchResult, hybrid_search


@pytest.mark.django_db(transaction=True)
def test_postgres_conversation_persistence_ownership_and_idempotency() -> None:
    user, _, _, _, _ = fixture()
    call_command("setup_chat_checkpoints")
    conversation = Conversation.objects.create(owner=user)
    calls: list[QueryPlan] = []

    def search(query: QueryPlan) -> list[SearchResult]:
        calls.append(query)
        return []

    def services(user: Any, run: AnalysisRun, values: dict[str, Any]) -> ChatServices:
        return ChatServices(None, None, search)

    request_id = uuid4()
    turn = ask_question(user, conversation.pk, "mare", request_id, services_factory=services)
    assert turn.status == ChatTurn.Status.COMPLETE
    assert turn.reduced_mode
    assert turn.latency_ms is not None
    assert turn.settings_snapshot["chat_max_results"]["value"] == 100
    assert len(turn.config_hash) == 64
    again = ask_question(user, conversation.pk, "mare", request_id, services_factory=services)
    assert again.pk == turn.pk
    assert len(calls) == 1
    with pytest.raises(ValueError, match="diversa"):
        ask_question(user, conversation.pk, "montagna", request_id, services_factory=services)
    other = get_user_model().objects.create_user(username="other")
    with pytest.raises(Conversation.DoesNotExist):
        ask_question(other, conversation.pk, "mare", uuid4(), services_factory=services)
    assert len(calls) == 1


@pytest.mark.django_db(transaction=True)
def test_reduced_chat_returns_only_published_accessible_db_evidence() -> None:
    user, run, record, video, hidden = fixture()
    scene(run, record, video, "mare", position=61)
    scene(run, record, hidden, "mare", position=61)
    call_command("setup_chat_checkpoints")
    conversation = Conversation.objects.create(owner=user)

    def services(user: Any, selected_run: AnalysisRun, values: dict[str, Any]) -> ChatServices:
        def search(query: QueryPlan) -> list[SearchResult]:
            return hybrid_search(
                user,
                query,
                QueryEmbeddings(record.pk, lambda texts: [vector() for _ in texts]),
                expected_run_id=selected_run.pk,
                configuration=values,
            )

        return ChatServices(None, None, search)

    turn = ask_question(user, conversation.pk, "mare", uuid4(), services_factory=services)
    assert turn.status == ChatTurn.Status.COMPLETE
    assert turn.reduced_mode
    assert len(turn.results) == 1
    result = turn.results[0]
    assert result["run_id"] == run.pk
    assert result["video_id"] == video.pk
    assert result["title"] == video.title
    assert result["filename"] == video.filename
    assert result["path"] == video.file_path
    assert result["start_ms"] == 61_000
    assert result["evidence"][0]["source"] == "visivo"


@pytest.mark.django_db(transaction=True)
def test_interrupted_request_resumes_from_postgres_without_planning_twice() -> None:
    from test_chat_graph import Client

    user, _, _, _, _ = fixture()
    call_command("setup_chat_checkpoints")
    conversation = Conversation.objects.create(owner=user)
    planner = Client(plan().model_dump())
    attempts = 0

    def search(query: QueryPlan) -> list[SearchResult]:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("simulated process interruption")
        return []

    def services(user: Any, run: AnalysisRun, values: dict[str, Any]) -> ChatServices:
        return ChatServices(planner, None, search)

    request_id = uuid4()
    with pytest.raises(RuntimeError, match="interruption"):
        ask_question(user, conversation.pk, "mare", request_id, services_factory=services)
    assert conversation.turns.get().status == ChatTurn.Status.PENDING
    with pytest.raises(ConversationBusy):
        ask_question(user, conversation.pk, "mare", uuid4(), services_factory=services)
    turn = ask_question(user, conversation.pk, "mare", request_id, services_factory=services)
    assert turn.status == ChatTurn.Status.COMPLETE
    assert len(planner.prompts) == 1
    assert attempts == 2
    assert conversation.turns.count() == 1


@pytest.mark.django_db(transaction=True)
def test_publication_change_stops_pending_request() -> None:
    user, run, _, _, _ = fixture()
    call_command("setup_chat_checkpoints")
    conversation = Conversation.objects.create(owner=user)

    def crash(query: QueryPlan) -> list[SearchResult]:
        raise RuntimeError("interruption")

    def services(user: Any, run: AnalysisRun, values: dict[str, Any]) -> ChatServices:
        return ChatServices(None, None, crash)

    request_id = uuid4()
    with pytest.raises(RuntimeError):
        ask_question(user, conversation.pk, "mare", request_id, services_factory=services)
    run.published = False
    run.published_at = None
    run.save()
    turn = ask_question(user, conversation.pk, "mare", request_id, services_factory=services)
    assert turn.status == ChatTurn.Status.FAILED
    assert turn.results == []


@pytest.mark.django_db(transaction=True)
def test_refinement_uses_previous_plan_only_in_its_own_conversation() -> None:
    from test_chat_graph import Client

    user, _, _, _, _ = fixture()
    call_command("setup_chat_checkpoints")
    first = Conversation.objects.create(owner=user)
    second = Conversation.objects.create(owner=user)
    planner = Client(plan().model_dump())

    def services(user: Any, run: AnalysisRun, values: dict[str, Any]) -> ChatServices:
        return ChatServices(planner, None, lambda query: [])

    for conversation, question in [(first, "mare"), (first, "solo in barca"), (second, "montagna")]:
        turn = ask_question(user, conversation.pk, question, uuid4(), services_factory=services)
        assert turn.status == ChatTurn.Status.COMPLETE
    assert planner.prompts[0]["piano_precedente"] == {}
    assert planner.prompts[1]["piano_precedente"] == plan().model_dump(mode="json")
    assert planner.prompts[2]["piano_precedente"] == {}


@pytest.mark.django_db(transaction=True)
def test_conversation_lock_excludes_another_database_connection() -> None:
    import psycopg
    from django.db import connection

    user, _, _, _, _ = fixture()
    conversation = Conversation.objects.create(owner=user)
    database = connection.settings_dict
    with psycopg.connect(
        dbname=database["NAME"],
        user=database["USER"],
        password=database["PASSWORD"],
        host=database["HOST"],
        port=database["PORT"],
        autocommit=True,
    ) as other:
        other.execute(
            "SELECT pg_advisory_lock(hashtextextended(%s, 0))", [f"chevede-chat:{conversation.pk}"]
        )
        with pytest.raises(ConversationBusy):
            ask_question(user, conversation.pk, "mare", uuid4())
        assert conversation.turns.count() == 0
