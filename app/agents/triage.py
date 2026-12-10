"""Triage: structure the report, pull active alerts, and interrupt for missing information."""
from __future__ import annotations

import re

from langgraph.types import interrupt

from app import llm
from app.agents import prompts
from app.graph.events import Tracer, msg

SERVICES = ["checkout", "payments", "cart-redis", "cart", "inventory", "search", "orders-db", "report-exporter", "web"]
SYMPTOMS = {
    "errors": ["error", "5xx", "500", "failing", "fail", "broken", "exception", "crash"],
    "latency": ["slow", "latency", "timeout", "timing out", "lag"],
    "payments": ["pay", "payment", "card", "charge"],
    "cache": ["cache", "redis"],
    "database": ["database", " db", "connection", "pool"],
}
ALIASES = {"payment": "payments", "orders db": "orders-db", "database": "orders-db", "redis": "cart-redis",
           "product page": "inventory", "add to cart": "cart", "adding to cart": "cart"}
SEV_ORDER = {"critical": 0, "high": 1, "warning": 2, "low": 3}


def rule_extract(text: str) -> dict:
    t = " " + text.lower() + " "
    service = next((s for s in SERVICES if re.search(rf"\b{re.escape(s)}\b", t)), None)
    if not service:
        service = next((v for k, v in ALIASES.items() if k in t), None)
    symptom = next((k for k, kws in SYMPTOMS.items() if any(w in t for w in kws)), None)
    sev = re.search(r"sev\s*([123])", t)
    return {"service": service, "symptom": symptom, "severity": f"SEV{sev.group(1)}" if sev else None}


def extract(text: str, tr: Tracer) -> dict:
    fb = rule_extract(text)
    data, meta = llm.complete_json(prompts.TRIAGE, text, fb)
    tr.llm("triage field extraction", meta)
    out = dict(fb)
    for k in ("service", "symptom", "severity"):
        v = data.get(k) if isinstance(data, dict) else None
        if isinstance(v, str) and v.lower() not in ("null", "none", ""):
            if k == "service" and v not in SERVICES:
                continue
            out[k] = v
    return out


def infer_affected(alerts: list[dict], graph: dict | None) -> tuple[list[str], str | None]:
    """Affected = alerting services + everything upstream of them. Origin = the alerting service whose own
    dependencies are not alerting (the deepest alerting node), ties broken by alert severity."""
    if not alerts or not graph:
        return sorted({a["service"] for a in alerts}), None
    deps, callers = graph["dependencies"], graph["callers"]
    alerting = {a["service"] for a in alerts}

    def up(s):
        seen, stack = set(), list(callers.get(s, []))
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack.extend(callers.get(n, []))
        return seen

    def down(s):
        seen, stack = set(), list(deps.get(s, []))
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack.extend(deps.get(n, []))
        return seen
    affected = set(alerting)
    for s in alerting:
        affected |= up(s)
    roots = [s for s in alerting if not (down(s) & alerting)]
    sev = {"critical": 0, "high": 1, "warning": 2}
    roots.sort(key=lambda s: min(sev.get(a["severity"], 9) for a in alerts if a["service"] == s))
    return sorted(affected), (roots[0] if roots else None)


def triage_node(state: dict) -> dict:
    tr = Tracer("triage")
    report = state.get("report", "")
    fields = extract(report, tr)
    messages = []
    hitl = state.get("hitl_count", 0)
    if not fields.get("service") and not fields.get("symptom"):
        tr.hitl("asked responder for missing info (no affected service or symptom in report)")
        answer = interrupt({"type": "question", "agent": "triage",
                            "question": "I couldn't tell what's affected. Which user-facing flow or service is impacted, "
                                        "what are users seeing (errors, slowness, failed payments), and since when?"})
        hitl += 1
        answer = answer.get("text", "") if isinstance(answer, dict) else str(answer)
        messages.append({"role": "user", "content": answer})
        report = f"{report}\nClarification: {answer}"
        fields = extract(report, tr)
    res = tr.tool("get_active_alerts")
    alerts = res["data"] if res["ok"] else []
    primary = None
    if alerts:
        ranked = sorted(alerts, key=lambda a: (SEV_ORDER.get(a.get("severity"), 9),
                                               0 if a["service"] == fields.get("service") else 1))
        primary = ranked[0]
    g = tr.tool("get_service_graph")
    graph = g["data"] if g["ok"] else None
    affected, origin = infer_affected(alerts, graph)
    if not fields.get("service") and origin:
        fields["service"] = origin
        tr.decision(f"service not stated in report; inferred origin '{origin}' from alerts + dependency graph")
    severity = fields.get("severity") or ("SEV2" if primary and primary.get("severity") == "critical" else "SEV3")
    incident = {"service": fields.get("service") or (primary or {}).get("service"), "symptom": fields.get("symptom"),
                "severity": severity, "primary_alert": primary, "alerts": alerts,
                "affected_services": affected, "suspected_origin": origin,
                "title": (primary or {}).get("summary") or report[:80]}
    if affected:
        tr.decision(f"affected services (alerting + callers in blast radius): {affected}; suspected origin: {origin}")
    tr.decision(f"triaged: service={incident['service']} symptom={incident['symptom']} severity={severity}; "
                f"{len(alerts)} active alert(s); primary={primary['id'] if primary else None}")
    alert_txt = ", ".join(f"{a['id']} {a['summary']} [{a['severity']}]" for a in alerts) or "none"
    messages.append(msg("triage", f"**Triage** — {severity}. Affected: `{incident['service']}` ({incident['symptom'] or 'unspecified'}). "
                                  f"Active alerts: {alert_txt}."
                                  + (f" Blast radius via service graph: {', '.join(f'`{s}`' for s in affected)}"
                                     f"{'; likely origin `' + origin + '`' if origin else ''}." if affected else "")))
    return {"report": report, "incident": incident, "hitl_count": hitl, "trace": tr.events, "messages": messages,
            "phase": "investigating", "steps": 1}
