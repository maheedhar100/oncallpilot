"""Export one scripted run as a readable markdown trace.

    python scripts/export_trace.py two_deploys conflicting_info constraint_no_restarts [--llm fake|env]

Writes docs/report_assets/traces/<case>.md: agent hand-offs, tool calls (argument summaries, attempts, latency),
Commander events and replans, human approvals (payload + response) and citations.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, llm  # noqa: E402
from app.graph.graph import IncidentSession  # noqa: E402
from app.tools import registry  # noqa: E402
from eval.run_eval import responder_for  # noqa: E402
from eval.scenarios import CASES  # noqa: E402
from shopsim.scenarios import SCENARIOS  # noqa: E402

OUT = ROOT / "docs" / "report_assets" / "traces"


def run_case(case: dict) -> tuple:
    sc = SCENARIOS[case["scenario"]]
    report = sc.vague_report if case.get("report") == "vague" else sc.report
    handoffs, approvals = [], []
    base = responder_for(case, [])

    def responder(p):
        ans = base(p)
        approvals.append((p, ans))
        return ans

    s = IncidentSession(case["scenario"], report, faults=case.get("faults"))

    def on_update(node, upd):
        handoffs.append((node, upd.get("next_tasks") or ([upd["next_task"]] if upd.get("next_task") else [])))

    st = s.run(responder, on_update=on_update)
    registry.set_faults({})
    return st, handoffs, approvals, s


def short(s: str, n: int = 160) -> str:
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[: n - 1] + "…"


def render(case: dict, st: dict, handoffs: list, approvals: list, sess: IncidentSession) -> str:
    inc = st.get("incident", {})
    L = [f"# Trace: `{case['id']}` — {case['desc']}", "",
         f"* Scenario: `{case['scenario']}`  ·  incident `{sess.incident_id}`  ·  LLM: `{llm.model_name()}`",
         f"* Report: “{sess.report}”",
         f"* Outcome: phase `{st.get('phase')}`, root cause `{(st.get('root_cause') or {}).get('id')}`, resolved={st.get('resolved')}, "
         f"actions {[a['key'] for a in st.get('actions', [])]}",
         f"* Counts: {st.get('steps')} agent steps, {len(st.get('replans', []))} replans, {st.get('hitl_count')} human decisions", ""]
    L += ["## 1. Agent hand-offs", "", "Each row is one graph node execution, in order. `→` lists the tasks the Commander scheduled next "
          "(several = parallel fan-out).", "", "| # | Node | Scheduled next |", "|---|---|---|"]
    tasks = {t["id"]: t for t in st.get("tasks", [])}
    for i, (node, nxt) in enumerate(handoffs, 1):
        nx = ", ".join(f"{t} ({tasks[t]['agent']}.{tasks[t]['kind']})" for t in nxt if t in tasks) or "-"
        L.append(f"| {i} | {node} | {nx} |")
    L += ["", "## 2. Tool calls", "", "| Agent | Task | Tool | Arguments / result | OK | Attempts | ms |", "|---|---|---|---|---|---|---|"]
    for e in st.get("trace", []):
        if e["type"] == "tool":
            L.append(f"| {e['agent']} | {e.get('task') or '-'} | `{e['tool']}` | {short(e['summary'].replace('|', '/'), 150)} | "
                     f"{'✅' if e['ok'] else '❌'} | {e['attempts']} | {e['latency_ms']} |")
    L += ["", "## 3. Events, decisions and replans", ""]
    for e in st.get("trace", []):
        if e["type"] in ("decision", "replan", "llm"):
            tag = {"decision": "decision", "replan": "**REPLAN**", "llm": "llm"}[e["type"]]
            L.append(f"* `{e['agent']}` {tag}: {short(e['summary'], 300)}")
    L += ["", "### Replans", ""] + ([f"{r['n']}. `{r['reason']}` — {r['detail']}" for r in st.get("replans", [])] or ["None."])
    L += ["", "## 4. Human approvals and questions", "", "| # | Type | Request | Human response |", "|---|---|---|---|"]
    for i, (p, ans) in enumerate(approvals, 1):
        if p["type"] == "question":
            req = p["question"]
        elif p.get("kind") == "action":
            req = f"approve `{p['action']} {p['target']} {p['params'] or ''}` (risk {p.get('risk')}; cites {p.get('citations')})"
        else:
            req = f"post status update: “{short(p.get('message', ''), 120)}”"
        L.append(f"| {i} | {p['type']}/{p.get('kind', '-')} | {short(req.replace('|', '/'), 220)} | `{ans}` |")
    L += ["", "## 5. Citations", ""]
    seen = set()
    for s_ in st.get("sources", []):
        if s_["doc_id"] in seen:
            continue
        seen.add(s_["doc_id"])
        L.append(f"* `[{s_['doc_id']}]` {s_['title']} — {s_['authority']}, last reviewed {s_.get('last_reviewed')}"
                 f"{' **(STALE)**' if s_.get('stale') else ''}, used for {s_['used_for']}"
                 + (f", {s_['source_url']}" if s_.get("source_url") else ""))
    for c in st.get("conflicts", []):
        L.append(f"* ⚠️ **Conflict:** {c['detail']} → preferred `[{c['preferred']}]` ({c['reason']})")
    cited = sorted(set(re.findall(r"\[((?:rb|pm|slo|arch|pub)-[\w\-]+)\]", "\n".join(m["content"] for m in st.get("messages", [])))))
    L += ["", f"Documents cited in agent messages: {', '.join(f'`[{c}]`' for c in cited) or 'none'}.", ""]
    L += ["## 6. Conversation", ""]
    for m in st.get("messages", []):
        who = m.get("agent") or m["role"]
        L.append(f"**{who}:** {m['content']}\n")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", nargs="+", help="eval case ids, e.g. two_deploys")
    ap.add_argument("--llm", default="env", help="fake | env (LLM_MODEL from .env) | any model string")
    a = ap.parse_args()
    llm.set_model(config.llm_model() if a.llm == "env" else a.llm)
    by_id = {c["id"]: c for c in CASES}
    OUT.mkdir(parents=True, exist_ok=True)
    for cid in a.cases:
        if cid not in by_id:
            sys.exit(f"unknown case '{cid}'. options: {sorted(by_id)}")
        st, handoffs, approvals, sess = run_case(by_id[cid])
        path = OUT / f"{cid}.md"
        path.write_text(render(by_id[cid], st, handoffs, approvals, sess), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}  ({st.get('phase')}, {len(st.get('replans', []))} replans)")


if __name__ == "__main__":
    main()
