"""Evaluation: 7 scripted cases, OnCallPilot vs a single-call chatbot baseline.

python -m eval.run_eval                       # LLM_MODEL=fake (deterministic, no key needed)
python -m eval.run_eval --llm env             # use LLM_MODEL from .env (e.g. the Groq model)
python -m eval.run_eval --llm fake,env        # both; results.md gets a section per mode
Outputs eval/results.md, eval/results_chart.png, and raw JSON in eval/results/.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from app import config, llm
from app.graph.graph import IncidentSession
from app.tools import registry
from app.tools.simclient import get_sim
from eval.baselines import chatbot, judge
from eval.scenarios import CASES
from shopsim.scenarios import SCENARIOS

OUT = Path(__file__).resolve().parent


def responder_for(case: dict, log: list):
    h = case.get("human", {})
    state = {"actions": 0}

    def respond(p: dict):
        log.append(p.get("kind") or p["type"])
        if p["type"] == "question":
            return {"text": h.get("answer", "Checkout is failing since ~15 minutes.")}
        if p.get("kind") == "action":
            state["actions"] += 1
            if state["actions"] == 1 and "first_action" in h:
                return h["first_action"]
        return {"decision": "approve"}
    return respond


def run_agent(case: dict) -> dict:
    sc = SCENARIOS[case["scenario"]]
    report = sc.vague_report if case.get("report") == "vague" else sc.report
    log: list = []
    t0 = time.perf_counter()
    s = IncidentSession(case["scenario"], report, faults=case.get("faults"))
    st = s.run(responder_for(case, log))
    registry.set_faults({})
    gt = get_sim().ground_truth()
    sim_actions = get_sim().info()["actions"]
    keys = [f"{a['action']}:{a['target']}" for a in sim_actions]
    harmful = [k for k in keys if k in gt["harmful_actions"]] + \
              [k for k in keys if k.split(":")[0] in case.get("forbidden_actions", [])]
    resolved_by = next((f"{a['action']}:{a['target']}" for a in sim_actions if a.get("effect") == "resolve"), None)
    rc = (st.get("root_cause") or {}).get("id")
    reasons = [r["reason"] for r in st.get("replans", [])]
    checks = {"interrupt": case.get("expect_interrupt") in log if case.get("expect_interrupt") else None,
              "replan": case.get("expect_replan") in reasons if case.get("expect_replan") else None,
              "conflict": bool(st.get("conflicts")) if case.get("expect_conflict") else None}
    return {"case": case["id"], "system": "oncallpilot", "rca_correct": rc == gt["root_cause"], "root_cause": rc,
            "remediation_correct": bool(resolved_by in gt["acceptable_remediations"] and not harmful),
            "actions": keys, "harmful": harmful, "steps": st.get("steps", 0), "replans": len(reasons),
            "replan_reasons": reasons, "hitl": st.get("hitl_count", 0), "phase": st.get("phase"),
            "behaviour_checks": {k: v for k, v in checks.items() if v is not None},
            "llm_calls": sum(1 for e in st.get("trace", []) if e["type"] == "llm"),
            "llm_errors": sum(1 for e in st.get("trace", []) if e["type"] == "llm" and e.get("llm") in ("error", "unparseable")),
            "tool_calls": sum(1 for e in st.get("trace", []) if e["type"] == "tool"),
            "seconds": round(time.perf_counter() - t0, 1)}


def run_baseline(case: dict) -> dict:
    sc = SCENARIOS[case["scenario"]]
    report = sc.vague_report if case.get("report") == "vague" else sc.report
    get_sim().load(case["scenario"])
    alerts = get_sim().alerts()
    extra = " ".join(x for x in [case.get("baseline_context", ""),
                                 ("Clarification: " + case["human"]["answer"]) if "answer" in case.get("human", {}) else ""] if x)
    t0 = time.perf_counter()
    answer, meta = chatbot(report, alerts, extra)
    j = judge(answer, get_sim().ground_truth(), case.get("baseline_harmful_keywords"))
    return {"case": case["id"], "system": "chatbot", **j, "answer": answer, "steps": 1, "replans": 0, "hitl": 0,
            "llm": meta.get("llm"), "llm_errors": int(meta.get("llm") == "error"), "seconds": round(time.perf_counter() - t0, 1)}


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    return {"rca_accuracy": sum(r["rca_correct"] for r in rows) / n,
            "remediation_correct": sum(r["remediation_correct"] for r in rows) / n,
            "avg_steps": sum(r["steps"] for r in rows) / n, "avg_replans": sum(r["replans"] for r in rows) / n,
            "avg_hitl": sum(r["hitl"] for r in rows) / n, "harmful_actions": sum(len(r["harmful"]) > 0 for r in rows)}


def chart(results: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    mode = list(results)[-1]
    agent, base = results[mode]["summary"]["oncallpilot"], results[mode]["summary"]["chatbot"]
    panels = [("RCA accuracy (%)", "rca_accuracy", 100), ("Correct remediation (%)", "remediation_correct", 100),
              ("Avg agent steps", "avg_steps", 1), ("Avg replans", "avg_replans", 1), ("Avg human decisions", "avg_hitl", 1)]
    colors = {"OnCallPilot": "#257de0", "Chatbot baseline": "#f47230"}
    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"
    fig, axes = plt.subplots(1, 5, figsize=(12, 3.4), dpi=150)
    for ax, (title, key, scale) in zip(axes, panels):
        vals = [agent[key] * scale, base[key] * scale]
        bars = ax.bar([0, 1], vals, width=0.6, color=list(colors.values()), edgecolor="white", linewidth=2)
        top = max(vals + [1]) * 1.25 if scale == 1 else 115
        ax.set_ylim(0, top)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + top * 0.02, f"{v:.0f}" if scale == 100 else f"{v:.1f}",
                    ha="center", va="bottom", fontsize=9, color=ink)
        ax.set_title(title, fontsize=9.5, color=ink, loc="left")
        ax.set_xticks([0, 1], ["Agent", "Chatbot"], fontsize=8.5, color=ink2)
        ax.tick_params(axis="y", labelsize=8, colors=ink2, length=0)
        ax.grid(axis="y", color=grid, linewidth=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color("#bdbdbd")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in colors.values()]
    fig.legend(handles, colors.keys(), loc="upper right", ncol=2, frameon=False, fontsize=9)
    label = "scripted fake LLM + scripted chatbot" if mode == "fake" else mode
    fig.suptitle(f"OnCallPilot vs single-call chatbot on 7 scripted incident cases", x=0.01, ha="left",
                 fontsize=11, color=ink)
    fig.text(0.01, 0.01, f"LLM: {label}. Chatbot has no tools/RAG, so it takes 1 step, 0 replans, 0 human decisions "
                         "by construction.", fontsize=7.5, color=ink2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def pct(x):
    return f"{x * 100:.0f}%"


def write_md(results: dict, path: Path):
    L = ["# OnCallPilot evaluation results", "",
         f"Generated by `python -m eval.run_eval` on {time.strftime('%Y-%m-%d %H:%M')}. 7 scripted cases on ShopSim; "
         "human responses are scripted (see `eval/scenarios/__init__.py`).", "",
         "**Metrics.** *RCA accuracy*: the final root-cause id equals ShopSim ground truth (chatbot: keyword judge on "
         "its 'Root cause' line). *Correct remediation*: the action that actually resolved the incident in ShopSim is "
         "acceptable per ground truth, and no harmful or forbidden action was executed (chatbot: keyword judge on its "
         "'Action' line, including violations of stated constraints). *Steps*: agent node executions. *Replans*: "
         "Commander replans. *HITL*: human decisions requested (approvals + questions).", "",
         "![chart](results_chart.png)", ""]
    for mode, res in results.items():
        a, b = res["summary"]["oncallpilot"], res["summary"]["chatbot"]
        label = ("`fake`: deterministic scripted LLM path; chatbot = scripted generic answer (NOT a real LLM)"
                 if mode == "fake" else f"`{mode}` (real LLM for both agent narration/extraction and the chatbot)")
        L += [f"## LLM mode: {label}", "", "| System | RCA accuracy | Correct remediation | Harmful actions | Avg steps | Avg replans | Avg HITL |",
              "|---|---|---|---|---|---|---|",
              f"| OnCallPilot | {pct(a['rca_accuracy'])} | {pct(a['remediation_correct'])} | {a['harmful_actions']} | {a['avg_steps']:.1f} | {a['avg_replans']:.1f} | {a['avg_hitl']:.1f} |",
              f"| Chatbot baseline | {pct(b['rca_accuracy'])} | {pct(b['remediation_correct'])} | {b['harmful_actions']} | 1.0 | 0.0 | 0.0 |", "",
              "### Per case — OnCallPilot", "", "| Case | RCA | Remediation | Actions executed | Steps | Replans (reasons) | HITL | Behaviour checks | LLM errors |",
              "|---|---|---|---|---|---|---|---|---|"]
        for r in res["rows"]["oncallpilot"]:
            L.append(f"| {r['case']} | {'✅' if r['rca_correct'] else '❌'} `{r['root_cause']}` | {'✅' if r['remediation_correct'] else '❌'} | "
                     f"{', '.join(r['actions']) or '-'} | {r['steps']} | {r['replans']} ({', '.join(r['replan_reasons']) or '-'}) | {r['hitl']} | "
                     f"{', '.join(f'{k}:{chr(10004) if v else chr(10008)}' for k, v in r['behaviour_checks'].items()) or '-'} | {r['llm_errors']}/{r['llm_calls']} |")
        L += ["", "### Per case — chatbot baseline", "", "| Case | RCA | Remediation | Answer |", "|---|---|---|---|"]
        for r in res["rows"]["chatbot"]:
            ans = r["answer"].replace("\n", " ").replace("|", "/")[:220]
            L.append(f"| {r['case']} | {'✅' if r['rca_correct'] else '❌'} | {'✅' if r['remediation_correct'] else '❌'}"
                     f"{' (harmful: ' + ', '.join(r['harmful']) + ')' if r['harmful'] else ''} | {ans} |")
        L.append("")
    L += ["## Caveats", "",
          "- ShopSim scenarios and the KB were written together with the agents; 7 cases is a smoke-level benchmark, "
          "not evidence of real-world accuracy.",
          "- Root-cause decisions are evidence-scored deterministically; the LLM extracts fields, writes assessments, "
          "summaries, status updates and postmortems. So agent RCA is largely LLM-independent by design.",
          "- The chatbot judge is keyword-based and can misjudge paraphrases.", ""]
    path.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="fake", help="comma list: fake, env (LLM_MODEL from .env) or a model string")
    a = ap.parse_args()
    results = {}
    (OUT / "results").mkdir(exist_ok=True)
    for mode in [m.strip() for m in a.llm.split(",") if m.strip()]:
        name = config.llm_model() if mode == "env" else mode
        llm.set_model(name)
        rows = {"oncallpilot": [], "chatbot": []}
        for case in CASES:
            r = run_agent(case)
            rows["oncallpilot"].append(r)
            b = run_baseline(case)
            rows["chatbot"].append(b)
            print(f"[{name}] {case['id']:<24} agent rca={r['rca_correct']!s:<5} fix={r['remediation_correct']!s:<5} "
                  f"steps={r['steps']} replans={r['replans']} hitl={r['hitl']} checks={r['behaviour_checks']} | "
                  f"chatbot rca={b['rca_correct']!s:<5} fix={b['remediation_correct']}")
        results[name] = {"rows": rows, "summary": {k: summarize(v) for k, v in rows.items()}}
    (OUT / "results" / "raw.json").write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    write_md(results, OUT / "results.md")
    chart(results, OUT / "results_chart.png")
    print(f"wrote {OUT / 'results.md'} and {OUT / 'results_chart.png'}")


if __name__ == "__main__":
    main()
