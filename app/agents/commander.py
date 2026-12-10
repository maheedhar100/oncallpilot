"""Incident Commander: owns the hypothesis board and task DAG, replans on events, schedules deterministically.

Replan triggers: hypothesis_refuted, tool_failure, verification_failed, approval_rejected, requirement_changed.
"""
from __future__ import annotations

import copy

from app import config
from app.agents.remediation import blocked_actions, pick
from app.graph import scheduler as S
from app.graph.events import Tracer, msg
from app.hitl.approvals import parse_constraints

PRIORS = {
    "error_rate": {"deploy": .60, "dependency": .35, "saturation": .20, "db_hog": .30},
    "latency": {"deploy": .55, "dependency": .30, "saturation": .45, "db_hog": .30},
    "db_connections": {"deploy": .40, "dependency": .20, "saturation": .20, "db_hog": .65},
    "payment_failures": {"deploy": .45, "dependency": .35, "saturation": .15, "db_hog": .20},
    "cache_errors": {"deploy": .45, "dependency": .35, "saturation": .20, "db_hog": .20},
}
MAX_HYPOTHESES = 5
MAX_REMEDIATION_ATTEMPTS = 6


def root_cause_id(h: dict) -> str:
    p = h["params"]
    return {"deploy": f"deploy:{p.get('service')}:{p.get('version')}",
            "dependency": f"dependency:{p.get('service')}:{p.get('dep')}",
            "db_hog": f"db_hog:{p.get('db')}:{p.get('client')}",
            "saturation": f"saturation:{p.get('service')}"}.get(h["kind"], h["kind"])


def generate_hypotheses(incident: dict, deploys: list[dict], topology: dict | None) -> list[dict]:
    a = incident["primary_alert"]
    svc, typ = a["service"], a.get("type", "error_rate")
    pri = PRIORS.get(typ, PRIORS["error_rate"])
    deps_map = (topology or {}).get("dependencies", {})
    stores = (topology or {}).get("datastores", {})
    external = set((topology or {}).get("external", []))
    alert_services = {x["service"] for x in incident.get("alerts", [])}
    upstream = {s for s, ds in deps_map.items() if svc in ds}
    related = {svc} | set(deps_map.get(svc, [])) | upstream
    hs = []
    for d in deploys:
        if d["service"] not in related:
            continue
        prior = pri["deploy"] + (0.1 if d["minutes_ago"] <= 30 else 0) - (0.1 if d["service"] != svc else 0)
        hs.append({"kind": "deploy", "title": f"Deploy {d['service']} {d['version']} ({d['minutes_ago']}m ago) introduced a fault",
                   "params": {"service": d["service"], "version": d["version"], "previous_version": d["previous_version"],
                              "minutes_ago": d["minutes_ago"]}, "prior": prior})
    if stores.get(svc) == "postgres" or typ == "db_connections":
        hs.append({"kind": "db_hog", "title": f"A client is hogging {svc} connections", "params": {"db": svc},
                   "prior": pri["db_hog"]})
    for dep in deps_map.get(svc, []):
        prior = pri["dependency"]
        if (typ == "cache_errors" and stores.get(dep) == "redis") or (typ == "payment_failures" and dep in external):
            prior += 0.25
        if dep in alert_services:
            prior += 0.15
        hs.append({"kind": "dependency", "title": f"Dependency {dep} is failing and breaking {svc}",
                   "params": {"service": svc, "dep": dep}, "prior": prior})
    if svc not in stores:
        hs.append({"kind": "saturation", "title": f"{svc} is saturated by excess load", "params": {"service": svc},
                   "prior": pri["saturation"]})
    hs.sort(key=lambda h: -h["prior"])
    out = []
    for i, h in enumerate(hs[:MAX_HYPOTHESES], 1):
        h.update({"id": f"H{i}", "status": "open", "score": None, "evidence": [], "prior": round(h["prior"], 2)})
        out.append(h)
    return out


