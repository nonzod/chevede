import json
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from chevede.adapters.contracts import SchemaT
from chevede.adapters.vllm import VllmFailure
from chevede.core.chat_graph import ChatState, build_chat_graph, widened_plan
from chevede.core.query_plan import QueryPlan
from chevede.core.search import Evidence, SearchResult


def query() -> QueryPlan:
    return QueryPlan.model_validate(
        {
            "vincoli": [{"fonte": "visivo", "testo": "mare"}],
            "combinazione": "tutti_nello_stesso_video",
            "granularita": "scena",
            "filtri": {"archivio": 1, "luogo": "Roma", "titolo": "Viaggio"},
            "limite": 5,
        }
    )


class Client:
    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value
        self.prompts: list[dict[str, Any]] = []

    def complete(self, prompt: str, schema: type[SchemaT]) -> SchemaT:
        self.prompts.append(json.loads(prompt))
        return schema.model_validate(self.value)


def result() -> SearchResult:
    return SearchResult(
        video_id=1,
        run_id=1,
        title="Dal DB",
        archive="Archivio",
        filename="mare.mp4",
        path="/archives/mare.mp4",
        start_ms=1000,
        end_ms=2000,
        score=0.03,
        uncertain=False,
        evidence=[
            Evidence(
                constraint_index=0,
                source="visivo",
                artifact_id=1,
                start_ms=1000,
                end_ms=2000,
                text="Mare e barca",
                score=0.03,
            )
        ],
    )


def initial() -> ChatState:
    return {
        "question": "Trova il mare",
        "request_id": "one",
        "previous_plan": {},
        "plan": {},
        "results": [],
        "widenings": [],
        "attempts": 0,
        "reduced_mode": False,
    }


def test_graph_widens_with_limit_and_keeps_archive_and_modality() -> None:
    searches: list[QueryPlan] = []
    saved: list[ChatState] = []

    def search(plan: QueryPlan) -> list[SearchResult]:
        searches.append(plan)
        return []

    graph = build_chat_graph(
        planner=Client(query().model_dump()),
        reasoner=None,
        search=search,
        save=saved.append,
        checkpointer=InMemorySaver(),
        default_limit=5,
        max_constraints=8,
        max_results=10,
        max_widenings=1,
    )
    graph.invoke(initial(), {"configurable": {"thread_id": "one"}})
    assert len(searches) == 2
    assert searches[1].filtri.archivio == 1
    assert searches[1].filtri.luogo is None
    assert searches[1].filtri.titolo == "Viaggio"
    assert searches[1].vincoli == searches[0].vincoli
    assert len(saved[0]["widenings"]) == 1
    assert saved[0]["results"] == []
    minimal = query()
    minimal.filtri.luogo = minimal.filtri.titolo = None
    assert widened_plan(minimal) is None


def test_reduced_mode_searches_directly_without_reasoning_or_widening() -> None:
    reasoner = Client({})
    searches: list[QueryPlan] = []

    def search(plan: QueryPlan) -> list[SearchResult]:
        searches.append(plan)
        return [result()]

    graph = build_chat_graph(
        planner=None,
        reasoner=reasoner,
        search=search,
        save=lambda state: None,
        checkpointer=InMemorySaver(),
        default_limit=5,
        max_constraints=8,
        max_results=10,
        max_widenings=2,
    )
    request = initial()
    request["question"] = "In quale video si dice «Tu la firmi senza date»?"
    state = graph.invoke(request, {"configurable": {"thread_id": "one"}})
    assert state["reduced_mode"]
    assert state["widenings"] == []
    assert reasoner.prompts == []
    assert "rationale" not in state["results"][0]
    assert [(item.fonte, item.testo) for item in searches[0].vincoli] == [
        ("parlato", "Tu la firmi senza date"),
    ]


@pytest.mark.parametrize(
    ("question", "sources"),
    [
        ("Quali video contengono una scena con il mare?", ["visivo"]),
        ("In quali video si vede il mare?", ["visivo"]),
        ("Dove si dice mare?", ["parlato"]),
        ("Trova il mare", ["visivo", "parlato"]),
    ],
)
def test_reduced_mode_respects_explicit_source(question: str, sources: list[str]) -> None:
    searches: list[QueryPlan] = []

    def search(plan: QueryPlan) -> list[SearchResult]:
        searches.append(plan)
        return []

    graph = build_chat_graph(
        planner=None,
        reasoner=None,
        search=search,
        save=lambda state: None,
        checkpointer=InMemorySaver(),
        default_limit=5,
        max_constraints=8,
        max_results=10,
        max_widenings=0,
    )
    request = initial()
    request["question"] = question
    graph.invoke(request, {"configurable": {"thread_id": "one"}})
    assert [item.fonte for item in searches[0].vincoli] == sources


@pytest.mark.parametrize("quote,valid", [("Mare", True), ("Venezia", False)])
def test_reasoner_can_only_quote_existing_evidence(quote: str, valid: bool) -> None:
    saved: list[ChatState] = []
    graph = build_chat_graph(
        planner=Client(query().model_dump()),
        reasoner=Client({"motivazioni": [{"risultato": 0, "evidenza": 0, "citazione": quote}]}),
        search=lambda plan: [result()],
        save=saved.append,
        checkpointer=InMemorySaver(),
        default_limit=5,
        max_constraints=8,
        max_results=10,
        max_widenings=0,
    )
    if valid:
        state = graph.invoke(initial(), {"configurable": {"thread_id": "one"}})
        assert state["results"][0]["rationale"]["citazione"] == quote
        assert state["results"][0]["title"] == "Dal DB"
    else:
        with pytest.raises(ValueError, match="evidenze"):
            graph.invoke(initial(), {"configurable": {"thread_id": "one"}})
        assert not saved


def test_invalid_plan_never_reaches_search() -> None:
    graph = build_chat_graph(
        planner=Client({**query().model_dump(), "sql": "SELECT 1"}),
        reasoner=None,
        search=lambda plan: pytest.fail("invalid plan reached search"),
        save=lambda state: None,
        checkpointer=InMemorySaver(),
        default_limit=5,
        max_constraints=8,
        max_results=10,
        max_widenings=0,
    )
    with pytest.raises(ValueError):
        graph.invoke(initial(), {"configurable": {"thread_id": "one"}})


def test_transient_planner_failure_uses_reduced_mode() -> None:
    class Unavailable:
        def complete(self, prompt: str, schema: type[SchemaT]) -> SchemaT:
            raise VllmFailure("connection_error", retryable=True)

    graph = build_chat_graph(
        planner=Unavailable(),
        reasoner=None,
        search=lambda plan: [],
        save=lambda state: None,
        checkpointer=InMemorySaver(),
        default_limit=5,
        max_constraints=8,
        max_results=10,
        max_widenings=2,
    )
    state = graph.invoke(initial(), {"configurable": {"thread_id": "one"}})
    assert state["reduced_mode"]
