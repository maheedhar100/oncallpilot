"""Investigator: gathers context and tests hypotheses with telemetry tools + sandboxed analysis."""
from __future__ import annotations

import re

from app import llm
from app.agents import prompts
from app.graph.events import Tracer, msg
from app.tools.analysis import ONSET_SNIPPET, RATIO_SNIPPET

SUPPORT_THRESHOLD = 0.7


def _onset(tr: Tracer, alert: dict) -> dict | None:
    m = tr.tool("query_metrics", {"service": alert["service"], "metric": alert["metric"], "window": 60})
    if not m["ok"]:
        return None
    data = {**m["data"], "threshold": alert.get("threshold"), "direction": alert.get("direction", "above")}
    a = tr.tool("run_analysis", {"code": ONSET_SNIPPET, "data": data})
    return a["data"]["result"] if a["ok"] else None


def _ratio(tr: Tracer, service: str, metric: str) -> dict | None:
    m = tr.tool("query_metrics", {"service": service, "metric": metric, "window": 30})
    if not m["ok"]:
        return None
    a = tr.tool("run_analysis", {"code": RATIO_SNIPPET, "data": m["data"]})
    return a["data"]["result"] if a["ok"] else None


def _error_lines(res: dict, needle: str | None = None) -> list[dict]:
    if not res["ok"]:
        return []
    out = [l for l in res["data"]["lines"] if l["level"] in ("ERROR", "WARN")]
    if needle:
        out = [l for l in out if needle.lower() in l["message"].lower()]
    return out


def gather_context(state: dict, task: dict, tr: Tracer) -> dict:
    inc = state["incident"]
    dep = tr.tool("get_deploy_history", {"since_minutes": 120})
    topo = tr.tool("get_topology")
    deploys = dep["data"] if dep["ok"] else []
    data = {"deploys": deploys, "topology": topo["data"] if topo["ok"] else None}
    tr.decision(f"context: {len(deploys)} deploy(s) in last 2h: " +
                (", ".join(f"{d['service']} {d['version']} ({d['minutes_ago']}m ago)" for d in deploys) or "none"))
    status = "done" if dep["ok"] and topo["ok"] else "failed"
    txt = (f"**Investigator** — context gathered: {len(deploys)} recent deploy(s)"
           + (": " + ", ".join(f"`{d['service']} {d['version']}` {d['minutes_ago']}m ago" for d in deploys) if deploys else "")
           + ("" if status == "done" else f". Tool failures: {[f['tool'] for f in tr.failed_tools]}"))
    return {"status": status, "data": data, "message": txt}


