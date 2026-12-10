"""Headless run of one scenario. Auto-approves every approval unless --interactive.

python -m app.cli --scenario bad_deploy [--fault query_logs:error] [--interactive] [--llm fake]
"""
from __future__ import annotations

import argparse
import json

from app import llm
from app.graph.graph import IncidentSession
from app.tools.registry import parse_faults


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="bad_deploy")
    ap.add_argument("--report", default=None)
    ap.add_argument("--fault", default="", help="e.g. query_logs:error,query_metrics:flaky")
    ap.add_argument("--llm", default=None, help="override LLM_MODEL (e.g. fake)")
    ap.add_argument("--interactive", action="store_true")
    ap.add_argument("--autonomy", default=None, choices=["suggest_only", "approve_each", "auto_low_risk"])
    a = ap.parse_args()
    if a.llm:
        llm.set_model(a.llm)
    s = IncidentSession(a.scenario, a.report, faults=parse_faults(a.fault), autonomy_level=a.autonomy)
    print(f"== {s.incident_id} scenario={a.scenario} llm={llm.model_name()}")

    def responder(p: dict):
        print("\n>>> HUMAN INPUT NEEDED:", json.dumps({k: v for k, v in p.items() if k != "type"}, default=str))
        if not a.interactive:
            ans = {"decision": "approve"} if p["type"] == "approval" else {"text": "checkout is failing with errors since 15 min"}
            print("    (auto)", ans)
            return ans
        if p["type"] == "question":
            return {"text": input("answer> ")}
        r = input("approve / reject / or type an instruction> ").strip()
        return {"decision": r} if r in ("approve", "reject") else {"decision": "message", "text": r}

    def on_update(node, upd):
        for m in upd.get("messages", []) or []:
            if m.get("role") != "user":
                print(f"\n[{node}] {m['content']}")

    st = s.run(responder, on_update=on_update)
    print("\n== RESULT", json.dumps({"phase": st.get("phase"), "root_cause": (st.get("root_cause") or {}).get("id"),
                                     "resolved": st.get("resolved"), "replans": len(st.get("replans", [])),
                                     "hitl": st.get("hitl_count"), "steps": st.get("steps"),
                                     "actions": [x["key"] for x in st.get("actions", [])],
                                     "llm_calls": sum(1 for e in st.get("trace", []) if e["type"] == "llm"),
                                     "llm_fallbacks": sum(1 for e in st.get("trace", []) if e["type"] == "llm"
                                                          and e.get("llm") in ("error", "unparseable")),
                                     "critic": (st.get("critic") or {}).get("verdict")}))


if __name__ == "__main__":
    main()
