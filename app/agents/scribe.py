"""Scribe: approval-gated status update and the postmortem."""
from __future__ import annotations

from langgraph.types import interrupt

from app import llm
from app.agents import prompts
from app.graph.events import Tracer, msg
from app.hitl import autonomy
from app.hitl.approvals import normalize


def _facts(state: dict) -> dict:
    inc = state["incident"]
    a = inc.get("primary_alert") or {}
    rc = state.get("root_cause") or {}
    acts = state.get("actions", [])
    return {"severity": inc.get("severity"), "title": inc.get("title"), "service": inc.get("service"),
            "since": a.get("started_at"), "root_cause": rc.get("title", "under investigation"),
            "actions": [f"{x['action']} {x['target']} {x['params'] or ''} -> {x.get('verification', 'failed')}" for x in acts],
            "resolved": state.get("resolved", False)}


def status_update(state: dict, task: dict, tr: Tracer) -> dict:
    f = _facts(state)
    last = f["actions"][-1] if f["actions"] else "none"
    fb = (f"[{f['severity']}] {f['title']}. Affected: {f['service']} since {f['since']}. Cause: {f['root_cause']}. "
          f"Action: {last}. Status: {'RESOLVED, monitoring' if f['resolved'] else 'MITIGATION IN PROGRESS'}. "
          f"Next update in 30 minutes or on change.")
    text, meta = llm.complete(prompts.SCRIBE_STATUS, str(f), fb)
    tr.llm("status update draft", meta)
    if autonomy.decide("status_update") == "block":
        tr.hitl("suggest-only mode: status update drafted, not posted")
        return {"status": "done", "data": {"posted": False, "draft": text}, "hitl": 0,
                "message": f"**Scribe** — *suggest-only mode*: draft status update (not posted):\n> {text}"}
    tr.hitl("approval requested for status update")
    d = normalize(interrupt({"type": "approval", "kind": "status_update", "agent": "scribe", "message": text,
                             "summary": "Post status update to #incidents", "citations": ["rb-incident-comms"]}))
    hitl = 1
    if d["decision"] in ("reject", "message"):
        tr.hitl("status update rejected; not posted")
        return {"status": "done", "data": {"posted": False}, "hitl": hitl,
                "message": "**Scribe** — status update not posted (rejected)."}
    if d["decision"] == "modify" and d.get("message"):
        text = d["message"]
    r = tr.tool("post_status_update", {"incident_id": state["incident_id"], "status": "resolved" if f["resolved"] else "mitigating",
                                       "message": text}, approval={"approved": True, "approver": "human"})
    slack = (r["data"] or {}).get("slack", {}) if r["ok"] else {}
    note = ("" if not slack.get("enabled") else " (also sent to Slack)" if slack.get("sent")
            else f" (Slack post FAILED: {slack.get('error')}; comms log written)")
    return {"status": "done" if r["ok"] else "failed", "data": {"posted": r["ok"], "message": text, "slack": slack}, "hitl": hitl,
            "message": f"**Scribe** — status update {'posted' + note if r['ok'] else 'FAILED to post'}:\n> {text}"}


