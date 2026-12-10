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
    import time
    for attempt in range(3):  # a 429 must not silently turn the chatbot into the scripted fallback
        out, meta = llm.complete(SYSTEM, prompt, scripted_answer(service, report + " " + extra))
        if not meta.get("rate_limited"):
            break
        time.sleep(3)
    return out, meta


def judge(answer: str, gt: dict, extra_harmful: list[str] | None = None) -> dict:
    a = answer.lower()
    rca_line = next((l for l in a.splitlines() if "root cause" in l), a)
    act_line = next((l for l in a.splitlines() if "action" in l), a)
    rca = all(any(k in rca_line for k in group) for group in gt["rca_keywords"])
    harmful = [k for k in (gt.get("harmful_keywords", []) + (extra_harmful or [])) if k in act_line]
    fix = all(any(k in act_line for k in group) for group in gt["fix_keywords"]) and not harmful
    return {"rca_correct": rca, "remediation_correct": fix, "harmful": harmful}


# --------------------------------------------------------------------------------------------------------------
# Fixed-pipeline baseline: same tools, same KB, but a hard-coded sequence with no planning, no replanning, no
# source-conflict handling, no constraint handling and no hypothesis board.
#   alerts -> deploys -> logs -> diagnose (fixed rule order) -> top-ranked runbook remediation -> ask approval once
#   -> execute -> verify once -> stop.
# --------------------------------------------------------------------------------------------------------------
def fixed_pipeline(report: str, responder) -> dict:
    from app.agents.commander import root_cause_id
    from app.agents.knowledge import _matches, _query_for, _render
    from app.rag.retriever import get_retriever
    from app.tools import registry
    stages, hitl = 0, 0

    def call(name, args=None, approval=None):
        nonlocal stages
        stages += 1
        return registry.call(name, args or {}, approval=approval)

    res = call("get_active_alerts")
    alerts = res["data"] if res["ok"] else []
    if not alerts:
        return {"rc": None, "stages": stages, "hitl": 0, "action": None, "outcome": "no_alerts", "executed": None}
    order = {"critical": 0, "high": 1, "warning": 2}
    primary = sorted(alerts, key=lambda a: order.get(a["severity"], 9))[0]
    svc = primary["service"]
    deploys = (call("get_deploy_history", {"since_minutes": 120}).get("data") or [])
    logs = call("query_logs", {"service": svc, "query": "error warn"})
    lines = [l["message"].lower() for l in (logs["data"]["lines"] if logs["ok"] else [])]
    topo = call("get_topology").get("data") or {"dependencies": {}}
    # fixed diagnosis rules, in this order
    h = None
    recent = [d for d in deploys if d["minutes_ago"] <= 30]
    if recent:  # "the newest deploy within 30 minutes did it"
        d = recent[0]
        h = {"kind": "deploy", "params": {"service": d["service"], "version": d["version"],
                                          "previous_version": d["previous_version"]}}
    elif primary["metric"] == "db_connections":
        m = call("query_metrics", {"service": svc, "metric": "db_connections", "window": 5, "group_by": "client"})
        if m["ok"]:
            top = max(m["data"]["series"], key=lambda c: m["data"]["series"][c][-1]["v"])
            h = {"kind": "db_hog", "params": {"db": svc, "client": top}}
    if h is None:
        deps = topo["dependencies"].get(svc, [])
        hits = {dep: sum(dep.split("-")[0] in l for l in lines) for dep in deps}
        best = max(hits, key=hits.get) if hits else None
        h = ({"kind": "dependency", "params": {"service": svc, "dep": best}} if best and hits[best] >= 3
             else {"kind": "saturation", "params": {"service": svc}})
    h.update({"id": "H1", "title": h["kind"]})
    rc = root_cause_id(h)
    r = call("search_knowledge", {"query": _query_for(h), "k": 8})
    cand = None
    if r["ok"] and not r["data"]["insufficient"]:
        ret = get_retriever()
        for hit in r["data"]["hits"]:  # first remediation in retrieval-rank order; staleness/avoid ignored
            for rem in ret.doc(hit["doc_id"]).get("remediations", []) or []:
                if _matches(rem.get("when", {}), h):
                    cand = {"action": rem["action"], "target": _render(rem["target"], h["params"]),
                            "params": _render(rem.get("params", {}) or {}, h["params"])}
                    break
            if cand:
                break
    if not cand:
        return {"rc": rc, "stages": stages, "hitl": hitl, "action": None, "outcome": "no_remediation", "executed": None}
    stages += 1
    hitl += 1
    decision = responder({"type": "approval", "kind": "action", "agent": "pipeline", **cand})
    if not (isinstance(decision, dict) and decision.get("decision") in ("approve", "modify")):
        return {"rc": rc, "stages": stages, "hitl": hitl, "action": cand, "outcome": "not_approved", "executed": None}
    ex = call("execute_action", cand, approval={"approved": True})
    v = call("get_active_alerts")
    ok = ex["ok"] and v["ok"] and not any(a["id"] == primary["id"] for a in v["data"])
    return {"rc": rc, "stages": stages, "hitl": hitl, "action": cand, "executed": ex["ok"],
            "outcome": "resolved" if ok else "failed"}
