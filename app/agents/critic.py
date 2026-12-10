"""Critic: verifies the claims in the postmortem against recorded evidence, executed actions and retrieved citations.

Deterministic by design (the LLM writes, code verifies): the free-text parts of the postmortem (the Summary section,
which an LLM may write) are scanned for checkable claims:

  * version strings           -> must appear in the evidence corpus (alerts, deploys, hypothesis evidence, action results)
  * numbers / quantities      -> must match a number in the corpus (1% tolerance)
  * action verbs ("rolled back", "restarted", "scaled", ...) -> the matching action must actually have been executed
  * hyphenated/dotted identifiers (orders-db, payments.provider, ...) -> must appear in the corpus
  * [doc_id] citations        -> must be documents the Knowledge agent actually retrieved

Pass 1 with unsupported claims -> verdict "revise" (the Commander sends them back to the Scribe once).
Pass 2: still unsupported -> "flagged" (shown, never silently dropped); clean -> "approved_after_revision".
"""
from __future__ import annotations

import re

from app.graph.events import Tracer, msg

ACTION_CLAIMS = [
    (r"roll(?:ed|ing)?[- ]?back|reverted", {"rollback_deploy"}, "rollback"),
    (r"restart(?:ed|ing)?|rebooted|bounced", {"restart_service"}, "restart"),
    (r"scaled|scale[- ]out|scaled out", {"scale_service"}, "scaling"),
    (r"failed over|fail(?:ed)? ?over to|promoted", {"failover_redis", "failover_gateway", "set_feature_flag"}, "failover"),
    (r"paused|suspended the job", {"pause_job"}, "job pause"),
    (r"rate[- ]limit(?:ed|ing)? (?:was )?(?:applied|enabled)|enabled (?:a |the )?rate[- ]limit", {"enable_rate_limit"}, "rate limit"),
    (r"feature[- ]flag (?:was )?(?:set|disabled|enabled|flipped)|(?:set|disabled|flipped) the (?:feature )?flag", {"set_feature_flag"}, "flag change"),
    (r"cleared the cache|flushed the cache|cache (?:was )?flushed", {"clear_cache"}, "cache clear"),
]
NEGATION = re.compile(r"\b(not|never|avoid\w*|don'?t|didn'?t|without|no|instead of|rather than|should(?:n'?t)?|would|could)\b[^.]{0,40}$")
NEG_AFTER = re.compile(r"^[^.]{0,25}\b(would|could|should|won'?t|wouldn'?t|couldn'?t|not|never|avoided|worse|ill-advised)\b")
VERSION = re.compile(r"\bv\d+(?:\.\d+){1,3}\b")
IDENT = re.compile(r"\b[a-z][a-z0-9]*(?:[-.][a-z0-9_]+)+\b")
CITE = re.compile(r"\[((?:rb|pm|slo|arch|pub)-[\w\-]+)\]")
STRIP = [re.compile(p) for p in (r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?Z?)?\b", r"\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:UTC|Z)?",
                                 r"\bv\d+(?:\.\d+){1,3}\b", r"\b[A-Z]{1,4}-\d+\b", r"\bSEV\s?\d\b", r"\bPM-\d{4}-\d+\b",
                                 r"\[[^\]]*\]", r"`[^`]*`")]
NUMBER = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w])\s*(%|ms|seconds?|minutes?|mins?|hours?|x|customers?|users?|orders?|requests?)?", re.I)


def corpus(state: dict) -> tuple[str, list[float]]:
    inc = state.get("incident") or {}
    parts: list[str] = [str(state.get("report", "")), str(inc.get("title", ""))]
    for a in inc.get("alerts") or []:
        parts += [a.get("id", ""), a.get("summary", ""), str(a.get("threshold", "")), a.get("started_at", "")]
    for d in inc.get("deploys") or []:
        parts += [f"{d.get('service')} {d.get('version')} {d.get('previous_version')} {d.get('change')} {d.get('minutes_ago')}m"]
    for h in state.get("hypotheses") or []:
        parts += [h.get("title", ""), *map(str, h.get("evidence") or []), str(h.get("score", ""))]
    rc = state.get("root_cause") or {}
    parts += [rc.get("id", ""), rc.get("title", ""), *map(str, rc.get("evidence") or [])]
    for a in state.get("actions") or []:
        parts += [a.get("action", ""), a.get("target", ""), str(a.get("params", "")), str(a.get("verification", "")), str(a.get("at", ""))]
    for s in state.get("sources") or []:
        parts += [s.get("doc_id", ""), s.get("title", "")]
    # counters the Scribe legitimately reports about the response itself
    parts += [f"{len(state.get('hypotheses') or [])} hypotheses", f"{len([r for r in state.get('replans') or [] if r['reason'] != 'critic_revision'])} replans",
              f"{state.get('hitl_count', 0)} human decisions", f"{state.get('steps', 0)} steps"]
    text = "\n".join(parts).lower()
    nums = []
    for m in re.finditer(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)", text):
        try:
            nums.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return text, nums


