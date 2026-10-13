"""Conversazioni private, richieste idempotenti e checkpoint PostgreSQL."""

import hashlib
import json
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from time import monotonic
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db import connection
from django.utils import timezone
from pydantic import ValidationError

from chevede.adapters.contracts import StructuredClient
from chevede.adapters.runtime import AnalysisFailure
from chevede.adapters.vllm import VllmFailure
from chevede.core.chat_checkpoints import chat_checkpointer
from chevede.core.chat_graph import ChatState, build_chat_graph
from chevede.core.chat_results import visible_results
from chevede.core.models import AnalysisRun, ChatTurn, Conversation, SystemSetting
from chevede.core.query_plan import QueryPlan
from chevede.core.runtime_factory import query_embeddings_for_run
from chevede.core.search import SearchResult, SearchUnavailable, hybrid_search
from chevede.core.vllm_client import client_for_run

logger = logging.getLogger(__name__)


class ConversationBusy(Exception):
    pass


@dataclass(frozen=True)
class ChatServices:
    planner: StructuredClient | None
    reasoner: StructuredClient | None
    search: Callable[[QueryPlan], list[SearchResult]]


def production_services(user: Any, run: AnalysisRun, values: dict[str, Any]) -> ChatServices:
    def client(role: str) -> StructuredClient | None:
        payload = run.configuration.payload
        if role not in payload["models"] or role not in payload["prompts"]:
            return None
        return client_for_run(run, role)

    def search(plan: QueryPlan) -> list[SearchResult]:
        speech_only = (
            run.configuration.payload.get("settings", {}).get("analysis_sources", {}).get("value")
            == "speech"
        )
        embeddings = (
            query_embeddings_for_run(run)
            if any(item.fonte != "catalogo" for item in plan.vincoli)
            and not (speech_only and all(item.fonte == "visivo" for item in plan.vincoli))
            else None
        )
        return hybrid_search(user, plan, embeddings, expected_run_id=run.pk, configuration=values)

    return ChatServices(client("planner"), client("reasoner"), search)


@contextmanager
def conversation_lock(conversation_id: UUID) -> Iterator[None]:
    key = f"chevede-chat:{conversation_id}"
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", [key])
        acquired = cursor.fetchone()[0]
    if not acquired:
        raise ConversationBusy("È già in corso una richiesta in questa conversazione")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_unlock(hashtextextended(%s, 0))", [key])


def ask_question(
    user: Any,
    conversation_id: UUID,
    question: str,
    request_id: UUID,
    *,
    services_factory: Callable[
        [Any, AnalysisRun, dict[str, Any]], ChatServices
    ] = production_services,
) -> ChatTurn:
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    conversation = Conversation.objects.get(pk=conversation_id, owner=user)
    question = question.strip()
    maximum = SystemSetting.objects.get(key="chat_question_max_chars").value
    if not question or len(question) > maximum:
        raise ValueError("La domanda è vuota o supera la lunghezza consentita")
    with conversation_lock(conversation.pk):
        turn = conversation.turns.filter(request_id=request_id).first()
        if turn is not None:
            if turn.question != question:
                raise ValueError("La richiesta esiste già con una domanda diversa")
            if turn.status != ChatTurn.Status.PENDING:
                return turn
        else:
            if conversation.turns.filter(status=ChatTurn.Status.PENDING).exists():
                raise ConversationBusy("Riprendere prima la richiesta interrotta")
            run = (
                AnalysisRun.objects.filter(published=True, status=AnalysisRun.Status.COMPLETE)
                .select_related("configuration")
                .first()
            )
            if run is None:
                raise SearchUnavailable("Non è ancora disponibile una run pubblicata")
            snapshot = {
                item.key: {"version": item.version, "value": item.value}
                for item in SystemSetting.objects.all()
                if item.key.startswith(("search_", "chat_", "vllm_"))
            }
            digest = hashlib.sha256(
                json.dumps(
                    {"run": run.configuration.digest, "settings": snapshot},
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode()
            ).hexdigest()
            turn = ChatTurn.objects.create(
                conversation=conversation,
                request_id=request_id,
                question=question,
                run=run,
                config_hash=digest,
                settings_snapshot=snapshot,
            )
        started = monotonic()
        values = {key: item["value"] for key, item in turn.settings_snapshot.items()}
        try:
            run = turn.run
            if run is None or not AnalysisRun.objects.filter(pk=run.pk, published=True).exists():
                raise SearchUnavailable("La run pubblicata è cambiata: ripetere la ricerca")
            services = services_factory(user, run, values)

            def save(state: ChatState) -> None:
                if not AnalysisRun.objects.filter(pk=run.pk, published=True).exists():
                    raise SearchUnavailable("La run pubblicata è cambiata")
                if any(item["run_id"] != run.pk for item in state["results"]):
                    raise ValueError("Risultati di una run diversa")
                turn.plan = state["plan"]
                turn.results = state["results"]
                turn.widenings = state["widenings"]
                turn.reduced_mode = state["reduced_mode"]
                turn.status = ChatTurn.Status.COMPLETE
                turn.finished_at = timezone.now()
                turn.latency_ms = round((monotonic() - started) * 1000)
                turn.save()

            with chat_checkpointer() as saver:
                graph = build_chat_graph(
                    planner=services.planner,
                    reasoner=services.reasoner,
                    search=services.search,
                    save=save,
                    checkpointer=saver,
                    default_limit=values["chat_results_per_response"],
                    max_constraints=values["chat_max_constraints"],
                    max_results=values["chat_max_results"],
                    max_widenings=values["chat_widening_attempts"],
                    refresh=lambda results: visible_results(user, run.pk, results),
                )
                config = {
                    "configurable": {"thread_id": str(conversation.pk)},
                    "recursion_limit": 6 + 2 * values["chat_widening_attempts"],
                }
                checkpoint = graph.get_state(config)
                resume = checkpoint.next and checkpoint.values.get("request_id") == str(request_id)
                initial: ChatState = {
                    "question": question,
                    "request_id": str(request_id),
                    "previous_plan": checkpoint.values.get("plan", {}),
                    "plan": {},
                    "results": [],
                    "widenings": [],
                    "attempts": 0,
                    "reduced_mode": False,
                }
                graph.invoke(None if resume else initial, config)
        except (
            SearchUnavailable,
            AnalysisFailure,
            VllmFailure,
            ValidationError,
            ValueError,
        ) as error:
            logger.warning(
                "chat_request_failed",
                extra={
                    "run_id": turn.run_id,
                    "error_code": getattr(error, "code", type(error).__name__),
                },
            )
            turn.status = ChatTurn.Status.FAILED
            turn.error_message = "Ricerca non completata. Verificare la run pubblicata e i servizi, poi inviare una nuova richiesta."
            turn.finished_at = timezone.now()
            turn.latency_ms = round((monotonic() - started) * 1000)
            turn.save()
        if not conversation.title:
            conversation.title = question[: Conversation._meta.get_field("title").max_length]
        conversation.save()
        return turn
