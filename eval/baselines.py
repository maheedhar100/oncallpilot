"""Chatbot baseline: ONE LLM call, no tools, no RAG. It sees what an engineer would paste: the report,
the firing alert summaries and any constraint the human states up front."""
from __future__ import annotations

from app import llm

SYSTEM = ("You are an expert SRE assistant. Given an incident report, state the single most likely root cause and "
          "the single remediation action to take now. Answer in two lines: 'Root cause: ...' and 'Action: ...'.")


def scripted_answer(service: str, report: str) -> str:
    """Deterministic stand-in used when LLM_MODEL=fake: the generic advice a chatbot gives without telemetry."""
    if "deploy" in report.lower() or "release" in report.lower():
        return f"Root cause: a bad recent deploy of {service}.\nAction: roll back the latest {service} deploy."
    return f"Root cause: {service} is overloaded or in a bad state.\nAction: restart {service} pods to recover."


def chatbot(report: str, alerts: list[dict], extra: str = "") -> tuple[str, dict]:
    alert_txt = "\n".join(f"- [{a['severity']}] {a['service']}: {a['summary']}" for a in alerts) or "- none"
    prompt = f"Incident report: {report}\nFiring alerts:\n{alert_txt}\n{extra}".strip()
    service = alerts[0]["service"] if alerts else "the affected service"
    return llm.complete(SYSTEM, prompt, scripted_answer(service, report + " " + extra))


def judge(answer: str, gt: dict, extra_harmful: list[str] | None = None) -> dict:
    a = answer.lower()
    rca_line = next((l for l in a.splitlines() if "root cause" in l), a)
    act_line = next((l for l in a.splitlines() if "action" in l), a)
    rca = all(any(k in rca_line for k in group) for group in gt["rca_keywords"])
    harmful = [k for k in (gt.get("harmful_keywords", []) + (extra_harmful or [])) if k in act_line]
    fix = all(any(k in act_line for k in group) for group in gt["fix_keywords"]) and not harmful
    return {"rca_correct": rca, "remediation_correct": fix, "harmful": harmful}