def _summary_section(md: str) -> str:
    m = re.search(r"^## Summary\s*\n(.*?)(?=^## )", md, re.S | re.M)
    return m.group(1).strip() if m else ""


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def extract_and_check(summary: str, state: dict) -> tuple[list[dict], int]:
    text, nums = corpus(state)
    executed = {a["action"] for a in state.get("actions") or [] if a.get("ok", True)}
    retrieved = {s["doc_id"] for s in state.get("sources") or []}
    bad: list[dict] = []
    checked = 0

    def flag(kind: str, claim: str, why: str, sent: str):
        bad.append({"type": kind, "claim": claim, "reason": why, "sentence": sent[:200]})

    for sent in _sentences(summary):
        low = sent.lower()
        for v in set(VERSION.findall(sent)):
            checked += 1
            if v.lower() not in text:
                flag("version", v, "version string appears nowhere in the recorded evidence", sent)
        for ident in set(IDENT.findall(low)):
            if re.fullmatch(r"\d[\d.\-]*", ident) or ident.startswith("v") and VERSION.fullmatch(ident):
                continue
            checked += 1
            if ident not in text:
                flag("identifier", ident, "name appears nowhere in the recorded evidence", sent)
        for c in set(CITE.findall(sent)):
            checked += 1
            if c not in retrieved:
                flag("citation", f"[{c}]", "cited document was never retrieved by the Knowledge agent", sent)
        for pat, needed, label in ACTION_CLAIMS:
            m = re.search(pat, low)
            if not m:
                continue
            if NEGATION.search(low[: m.start()]) or NEG_AFTER.search(low[m.end():]):
                continue  # "did not restart", "avoid restarting", "should roll back": not a claim that it happened
            checked += 1
            if not (needed & executed):
                flag("action", label, f"claims a {label} but none of {sorted(needed)} was executed (executed: {sorted(executed) or 'nothing'})", sent)
        scrubbed = sent
        for rx in STRIP:
            scrubbed = rx.sub(" ", scrubbed)
        for m in NUMBER.finditer(scrubbed):
            try:
                n = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            checked += 1
            if not any(abs(n - x) <= max(abs(x) * 0.01, 0.051) for x in nums):
                flag("number", m.group(0).strip(), "number/quantity is not backed by any recorded evidence", sent)
    return bad, checked


def review(state: dict, passno: int) -> dict:
    md = state.get("postmortem", "")
    bad, checked = extract_and_check(_summary_section(md), state)
    rc = state.get("root_cause") or {}
    if rc.get("id") and f"`{rc['id']}`" not in md:
        bad.append({"type": "root_cause", "claim": rc["id"], "reason": "postmortem root cause differs from the verified one", "sentence": ""})
    for c in sorted(set(CITE.findall(md))):
        if c not in {s["doc_id"] for s in state.get("sources") or []}:
            bad.append({"type": "citation", "claim": f"[{c}]", "reason": "cited in the postmortem but never retrieved", "sentence": ""})
    if not bad:
        verdict = "approved" if passno == 1 else "approved_after_revision"
    else:
        verdict = "revise" if passno == 1 else "flagged"
    return {"verdict": verdict, "pass": passno, "unsupported": bad, "claims_checked": checked}


def critic_node(state: dict) -> dict:
    task = next(t for t in state["tasks"] if t["id"] == state["next_task"])
    tr = Tracer("critic", task["id"])
    passno = int(task["args"].get("pass", 1))
    res = review(state, passno)
    n = len(res["unsupported"])
    tr.decision(f"CRITIC pass {passno}: verdict={res['verdict']}; {res['claims_checked']} claims checked, {n} unsupported"
                + ("".join(f"\n   - [{u['type']}] {u['claim']}: {u['reason']}" for u in res["unsupported"]) if n else ""))
    icon = {"approved": "✅", "approved_after_revision": "✅", "revise": "↩️", "flagged": "⚠️"}[res["verdict"]]
    text = (f"**Critic** — {icon} `{res['verdict']}` (pass {passno}): {res['claims_checked']} claims checked against evidence/citations"
            + (f"; **{n} unsupported**: " + "; ".join(f"{u['claim']} ({u['reason']})" for u in res["unsupported"][:4]) if n else "."))
    if res["verdict"] == "revise":
        text += " Sending back to the Scribe once."
    return {"last_results": [{"task_id": task["id"], "kind": "review", "status": "done", "data": res, "failed_tools": []}],
            "trace": tr.events, "messages": [msg("critic", text)], "steps": 1}