def commander_node(state: dict) -> dict:
    tasks = copy.deepcopy(state.get("tasks") or [])
    hyps = copy.deepcopy(state.get("hypotheses") or [])
    seq = state.get("seq", 0)
    replans = list(state.get("replans") or [])
    constraints = list(state.get("constraints") or [])
    sources = list(state.get("sources") or [])
    conflicts = list(state.get("conflicts") or [])
    rem = copy.deepcopy(state.get("remediation") or {})
    actions = list(state.get("actions") or [])
    status_updates = list(state.get("status_updates") or [])
    incident = copy.deepcopy(state.get("incident") or {})
    root = state.get("root_cause")
    resolved = state.get("resolved", False)
    postmortem = state.get("postmortem", "")
    tickets = list(state.get("tickets") or [])
    proposals = list(state.get("proposals") or [])
    critic = dict(state.get("critic") or {})
    pm_files = dict(state.get("postmortem_files") or {})
    phase = state.get("phase", "investigating")
    tr = Tracer("commander")
    messages: list[dict] = []
    halted = False

    def add(agent, kind, args=None, deps=None, priority=5, label=""):
        nonlocal seq
        t, seq = S.new_task(tasks, seq, agent, kind, args, deps, priority, label)
        return t

    def replan(reason: str, detail: str):
        nonlocal halted
        if "no_replan" in config.ablations():  # ablation: no recovery; the first surprise ends automation
            halted = True
            tr.decision(f"NO-REPLAN ablation: halting on {reason}: {detail}")
            messages.append(msg("commander", f"⛔ {reason}: {detail}. Replanning disabled; escalating to a human."))
            return
        replans.append({"n": len(replans) + 1, "reason": reason, "detail": detail, "plan_version": len(replans) + 2})
        tr.replan(reason, detail)
        messages.append(msg("commander", f"🔁 **Replan v{len(replans) + 1}** — `{reason}`: {detail}"))

    max_par = config.max_parallel()
    par_hyps = min(2, max_par)  # hypotheses tested concurrently

    def test_next() -> bool:
        """Top up concurrent hypothesis tests. True if something is (or already was) in flight / a cause is found."""
        if root is not None:
            return True
        testing = sum(1 for h in hyps if h["status"] == "testing")
        queued = False
        while testing < par_hyps:
            nxt = next((h for h in hyps if h["status"] == "open"), None)
            if not nxt:
                break
            nxt["status"] = "testing"
            add("investigator", "test_hypothesis", {"hypothesis_id": nxt["id"]}, priority=3,
                label=f"test {nxt['id']}: {nxt['title']}")
            testing += 1
            queued = True
        return queued or testing > 0

    def schedule_remediate():
        nonlocal phase
        if sum(1 for t in tasks if t["kind"] == "remediate") >= MAX_REMEDIATION_ATTEMPTS:
            replan("verification_failed", f"{MAX_REMEDIATION_ATTEMPTS} remediation attempts used; escalating to a human")
            phase = "needs_human"
            return
        add("remediation", "remediate", {"hypothesis_id": rem.get("hypothesis_id")}, priority=2,
            label=f"remediate {rem.get('hypothesis_id')}")

    def apply_constraint_text(text: str, cancel_pending: bool = True):
        new = [c for c in parse_constraints(text) if c not in constraints]
        if not new:
            messages.append(msg("commander", f"Noted: \"{text}\" (no new operational constraint detected)."))
            return False
        constraints.extend(new)
        detail = f"new constraint(s) {new} from responder: \"{text}\"; blocked actions {sorted(blocked_actions(constraints))}"
        if cancel_pending:
            S.cancel_pending(tasks, lambda t: t["kind"] == "remediate")
        replan("requirement_changed", detail)
        return True

    # 1) unprocessed user messages (sent mid-run from the console)
    for text in state.get("inbox") or []:
        if apply_constraint_text(text) and rem.get("hypothesis_id") and not resolved:
            schedule_remediate()

    # 2) initial plan
    if not tasks:
        if not incident.get("primary_alert"):
            phase = "needs_human"
            messages.append(msg("commander", "No active alerts to investigate. Escalating to a human responder."))
        else:
            add("investigator", "context", priority=1, label="gather deploys + topology")
            add("knowledge", "context", priority=4, label="search KB for symptom")
            messages.append(msg("commander", "📋 **Plan v1** — gather context (deploys, topology, KB), build a hypothesis "
                                             "board, test hypotheses cheapest-first, then remediate with approval."))
    # 3) fold in the last agent result
    results = sorted(state.get("last_results") or [], key=lambda r: -((r.get("data") or {}).get("score") or 0))
    if len(results) > 1:
        tr.decision(f"merged {len(results)} parallel results: " + ", ".join(f"{r['task_id']}:{r['kind']}" for r in results))
    for lr in results:
        task = S.get(tasks, lr["task_id"])
        if task and task["status"] in ("running", "pending"):
            task["status"] = "done" if lr["status"] == "done" else "failed"
        data = lr.get("data") or {}
        kind = lr["kind"]
        if task and task["agent"] == "investigator" and kind == "context":
            incident["deploys"] = data.get("deploys", [])
            if lr["status"] != "done":
                replan("tool_failure", f"context tools failed ({[f['tool'] for f in lr['failed_tools']]}); "
                                       "building hypotheses from alerts and topology only")
            hyps = generate_hypotheses(incident, data.get("deploys", []), data.get("topology"))
            board = "; ".join(f"{h['id']} {h['title']} (prior {h['prior']})" for h in hyps)
            tr.decision(f"hypothesis board: {board}")
            messages.append(msg("commander", "🧠 **Hypothesis board** — " + board))
            test_next()
        elif task and task["agent"] == "knowledge" and kind == "context":
            sources += data.get("sources", [])
        elif kind == "test_hypothesis":
            h = next(x for x in hyps if x["id"] == data.get("hypothesis_id", task["args"]["hypothesis_id"]))
            verdict = data.get("verdict", "inconclusive")
            h["score"] = data.get("score")
            h["evidence"] = data.get("evidence", [])
            h["params"].update(data.get("params") or {})
            if h["kind"] == "db_hog" and h["params"].get("client"):
                h["title"] = f"{h['params']['client']} is hogging {h['params']['db']} connections"
            if h["kind"] == "saturation" and h["params"].get("client"):
                h["title"] = f"{h['params']['service']} saturated by traffic burst from {h['params']['client']}"
            if verdict == "supported" and root is not None:
                h["status"] = "supported"  # a better-scored sibling already won this round
            elif verdict == "supported":
                h["status"] = "supported"
                cancelled = S.cancel_pending(tasks, lambda t: t["kind"] == "test_hypothesis")
                for t in tasks:  # hypotheses whose queued test was cancelled go back to the board
                    if t["id"] in cancelled:
                        x = next((y for y in hyps if y["id"] == t["args"].get("hypothesis_id")), None)
                        if x and x["status"] == "testing":
                            x["status"] = "open"
                root = {"hypothesis_id": h["id"], "id": root_cause_id(h), "title": h["title"], "kind": h["kind"],
                        "params": h["params"], "evidence": h["evidence"], "score": h["score"], "confirmed": False}
                tr.decision(f"leading root cause: {root['id']} (score {h['score']})")
                add("knowledge", "remediation_lookup", {"hypothesis_id": h["id"]}, priority=2,
                    label=f"find remediation for {h['id']}")
            elif verdict == "refuted":
                h["status"] = "refuted"
                reason = next((e for e in h["evidence"] if "BEFORE" in e or "no " in e), "evidence does not support it")
                nxt = next((x for x in hyps if x["status"] in ("open", "testing")), None)
                win = next((x for x in hyps if root and x["id"] == root["hypothesis_id"]), None)
                if root is None:
                    replan("hypothesis_refuted", f"{h['id']} '{h['title']}' refuted ({reason})" +
                           (f"; next: {nxt['id']} '{nxt['title']}'" if nxt else "; no hypotheses left"))
                elif win and h["prior"] > win["prior"]:  # the favourite was wrong; the parallel branch found the cause
                    replan("hypothesis_refuted", f"{h['id']} '{h['title']}' refuted ({reason}); parallel test of "
                                                 f"{win['id']} '{win['title']}' found the cause instead")
                else:
                    tr.decision(f"{h['id']} refuted in parallel with the winning hypothesis ({reason})")
                if not test_next():
                    phase = "needs_human"
            elif not lr.get("failed_tools") and not task["args"].get("fallback"):  # weak evidence, tools fine
                h["status"] = "inconclusive"
                tr.decision(f"{h['id']} inconclusive (score {h['score']}); testing next hypothesis")
                if not test_next():
                    best = max((x for x in hyps if x["status"] == "inconclusive"), key=lambda x: x["score"] or 0)
                    best["status"] = "supported"
                    root = {"hypothesis_id": best["id"], "id": root_cause_id(best), "title": best["title"],
                            "kind": best["kind"], "params": best["params"], "evidence": best["evidence"],
                            "score": best["score"], "confirmed": False}
                    add("knowledge", "remediation_lookup", {"hypothesis_id": best["id"]}, priority=2,
                        label=f"find remediation for {best['id']}")
            else:  # inconclusive because tools failed
                if not task["args"].get("fallback"):
                    h["status"] = "testing"
                    failed = sorted({f["tool"] for f in lr.get("failed_tools", [])})
                    replan("tool_failure", f"{failed} failed after retries while testing {h['id']}; "
                                           "re-testing with fallback evidence (metrics + sandboxed analysis)")
                    add("investigator", "test_hypothesis", {"hypothesis_id": h["id"], "fallback": True}, priority=3,
                        label=f"re-test {h['id']} (fallback evidence)")
                else:
                    h["status"] = "inconclusive"
                    replan("tool_failure", f"{h['id']} inconclusive even with fallback evidence; moving on")
                    if not test_next():
                        phase = "needs_human"
        elif kind == "remediation_lookup":
            rem = {"hypothesis_id": task["args"]["hypothesis_id"], "candidates": data.get("candidates", []), "tried": [],
                   "avoid": data.get("avoid", []),
                   "hypothesis_title": next(x["title"] for x in hyps if x["id"] == task["args"]["hypothesis_id"])}
            sources += data.get("sources", [])
            conflicts += data.get("conflicts", [])
            schedule_remediate()
        elif kind == "remediate":
            outcome = data.get("outcome")
            key = data.get("key")
            if data.get("action"):
                actions.append(data["action"])
            h = next((x for x in hyps if x["id"] == rem.get("hypothesis_id")), None)
            if outcome == "resolved":
                resolved = True
                if h:
                    h["status"] = "confirmed"
                if root:
                    root = {**root, "confirmed": True}
                phase = "resolved"
                add("scribe", "status_update", priority=1, label="status update (approval)")
                t_su = tasks[-1]["id"]
                add("scribe", "postmortem", deps=[t_su], priority=1, label="draft postmortem")
            elif outcome == "requirement_changed":
                if not apply_constraint_text(data.get("text", ""), cancel_pending=False):
                    rem.setdefault("tried", []).append(key)  # instruction wasn't a constraint: treat as a no-go
                    replan("approval_rejected", f"{key} not approved (\"{data.get('text')}\")")
                schedule_remediate()
            elif outcome in ("rejected", "action_failed", "verification_failed", "worsened"):
                rem.setdefault("tried", []).append(key)
                reason = {"rejected": "approval_rejected", "action_failed": "tool_failure",
                          "verification_failed": "verification_failed", "worsened": "verification_failed"}[outcome]
                detail = {"rejected": f"human rejected {key}" + (f" ({data.get('note')})" if data.get("note") else ""),
                          "action_failed": f"{key} failed: {data.get('error')}",
                          "verification_failed": f"{key} executed but {(data.get('action') or {}).get('verification')}",
                          "worsened": f"{key} made things WORSE: {(data.get('action') or {}).get('verification')}"}[outcome]
                nxt = pick(rem, constraints)
                if nxt or outcome in ("rejected", "action_failed"):
                    replan(reason, detail + (f"; next option: {nxt['key']} [{nxt['doc_id']}]" if nxt else "; asking human"))
                    schedule_remediate()
                else:
                    if h:
                        h["status"] = "refuted"
                    replan(reason, detail + f"; no options left for {rem.get('hypothesis_id')}, hypothesis refuted")
                    root = None
                    if not test_next():
                        phase = "needs_human"
            elif outcome == "escalated":
                phase = "needs_human"
            elif outcome == "suggested":
                proposals.append(data["proposal"])
                phase = "suggested"
                resolved = False
                tr.decision("suggest-only autonomy: proposal recorded, no changes made; stopping")
                messages.append(msg("commander", "🛑 **Suggest-only mode** — stopping with a proposal for a human to execute: "
                                                 f"`{data['proposal']['action']} {data['proposal']['target']}`."))
        elif kind == "status_update":
            if data.get("posted"):
                status_updates.append({"message": data.get("message")})
        elif kind == "postmortem":
            postmortem = data.get("markdown", "")
            tickets = data.get("tickets", [])
            pm_files = data.get("files", {})
            add("critic", "review", {"pass": 2 if task["args"].get("revise") else 1}, priority=1,
                label="Critic: check postmortem claims" + (" (pass 2)" if task["args"].get("revise") else ""))
        elif kind == "review":
            critic = {**data, "history": list(critic.get("history", [])) + [{"pass": data["pass"], "verdict": data["verdict"],
                                                                              "unsupported": data["unsupported"]}]}
            if data["verdict"] == "revise":
                claims = [f"{u['claim']} ({u['reason']})" for u in data["unsupported"]]
                replan("critic_revision", f"Critic found {len(claims)} unsupported claim(s) in the postmortem: "
                                          + "; ".join(claims[:3]) + "; sending back to the Scribe once")
                add("scribe", "postmortem", {"revise": claims}, priority=1, label="Scribe: revise postmortem per Critic")
            elif data["verdict"] == "flagged":
                postmortem += ("\n\n> ⚠️ **Critic: unverified claims remain after one revision** — "
                               + "; ".join(f"{u['claim']} ({u['reason']})" for u in data["unsupported"]) + "\n")
                tr.decision(f"CRITIC flagged {len(data['unsupported'])} claim(s) that remain unsupported after revision")
    # 4) deterministic scheduling
    for t in tasks:
        if t["status"] == "running":
            t["status"] = "pending"
    if halted:
        phase = "needs_human"
    batch = S.next_batch(tasks, max_par) if phase not in ("needs_human", "suggested") else []
    nxt = batch[0] if batch else None
    for t in batch:
        t["status"] = "running"
    if batch:
        tr.decision(("FAN-OUT x%d: " % len(batch) if len(batch) > 1 else "schedule ") +
                    ", ".join(f"{t['id']} -> {t['agent']}.{t['kind']}" for t in batch))
    elif phase not in ("needs_human", "suggested"):
        phase = "closed" if resolved else "needs_human"
        if phase == "needs_human":
            messages.append(msg("commander", "⚠️ No further automated steps. Escalating to a human responder."))
        else:
            messages.append(msg("commander", f"🏁 **Incident closed.** Root cause: `{(root or {}).get('id')}`. "
                                             f"Replans: {len(replans)}. Human decisions: {state.get('hitl_count', 0)}."))
    return {"tasks": tasks, "hypotheses": hyps, "seq": seq, "replans": replans, "constraints": constraints,
            "sources": sources, "conflicts": conflicts, "remediation": rem, "actions": actions,
            "status_updates": status_updates, "incident": incident, "root_cause": root, "resolved": resolved,
            "postmortem": postmortem, "tickets": tickets, "proposals": proposals, "critic": critic, "postmortem_files": pm_files, "phase": phase, "next_task": nxt["id"] if nxt else None,
            "next_tasks": [t["id"] for t in batch], "last_results": "RESET",
            "inbox": [], "trace": tr.events, "messages": messages}
