"""LangGraph wiring + an IncidentSession driver used by the UI, CLI and eval harness."""
from __future__ import annotations

import uuid
from typing import Callable, Iterator

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send

from app.agents.commander import commander_node
from app.agents.critic import critic_node
from app.agents.investigator import investigator_node
from app.agents.knowledge import knowledge_node
from app.agents.remediation import remediation_node
from app.agents.scribe import scribe_node
from app.agents.triage import triage_node
from app.graph.state import IncidentState
from app.hitl import autonomy
from app.tools import registry
from app.tools.simclient import get_sim

AGENTS = ["investigator", "knowledge", "remediation", "scribe", "critic"]


def _route(state: dict):
    """Fan out: one Send per scheduled task. Independent read-only tasks run concurrently in one superstep and
    their results are merged (reducers) before the Commander runs again."""
    ids = state.get("next_tasks") or []
    if not ids:
        return END
    by_id = {t["id"]: t for t in state["tasks"]}
    return [Send(by_id[i]["agent"], {**state, "next_task": i}) for i in ids]


def build_graph(checkpointer=None):
    g = StateGraph(IncidentState)
    g.add_node("triage", triage_node)
    g.add_node("commander", commander_node)
    g.add_node("investigator", investigator_node)
    g.add_node("knowledge", knowledge_node)
    g.add_node("remediation", remediation_node)
    g.add_node("scribe", scribe_node)
    g.add_node("critic", critic_node)
    g.add_edge(START, "triage")
    g.add_edge("triage", "commander")
    g.add_conditional_edges("commander", _route, [*AGENTS, END])
    for a in AGENTS:
        g.add_edge(a, "commander")
    return g.compile(checkpointer=checkpointer or MemorySaver())


class IncidentSession:
    """One incident run. stream() yields (node, update) pairs; pending holds the open interrupt, if any."""

    def __init__(self, scenario: str, report: str | None = None, faults: dict | None = None, seed: int = 7,
                 load_scenario: bool = True, autonomy_level: str | None = None):
        from shopsim.scenarios import SCENARIOS
        self.scenario = scenario
        self.report = report if report is not None else SCENARIOS[scenario].report
        self.faults = faults or {}
        self.autonomy = autonomy_level
        autonomy.set_level(autonomy_level)
        registry.set_faults(self.faults)
        if load_scenario:
            get_sim().load(scenario, seed)
        self.graph = build_graph()
        self.incident_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
        self.config = {"configurable": {"thread_id": self.incident_id}, "recursion_limit": 200}
        self.started = False

    def _input(self):
        return {"incident_id": self.incident_id, "scenario": self.scenario, "report": self.report, "hitl_count": 0,
                "steps": 0, "messages": [{"role": "user", "content": self.report}], "trace": []}

    def stream(self, resume=None) -> Iterator[tuple[str, dict]]:
        registry.set_faults(self.faults)
        autonomy.set_level(self.autonomy)
        if not self.started:
            inp, self.started = self._input(), True
        else:
            inp = Command(resume=resume)
        for chunk in self.graph.stream(inp, self.config, stream_mode="updates"):
            for node, upd in chunk.items():
                if node == "__interrupt__":
                    continue
                yield node, upd or {}

    @property
    def snapshot(self):
        return self.graph.get_state(self.config)

    @property
    def state(self) -> dict:
        return dict(self.snapshot.values)

    @property
    def pending(self) -> dict | None:
        for t in self.snapshot.tasks:
            for itr in getattr(t, "interrupts", ()) or ():
                return itr.value
        return None

    @property
    def done(self) -> bool:
        return self.started and not self.snapshot.next

    def inject_message(self, text: str) -> None:
        """Queue a free-text instruction for the Commander (processed at its next step)."""
        inbox = list(self.state.get("inbox") or []) + [text]
        self.graph.update_state(self.config, {"inbox": inbox, "messages": [{"role": "user", "content": text}]})

    def run(self, responder: Callable[[dict], object], max_interrupts: int = 20,
            on_update: Callable[[str, dict], None] | None = None) -> dict:
        resume = None
        for _ in range(max_interrupts + 1):
            for node, upd in self.stream(resume):
                if on_update:
                    on_update(node, upd)
            p = self.pending
            if p is None:
                break
            resume = responder(p)
        return self.state