def test_hypothesis(state: dict, task: dict, tr: Tracer) -> dict:
    h = next(x for x in state["hypotheses"] if x["id"] == task["args"]["hypothesis_id"])
    alert = state["incident"]["primary_alert"]
    p = h["params"]
    fallback = task["args"].get("fallback", False)
    evidence: list[str] = []
    score = 0.0
    refute_reason = None
    new_params = {}
    if h["kind"] == "deploy":
        onset = _onset(tr, alert)
        if onset and onset.get("onset_t"):
            evidence.append(f"{alert['metric']} anomaly onset {onset['onset_t']} ({onset['minutes_before_now']}m ago); "
                            f"deploy {p['version']} {p['minutes_ago']}m ago")
            if onset["minutes_before_now"] > p["minutes_ago"] + 2:
                refute_reason = f"anomaly began {onset['minutes_before_now'] - p['minutes_ago']}m BEFORE the deploy"
                evidence.append(refute_reason)
            elif onset["minutes_before_now"] >= p["minutes_ago"] - 20:
                score += 0.5
                evidence.append("onset follows the deploy within 20m")
        if p["service"] == alert["service"]:
            score += 0.1
        if not refute_reason:
            if not fallback:
                logs = tr.tool("query_logs", {"service": p["service"], "query": p["version"]})
                errs = _error_lines(logs, p["version"])
                if logs["ok"]:
                    evidence.append(f"{len(errs)} ERROR/WARN log lines tagged version={p['version']}"
                                    + (f", e.g. \"{errs[0]['message'][:90]}\"" if errs else ""))
                    if len(errs) >= 2:
                        score += 0.4
            if fallback:
                r = _ratio(tr, p["service"], "error_rate")
                if r and r.get("ratio"):
                    evidence.append(f"[fallback: metrics instead of logs] {p['service']} error_rate {r['recent_avg']} vs baseline "
                                    f"{r['baseline']} ({r['ratio']}x)")
                    if r["ratio"] > 3:
                        score += 0.3
    elif h["kind"] == "dependency":
        dep = p["dep"]
        if not fallback:
            logs = tr.tool("query_logs", {"service": p["service"], "query": dep})
            errs = _error_lines(logs, dep.split("-")[0])
            if logs["ok"]:
                evidence.append(f"{len(errs)} ERROR/WARN lines in {p['service']} mentioning {dep}"
                                + (f", e.g. \"{errs[0]['message'][:90]}\"" if errs else ""))
                if len(errs) >= 3:
                    score += 0.6
                    r = _ratio(tr, p["service"], "error_rate")
                    if r and r.get("ratio") and r["ratio"] > 3:
                        score += 0.2
                        evidence.append(f"{p['service']} error_rate {r['ratio']}x baseline, consistent with upstream failure")
        if dep == "cart-redis":
            m = tr.tool("query_metrics", {"service": dep, "metric": "up", "window": 5})
            if m["ok"]:
                up = m["data"]["points"][-1]["v"]
                evidence.append(f"{dep} up={up}")
                if up < 1:
                    score += 0.4
        if dep in ("orders-db",):
            m = tr.tool("query_metrics", {"service": dep, "metric": "db_connections", "window": 5})
            if m["ok"]:
                v = m["data"]["points"][-1]["v"]
                evidence.append(f"{dep} active connections {v}/{m['data'].get('max')}")
                if v > 0.9 * m["data"].get("max", 200):
                    score += 0.3
        if fallback:
            r = _ratio(tr, p["service"], "error_rate")
            if r:
                evidence.append(f"[fallback] {p['service']} error_rate {r['ratio']}x baseline (not specific to {dep})")
        if not evidence:
            evidence.append("no evidence could be gathered")
        if score < 0.3 and not tr.failed_tools and not fallback:
            refute_reason = f"no errors referencing {dep}"
    elif h["kind"] == "db_hog":
        m = tr.tool("query_metrics", {"service": p["db"], "metric": "db_connections", "window": 5, "group_by": "client"})
        if m["ok"]:
            latest = {c: pts[-1]["v"] for c, pts in m["data"]["series"].items()}
            top = max(latest, key=latest.get)
            mx = m["data"]["max"]
            evidence.append("connections by client: " + ", ".join(f"{c}={v}" for c, v in sorted(latest.items(), key=lambda kv: -kv[1])))
            if latest[top] > 0.5 * mx:
                score += 0.8
                new_params["client"] = top
                evidence.append(f"{top} holds {latest[top]}/{mx} connections")
            else:
                refute_reason = "no single client dominates the pool"
        logs = tr.tool("query_logs", {"service": p["db"], "query": "idle transaction"})
        idle = [l for l in (logs["data"]["lines"] if logs["ok"] else []) if "idle in transaction" in l["message"]]
        if idle:
            score += 0.1
            evidence.append(f"pg_stat_activity: \"{idle[0]['message'][:90]}\"")
    elif h["kind"] == "saturation":
        svc = p["service"]
        cpu = _ratio(tr, svc, "cpu")
        rps = _ratio(tr, svc, "rps")
        if cpu:
            evidence.append(f"{svc} cpu {cpu['recent_avg']}% (baseline {cpu['baseline']}%)")
            if cpu["recent_avg"] > 85:
                score += 0.4
        if rps:
            evidence.append(f"{svc} rps {rps['recent_avg']} = {rps['ratio']}x baseline")
            if rps["ratio"] and rps["ratio"] > 3:
                score += 0.4
        if not fallback:
            logs = tr.tool("query_logs", {"service": svc, "query": "burst saturated"})
            lines = logs["data"]["lines"] if logs["ok"] else []
            burst = next((l for l in lines if "burst" in l["message"]), None)
            if burst:
                mm = re.search(r"client=(\S+)", burst["message"])
                if mm:
                    new_params["client"] = mm.group(1)
                evidence.append(f"log: \"{burst['message'][:100]}\"")
                score += 0.2
        if score < 0.3 and (cpu or rps):
            refute_reason = "no saturation signal"
    score = round(min(score, 1.0), 2)
    inconclusive = (bool(tr.failed_tools) or fallback) and score < SUPPORT_THRESHOLD and not refute_reason
    verdict = "refuted" if refute_reason or (score < 0.3 and not inconclusive) else (
        "supported" if score >= SUPPORT_THRESHOLD else "inconclusive")
    fb = f"Hypothesis '{h['title']}' is {verdict} (score {score}). " + "; ".join(evidence[:4]) + "."
    text, meta = llm.complete(prompts.INVESTIGATOR, f"Hypothesis: {h['title']}\nVerdict computed from evidence: {verdict} "
                              f"(score {score})\nEvidence:\n- " + "\n- ".join(evidence), fb)
    tr.llm("evidence assessment", meta)
    tr.decision(f"{h['id']} {h['title']}: {verdict} (score {score})")
    status = "failed" if verdict == "inconclusive" and tr.failed_tools else "done"
    return {"status": status, "data": {"hypothesis_id": h["id"], "verdict": verdict, "score": score, "evidence": evidence,
                                       "params": new_params, "assessment": text,
                                       "failed_tools": tr.failed_tools},
            "message": f"**Investigator** — {h['id']} *{h['title']}* → **{verdict}** (score {score}). {text}"}


def investigator_node(state: dict) -> dict:
    task = next(t for t in state["tasks"] if t["id"] == state["next_task"])
    tr = Tracer("investigator", task["id"])
    fn = {"context": gather_context, "test_hypothesis": test_hypothesis}[task["kind"]]
    out = fn(state, task, tr)
    return {"last_result": {"task_id": task["id"], "kind": task["kind"], "status": out["status"], "data": out["data"],
                            "failed_tools": tr.failed_tools},
            "trace": tr.events, "messages": [msg("investigator", out["message"])], "steps": state.get("steps", 0) + 1}
