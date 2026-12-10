"""Trace helpers: every agent step records tool calls, decisions, LLM calls and HITL events."""
from __future__ import annotations

import time

from app.tools import registry


class Tracer:
    def __init__(self, agent: str, task_id: str | None = None):
        self.agent = agent
        self.task_id = task_id
        self.events: list[dict] = []
        self.failed_tools: list[dict] = []

    def _add(self, type_: str, summary: str, **kw):
        self.events.append({"ts": time.strftime("%H:%M:%S"), "agent": self.agent, "task": self.task_id,
                            "type": type_, "summary": summary, **kw})

    def tool(self, name: str, args: dict | None = None, approval: dict | None = None) -> dict:
        res = registry.call(name, args or {}, approval=approval)
        short_args = {k: (v if not isinstance(v, (str, dict, list)) or len(str(v)) < 60 else str(v)[:57] + "...")
                      for k, v in (args or {}).items()}
        summ = f"{name}({short_args})" + ("" if res["ok"] else f" -> {res['error']['type']}: {res['error']['message']}")
        self._add("tool", summ, tool=name, ok=res["ok"], attempts=res["attempts"], latency_ms=res["latency_ms"])
        if not res["ok"]:
            self.failed_tools.append({"tool": name, **(res["error"] or {})})
        return res

    def decision(self, summary: str, **kw):
        self._add("decision", summary, **kw)

    def llm(self, purpose: str, meta: dict):
        status = meta.get("llm")
        self._add("llm", f"{purpose} via {status}" + (f" ({meta.get('error')})" if meta.get("error") else ""), llm=status)

    def hitl(self, summary: str, **kw):
        self._add("hitl", summary, **kw)

    def replan(self, reason: str, detail: str):
        self._add("replan", f"{reason}: {detail}", reason=reason)


def msg(agent: str, content: str, **kw) -> dict:
    return {"role": "assistant", "agent": agent, "content": content, **kw}
