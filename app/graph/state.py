"""LangGraph state for one incident."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


def collect(old, new):
    """Reducer for parallel worker results; the Commander clears it by returning "RESET"."""
    if isinstance(new, str) and new == "RESET":
        return []
    return list(old or []) + list(new or [])


class IncidentState(TypedDict, total=False):
    incident_id: str
    scenario: str
    report: str
    incident: dict[str, Any]          # service, symptom, severity, primary_alert, alerts
    hypotheses: list[dict]            # hypothesis board
    tasks: list[dict]                 # task DAG
    next_task: str | None
    next_tasks: list[str]
    seq: int
    constraints: list[str]
    inbox: list[str]                  # user messages not yet processed by the Commander
    replans: list[dict]
    sources: list[dict]
    conflicts: list[dict]
    remediation: dict[str, Any]
    actions: list[dict]
    status_updates: list[dict]
    postmortem: str
    tickets: list[dict]
    proposals: list[dict]
    critic: dict
    postmortem_files: dict
    root_cause: dict | None
    resolved: bool
    phase: str
    last_results: Annotated[list, collect]
    hitl_count: int
    steps: Annotated[int, operator.add]
    messages: Annotated[list, operator.add]
    trace: Annotated[list, operator.add]
