"""LangGraph state for one incident."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class IncidentState(TypedDict, total=False):
    incident_id: str
    scenario: str
    report: str
    incident: dict[str, Any]          # service, symptom, severity, primary_alert, alerts
    hypotheses: list[dict]            # hypothesis board
    tasks: list[dict]                 # task DAG
    next_task: str | None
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
    root_cause: dict | None
    resolved: bool
    phase: str
    last_result: dict | None
    hitl_count: int
    steps: int
    messages: Annotated[list, operator.add]
    trace: Annotated[list, operator.add]
