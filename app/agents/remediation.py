"""Remediation: pick a cited candidate, ask for approval, execute, verify; report the outcome to the Commander."""
from __future__ import annotations

import re

from langgraph.types import interrupt

from app.graph.events import Tracer, msg
from app.hitl import autonomy
from app.hitl.approvals import CONSTRAINT_BLOCKS, normalize

RISK = {"rollback_deploy": "medium", "restart_service": "medium", "scale_service": "low", "pause_job": "low",
        "set_feature_flag": "low", "clear_cache": "low", "failover_redis": "medium", "failover_gateway": "high", "enable_rate_limit": "low"}


def blocked_actions(constraints: list[str]) -> set[str]:
    return set().union(*[CONSTRAINT_BLOCKS.get(c, set()) for c in constraints]) if constraints else set()


def pick(rem: dict, constraints: list[str]) -> dict | None:
    blocked = blocked_actions(constraints)
    for c in rem.get("candidates", []):
        if c["key"] in rem.get("tried", []) or c.get("superseded") or c["action"] in blocked:
            continue
        if c["action"] in rem.get("avoid", []):
            continue
        return c
    return None


def _parse_human_action(text: str) -> dict | None:
    m = re.match(r"\s*(\w+)\s+([\w.\-]+)(.*)$", text or "")
    if not m:
        return None
    params = dict(re.findall(r"(\w+)=([\w.\-]+)", m.group(3)))
    for k, v in params.items():
        if v.lower() in ("true", "false"):
            params[k] = v.lower() == "true"
        elif v.isdigit():
            params[k] = int(v)
    return {"action": m.group(1), "target": m.group(2), "params": params, "rationale": "human-specified action",
            "doc_id": None, "key": f"{m.group(1)}:{m.group(2)}"}


def verify(tr: Tracer, alert: dict) -> tuple[str, str]:
    al = tr.tool("get_active_alerts")
    m = tr.tool("query_metrics", {"service": alert["service"], "metric": alert["metric"], "window": 5})
    latest = m["data"]["points"][-1]["v"] if m["ok"] else None
    if not al["ok"]:
        return "verification_failed", "could not read alerts"
    firing = al["data"]
    if any("worsening" in a.get("summary", "") or a["id"] == "A-900" for a in firing):
        return "worsened", f"incident WORSENED: {len(firing)} alerts firing, {alert['metric']}={latest}"
    if any(a["id"] == alert["id"] for a in firing):
        return "verification_failed", f"{alert['id']} still firing; {alert['metric']}={latest} (threshold {alert.get('threshold')})"
    return "resolved", f"{alert['id']} cleared; {alert['metric']}={latest} (threshold {alert.get('threshold')})"


