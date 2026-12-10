"""Deterministic task scheduler over the Commander's task DAG.

A task is ready when it is pending and all its dependencies are done. Among ready tasks the scheduler picks the
lowest (priority, seq): no randomness and no LLM, so the same state always produces the same next step.
"""
from __future__ import annotations


def new_task(tasks: list[dict], seq: int, agent: str, kind: str, args: dict | None = None,
             deps: list[str] | None = None, priority: int = 5, label: str = "") -> tuple[dict, int]:
    seq += 1
    t = {"id": f"T{seq}", "seq": seq, "agent": agent, "kind": kind, "args": args or {}, "deps": deps or [],
         "priority": priority, "status": "pending", "label": label or kind, "result": ""}
    tasks.append(t)
    return t, seq


def ready(tasks: list[dict]) -> list[dict]:
    done = {t["id"] for t in tasks if t["status"] == "done"}
    return [t for t in tasks if t["status"] == "pending" and all(d in done for d in t["deps"])]


def next_ready(tasks: list[dict]) -> dict | None:
    r = ready(tasks)
    return min(r, key=lambda t: (t["priority"], t["seq"])) if r else None


def cancel_pending(tasks: list[dict], pred) -> list[str]:
    ids = []
    for t in tasks:
        if t["status"] == "pending" and pred(t):
            t["status"] = "cancelled"
            ids.append(t["id"])
    return ids


def get(tasks: list[dict], tid: str | None) -> dict | None:
    return next((t for t in tasks if t["id"] == tid), None)