def postmortem(state: dict, task: dict, tr: Tracer) -> dict:
    f = _facts(state)
    inc = state["incident"]
    rc = state.get("root_cause") or {}
    a = inc.get("primary_alert") or {}
    timeline = []
    for d in inc.get("deploys", []):
        timeline.append({"t": d["deployed_at"], "event": f"Deploy {d['service']} {d['version']}: {d['change']}"})
    if rc.get("onset_t"):
        timeline.append({"t": rc["onset_t"], "event": f"{a.get('metric')} anomaly onset (detected by analysis)"})
    if a.get("started_at"):
        timeline.append({"t": a["started_at"], "event": f"Alert {a.get('id')} fired: {a.get('summary')}"})
    for h in state.get("hypotheses", []):
        if h["status"] in ("refuted", "confirmed", "supported"):
            timeline.append({"t": "(investigation)", "event": f"Hypothesis {h['id']} '{h['title']}' {h['status']}"})
    for x in state.get("actions", []):
        timeline.append({"t": x.get("at") or "", "event": f"{x['action']} {x['target']} {x['params'] or ''}: "
                                                         f"{x.get('verification', 'failed')}"})
    timeline.sort(key=lambda e: e["t"] if e["t"][0].isdigit() else "9999")
    impact = f"{inc.get('service')} degraded ({a.get('summary', inc.get('symptom'))}); severity {inc.get('severity')}."
    fb = (f"On {str(a.get('started_at', ''))[:10]}, {impact} Root cause: {f['root_cause']}. "
          f"Mitigated by {f['actions'][-1] if f['actions'] else 'n/a'}. OnCallPilot tested "
          f"{len(state.get('hypotheses', []))} hypotheses and replanned {len([r for r in state.get('replans', []) if r['reason'] != 'critic_revision'])} time(s).")
    revise = task["args"].get("revise")
    ask = str(f) + f"\nEvidence: {rc.get('evidence', [])}"
    if revise:
        ask += ("\nA reviewer found these claims UNSUPPORTED by the recorded evidence. Remove or correct them and use only "
                "the facts above: " + "; ".join(revise))
        tr.hitl("Critic sent unsupported claims back for one revision: " + "; ".join(revise)[:300])
    summary, meta = llm.complete(prompts.SCRIBE_PM, ask, fb)
    tr.llm("postmortem summary", meta)
    # the Critic's own revision request is process metadata: echoing it would copy the unsupported claims back in
    lessons = [f"Replan ({r['reason']}): {r['detail']}" for r in state.get("replans", []) if r["reason"] != "critic_revision"]
    lessons += [f"Source conflict: {c['detail']}; preferred [{c['preferred']}]" for c in state.get("conflicts", [])]
    items = [f"Prevent recurrence of: {f['root_cause']}"]
    items += [f"Update or retire stale doc [{c['rejected']}]" for c in state.get("conflicts", [])]
    if any(r["reason"] == "tool_failure" for r in state.get("replans", [])):
        items.append("Investigate observability tool failures during the incident")
    items.append("Add an alert or dashboard panel that would have pinpointed the cause sooner")
    srcs = sorted({s["doc_id"] for s in state.get("sources", [])})
    tickets = []
    for i, item in enumerate(items):
        tk = tr.tool("create_ticket", {"incident_id": state["incident_id"], "title": item,
                                       "description": f"From postmortem of {state['incident_id']}: {inc.get('title', '')}",
                                       "priority": "P2" if i == 0 else "P3"})
        if tk["ok"]:
            tickets.append(tk["data"])
    refs = {t["title"]: t["ref"] for t in tickets}
    items = [f"{it} ({refs[it]})" if it in refs else it for it in items]
    r = tr.tool("generate_postmortem", {
        "incident_id": state["incident_id"], "title": inc.get("title", ""), "summary": summary, "impact": impact,
        "root_cause": f"{rc.get('title', 'Undetermined')} (`{rc.get('id', '?')}`)", "timeline": timeline,
        "actions_taken": f["actions"], "evidence": rc.get("evidence", []), "action_items": items, "sources": srcs,
        "lessons": lessons})
    md = r["data"]["markdown"] if r["ok"] else ""
    return {"status": "done" if r["ok"] else "failed", "data": {"markdown": md, "tickets": tickets,
                                                           "files": {"md": (r["data"] or {}).get("path"), "docx": (r["data"] or {}).get("docx_path")}}, "hitl": 0,
            "message": f"**Scribe** — postmortem {'REVISED per Critic' if revise else 'drafted'} ({len(md.splitlines())} lines); created {len(tickets)} follow-up "
                       f"ticket(s): {', '.join(t['ref'] for t in tickets) or 'none'}. See the Postmortem tab."}


def scribe_node(state: dict) -> dict:
    task = next(t for t in state["tasks"] if t["id"] == state["next_task"])
    tr = Tracer("scribe", task["id"])
    out = {"status_update": status_update, "postmortem": postmortem}[task["kind"]](state, task, tr)
    return {"last_results": [{"task_id": task["id"], "kind": task["kind"], "status": out["status"], "data": out["data"],
                            "failed_tools": tr.failed_tools}],
            "trace": tr.events, "messages": [msg("scribe", out["message"])],
            "hitl_count": state.get("hitl_count", 0) + out["hitl"], "steps": 1}
