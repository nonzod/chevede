"""Grafo della chat: piano validato, ricerca, allargamento dichiarato, evidenze."""

import json
import re
from collections.abc import Callable
from typing import Any, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from chevede.adapters.contracts import StructuredClient
from chevede.adapters.vllm import VllmFailure
from chevede.core.query_plan import Constraint, Filters, QueryPlan
from chevede.core.search import SearchResult


class ChatState(TypedDict, total=False):
    question: str
    request_id: str
    previous_plan: dict[str, Any]
    plan: dict[str, Any]
    results: list[dict[str, Any]]
    widenings: list[str]
    attempts: int
    reduced_mode: bool


class Rationale(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    risultato: int = Field(ge=0, strict=True)
    evidenza: int = Field(ge=0, strict=True)
    citazione: str = Field(min_length=1)


class Rationales(BaseModel):
    model_config = ConfigDict(extra="forbid")
    motivazioni: list[Rationale]


def reduced_constraints(question: str, text: str) -> list[Constraint]:
    """Preserva la fonte esplicita della domanda anche senza planner."""
    visual = re.search(
        r"\b(?:scen[ae]|inquadratur[ae]|fotogramm[ia]|immagin[ei]|"
        r"si vede|si vedono|mostra(?:no)?|visibil[ei])\b",
        question,
        re.IGNORECASE,
    )
    spoken = re.search(
        r"\b(?:si dice|si sente|pronunciat[oaie]|parlat[oaie]|dialog[oh]i?|"
        r"trascrizion[ei]|nel parlato)\b",
        question,
        re.IGNORECASE,
    )
    sources: list[Literal["visivo", "parlato"]] = ["visivo", "parlato"]
    if visual and not spoken:
        sources = ["visivo"]
    elif spoken and not visual:
        sources = ["parlato"]
    return [Constraint(fonte=source, testo=text) for source in sources]


def widened_plan(plan: QueryPlan) -> tuple[QueryPlan, str] | None:
    relaxed = plan.model_copy(deep=True)
    if plan.combinazione == "tutti_nello_stesso_video" and len(plan.vincoli) > 1:
        relaxed.combinazione = "almeno_uno"
        return relaxed, "Ora è sufficiente una corrispondenza con almeno uno dei vincoli richiesti."
    for name, label in (
        ("periodo", "periodo"),
        ("categoria", "categoria"),
        ("luogo", "luogo"),
        ("titolo", "titolo"),
    ):
        if getattr(relaxed.filtri, name) is not None:
            setattr(relaxed.filtri, name, None)
            return relaxed, f"È stato rimosso il filtro di catalogo sul campo {label}."
    # La fonte visivo/parlato, l'archivio richiesto e i permessi non cambiano.
    return None


def build_chat_graph(
    *,
    planner: StructuredClient | None,
    reasoner: StructuredClient | None,
    search: Callable[[QueryPlan], list[SearchResult]],
    save: Callable[[ChatState], None],
    checkpointer: BaseCheckpointSaver,
    default_limit: int,
    max_constraints: int,
    max_results: int,
    max_widenings: int,
    refresh: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] | None = None,
) -> Any:
    def plan_node(state: ChatState) -> dict[str, Any]:
        reduced = planner is None
        parsed: QueryPlan | None = None
        if planner is not None:
            try:
                parsed = planner.complete(
                    json.dumps(
                        {
                            "domanda": state["question"],
                            "piano_precedente": state.get("previous_plan", {}),
                            "limite_predefinito": default_limit,
                            "massimo_risultati": max_results,
                            "massimo_vincoli": max_constraints,
                            "istruzioni": "Distingui ciò che si vede da ciò che si dice. Non generare SQL o permessi. Usa il piano precedente soltanto per i raffinamenti della domanda.",
                        },
                        ensure_ascii=False,
                    ),
                    QueryPlan,
                )
            except VllmFailure as error:
                if not error.retryable:
                    raise
                reduced = True
        if parsed is None:
            quoted = re.search(r'«([^»]+)»|“([^”]+)”|"([^"]+)"', state["question"])
            search_text = next((part for part in quoted.groups() if part), None) if quoted else None
            search_text = search_text or state["question"]
            parsed = QueryPlan(
                vincoli=reduced_constraints(state["question"], search_text),
                combinazione="almeno_uno",
                granularita="scena",
                filtri=Filters(),
                limite=min(default_limit, max_results),
            )
        # Anche un client sostituibile deve superare la stessa validazione.
        parsed = QueryPlan.model_validate(parsed.model_dump())
        if len(parsed.vincoli) > max_constraints or parsed.limite > max_results:
            raise ValueError("Il piano supera i limiti configurati")
        return {"plan": parsed.model_dump(mode="json"), "reduced_mode": reduced}

    def execute_node(state: ChatState) -> dict[str, Any]:
        found = search(QueryPlan.model_validate(state["plan"]))
        return {"results": [result.model_dump(mode="json") for result in found]}

    def after_execute(state: ChatState) -> str:
        if (
            not state["results"]
            and not state["reduced_mode"]
            and state["attempts"] < max_widenings
            and widened_plan(QueryPlan.model_validate(state["plan"])) is not None
        ):
            return "widen"
        return "compose"

    def widen_node(state: ChatState) -> dict[str, Any]:
        change = widened_plan(QueryPlan.model_validate(state["plan"]))
        if change is None:
            raise ValueError("Nessun allargamento applicabile")
        plan, explanation = change
        return {
            "plan": plan.model_dump(mode="json"),
            "attempts": state["attempts"] + 1,
            "widenings": [*state["widenings"], explanation],
        }

    def compose_node(state: ChatState) -> dict[str, Any]:
        if refresh is not None:
            state = {**state, "results": refresh(state["results"])}
        if state["reduced_mode"] or not state["results"]:
            return {"results": state["results"]}
        if reasoner is None:
            return {"reduced_mode": True, "results": state["results"]}
        evidence = [
            {"risultato": index, "evidenze": result["evidence"]}
            for index, result in enumerate(state["results"])
        ]
        try:
            response = reasoner.complete(
                json.dumps(
                    {
                        "domanda": state["question"],
                        "risultati": evidence,
                        "istruzioni": "Per ogni risultato scegli un'evidenza e una sua citazione letterale che giustifica la corrispondenza. Non aggiungere metadati o deduzioni.",
                    },
                    ensure_ascii=False,
                ),
                Rationales,
            )
        except VllmFailure as error:
            if not error.retryable:
                raise
            return {"reduced_mode": True, "results": state["results"]}
        response = Rationales.model_validate(response.model_dump())
        if sorted(item.risultato for item in response.motivazioni) != list(range(len(evidence))):
            raise ValueError("Le motivazioni devono coprire i risultati senza duplicati")
        results = [dict(result) for result in state["results"]]
        for item in response.motivazioni:
            entries = results[item.risultato]["evidence"]
            if (
                item.evidenza >= len(entries)
                or item.citazione not in entries[item.evidenza]["text"]
            ):
                raise ValueError("La motivazione non corrisponde alle evidenze")
            results[item.risultato]["rationale"] = item.model_dump()
        return {"results": results}

    def save_node(state: ChatState) -> dict[str, Any]:
        if refresh is not None:
            state = {**state, "results": refresh(state["results"])}
        save(state)
        return {"results": state["results"]}

    graph = StateGraph(ChatState)
    graph.add_node("plan_query", plan_node)
    graph.add_node("execute", execute_node)
    graph.add_node("widen", widen_node)
    graph.add_node("compose", compose_node)
    graph.add_node("save", save_node)
    graph.add_edge(START, "plan_query")
    graph.add_edge("plan_query", "execute")
    graph.add_conditional_edges("execute", after_execute, {"widen": "widen", "compose": "compose"})
    graph.add_edge("widen", "execute")
    graph.add_edge("compose", "save")
    graph.add_edge("save", END)
    return graph.compile(checkpointer=checkpointer)