def remediation_node(state: dict) -> dict:
    task = next(t for t in state["tasks"] if t["id"] == state["next_task"])
    tr = Tracer("remediation", task["id"])
    rem = state.get("remediation") or {}
    constraints = state.get("constraints", [])
    alert = state["incident"]["primary_alert"]
    hitl = state.get("hitl_count", 0)
    cand = pick(rem, constraints)

    def done(outcome: str, message: str, **data):
        return {"last_results": [{"task_id": task["id"], "kind": "remediate", "status": "done",
                                "data": {"outcome": outcome, **data}, "failed_tools": tr.failed_tools}],
                "trace": tr.events, "messages": [msg("remediation", message)], "hitl_count": hitl,
                "steps": 1}

    policy = autonomy.decide("action", cand["action"]) if cand else None
    approver = "human"
    if cand is not None and policy == "block":
        summary = f"{cand['action']} {cand['target']} {cand['params'] or ''}".strip()
        tr.hitl(f"suggest-only mode: proposing {summary} [{cand.get('doc_id')}] without executing")
        return done("suggested", f"**Remediation** — *suggest-only mode*: I recommend `{summary}` "
                                 f"(cited [{cand.get('doc_id')}]): {cand.get('rationale', '')} Nothing was executed.",
                    key=cand["key"], proposal={"action": cand["action"], "target": cand["target"], "params": cand["params"],
                                               "rationale": cand.get("rationale", ""), "doc_id": cand.get("doc_id")})
    if cand is None:
        why = "the knowledge base had insufficient guidance" if not rem.get("candidates") else \
            "all cited options were tried, rejected or blocked by constraints"
        tr.hitl(f"no safe candidate ({why}); asking the human for an action")
        ans = interrupt({"type": "question", "agent": "remediation",
                         "question": f"I have no safe remediation to propose ({why}). Type an action as "
                                     "`<action> <target> key=value` (e.g. `scale_service inventory replicas=8`), or 'escalate'."})
        hitl += 1
        text = ans.get("text", "") if isinstance(ans, dict) else str(ans)
        cand = _parse_human_action(text) if text.strip().lower() != "escalate" else None
        from app.tools.actions import ACTIONS
        if cand and cand["action"] not in ACTIONS:
            tr.hitl(f"human-specified action {cand['action']!r} is not a known action; escalating")
            cand = None
        if not cand:
            return done("escalated", "**Remediation** — escalated to a human; no action executed.")
        approved = True  # the human typed the action themselves
        params = cand["params"]
        decision = {"decision": "approve", "note": "human-specified"}
    elif policy == "auto":
        params = dict(cand["params"])
        approver = autonomy.POLICY_APPROVER
        decision = {"decision": "auto", "note": "auto-approved: low-risk action under auto_low_risk"}
        approved = True
        tr.hitl(f"auto-approved by policy ({autonomy.level()}): {cand['action']} {cand['target']}")
    else:
        payload = {"type": "approval", "kind": "action", "agent": "remediation", "action": cand["action"],
                   "target": cand["target"], "params": cand["params"], "rationale": cand.get("rationale", ""),
                   "citations": [cand["doc_id"]] if cand.get("doc_id") else [], "risk": RISK.get(cand["action"], "medium"),
                   "hypothesis": rem.get("hypothesis_title"), "constraints": constraints,
                   "summary": f"{cand['action']} {cand['target']} {cand['params'] or ''}".strip()}
        tr.hitl(f"approval requested: {payload['summary']} [{cand.get('doc_id')}]")
        decision = normalize(interrupt(payload))
        hitl += 1
        if decision["decision"] == "message":
            tr.hitl(f"human sent instruction instead of approving: {decision.get('text')!r}")
            return done("requirement_changed", f"**Remediation** — holding `{payload['summary']}`; new instruction received: "
                                               f"\"{decision.get('text')}\"", text=decision.get("text", ""), key=cand["key"])
        if decision["decision"] == "reject":
            tr.hitl(f"human REJECTED {cand['key']}" + (f": {decision.get('note')}" if decision.get("note") else ""))
            return done("rejected", f"**Remediation** — `{payload['summary']}` rejected by human"
                                    + (f" ({decision['note']})" if decision.get("note") else "") + ".",
                        key=cand["key"], note=decision.get("note", ""))
        params = dict(cand["params"])
        if decision["decision"] == "modify":
            params.update(decision.get("params") or {})
            tr.hitl(f"human MODIFIED params -> {params}")
        approved = True
    approval = {"approved": approved, "approver": approver, "decision": decision["decision"]}
    res = tr.tool("execute_action", {"action": cand["action"], "target": cand["target"], "params": params}, approval=approval)
    action_rec = {"action": cand["action"], "target": cand["target"], "params": params, "key": cand["key"],
                  "doc_id": cand.get("doc_id"), "at": (res.get("data") or {}).get("now"), "ok": res["ok"]}
    if not res["ok"]:
        return done("action_failed", f"**Remediation** — `{cand['key']}` FAILED: {res['error']['message']}",
                    key=cand["key"], error=res["error"]["message"], action=action_rec)
    outcome, detail = verify(tr, alert)
    action_rec["verification"] = detail
    tr.decision(f"verification after {cand['key']}: {outcome} ({detail})")
    icon = {"resolved": "✅", "worsened": "🚨", "verification_failed": "❌"}[outcome]
    return done(outcome, f"**Remediation** — executed `{cand['action']} {cand['target']} {params or ''}` "
                         f"(cited [{cand.get('doc_id')}]). Verification: {icon} {detail}", key=cand["key"], action=action_rec)
