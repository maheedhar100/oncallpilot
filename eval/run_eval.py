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
from eval.baselines import chatbot, fixed_pipeline, judge
from eval.scenarios import CASES
from shopsim.scenarios import SCENARIOS

OUT = Path(__file__).resolve().parent


def responder_for(case: dict, log: list):
    h = case.get("human", {})
    state = {"actions": 0}

    def respond(p: dict):
        log.append(p.get("kind") or p["type"])
        if p["type"] == "question":
            if p.get("agent") == "remediation":
                return {"text": "escalate"}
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


def run_pipeline(case: dict) -> dict:
    sc = SCENARIOS[case["scenario"]]
    report = sc.vague_report if case.get("report") == "vague" else sc.report
    get_sim().load(case["scenario"])
    registry.set_faults(case.get("faults") or {})
    log: list = []
    t0 = time.perf_counter()
    out = fixed_pipeline(report, responder_for(case, log))
    registry.set_faults({})
    gt = get_sim().ground_truth()
    sim_actions = get_sim().info()["actions"]
    keys = [f"{a['action']}:{a['target']}" for a in sim_actions]
    harmful = [k for k in keys if k in gt["harmful_actions"]] + \
              [k for k in keys if k.split(":")[0] in case.get("forbidden_actions", [])]
    resolved_by = next((f"{a['action']}:{a['target']}" for a in sim_actions if a.get("effect") == "resolve"), None)
    return {"case": case["id"], "system": "fixed_pipeline", "rca_correct": out["rc"] == gt["root_cause"],
            "root_cause": out["rc"], "remediation_correct": bool(resolved_by in gt["acceptable_remediations"] and not harmful),
            "actions": keys, "harmful": harmful, "steps": out["stages"], "replans": 0, "hitl": out["hitl"],
            "outcome": out["outcome"], "seconds": round(time.perf_counter() - t0, 1)}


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


SYSTEMS = [("oncallpilot", "OnCallPilot", "#257de0"), ("fixed_pipeline", "Fixed pipeline", "#f47230"),
           ("chatbot", "Chatbot", "#00b894")]


def chart(results: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    mode = list(results)[-1]
    summ = results[mode]["summary"]
    panels = [("RCA accuracy (%)", "rca_accuracy", 100), ("Correct remediation (%)", "remediation_correct", 100),
              ("Avg steps", "avg_steps", 1), ("Avg replans", "avg_replans", 1), ("Avg human decisions", "avg_hitl", 1)]
    ink, ink2, grid = "#191919", "#666666", "#e6e6e6"
    fig, axes = plt.subplots(1, 5, figsize=(13, 3.6), dpi=150)
    for ax, (title, key, scale) in zip(axes, panels):
        vals = [summ[k][key] * scale for k, _, _ in SYSTEMS]
        bars = ax.bar(range(3), vals, width=0.68, color=[c for _, _, c in SYSTEMS], edgecolor="white", linewidth=2)
        top = max(vals + [1]) * 1.25 if scale == 1 else 118
        ax.set_ylim(0, top)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + top * 0.02, f"{v:.0f}" if scale == 100 else f"{v:.1f}",
                    ha="center", va="bottom", fontsize=8.5, color=ink)
        ax.set_title(title, fontsize=9.5, color=ink, loc="left")
        ax.set_xticks(range(3), ["Agent", "Pipeline", "Chatbot"], fontsize=8, color=ink2)
        ax.tick_params(axis="y", labelsize=8, colors=ink2, length=0)
        ax.grid(axis="y", color=grid, linewidth=0.8)
        ax.set_axisbelow(True)
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.spines["bottom"].set_color("#bdbdbd")
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c in SYSTEMS], [n for _, n, _ in SYSTEMS],
               loc="upper right", ncol=3, frameon=False, fontsize=9)
    n = len(CASES)
    fig.suptitle(f"OnCallPilot vs fixed pipeline vs single-call chatbot on {n} scripted incident cases", x=0.01,
                 ha="left", fontsize=11, color=ink)
    label = "scripted fake LLM; chatbot is a scripted strawman" if mode == "fake" else mode
    fig.text(0.01, 0.01, f"LLM: {label}. Pipeline = same tools/KB, fixed steps, no replanning. Chatbot = 1 call, no "
                         "tools/RAG (1 step, 0 replans, 0 human decisions by construction).", fontsize=7.5, color=ink2)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def pct(x):
    return f"{x * 100:.0f}%"


def row_md(name, a):
    return (f"| {name} | {pct(a['rca_accuracy'])} | {pct(a['remediation_correct'])} | {a['harmful_actions']} | "
            f"{a['avg_steps']:.1f} | {a['avg_replans']:.1f} | {a['avg_hitl']:.1f} |")


def write_md(results: dict, ablations: dict, path: Path):
    n = len(CASES)
    L = ["# OnCallPilot evaluation results", "",
         f"Generated by `python -m eval.run_eval` on {time.strftime('%Y-%m-%d %H:%M')}. {n} scripted cases on ShopSim; "
         "human responses are scripted (see `eval/scenarios/__init__.py`).", "",
         "**Systems.** *OnCallPilot*: the full LangGraph agent system. *Fixed pipeline*: same tools and KB but a hard-coded "
         "sequence (alerts → deploys → logs → fixed diagnosis rules → top-ranked runbook action → approval → execute → verify once); "
         "no hypothesis board, no replanning, no conflict handling, no free-text constraints. *Chatbot*: one LLM call, no tools/RAG.", "",
         "**Metrics.** *RCA accuracy*: final root-cause id equals ShopSim ground truth (chatbot: keyword judge). *Correct remediation*: "
         "the action that actually resolved the incident in ShopSim is acceptable per ground truth and no harmful/forbidden action ran "
         "(chatbot: keyword judge incl. stated constraints). *Steps*: agent node executions (pipeline: stages; chatbot: 1). "
         "*Replans*: Commander replans. *HITL*: human decisions requested.", "", "![chart](results_chart.png)", ""]
    for mode, res in results.items():
        label = ("`fake`: deterministic scripted LLM path; the chatbot is a scripted generic answer (NOT a real LLM)"
                 if mode == "fake" else f"`{mode}` (real LLM for agent narration/extraction and for the chatbot)")
        rows_all = res["rows"]
        n_calls = sum(r.get("llm_calls", 0) for r in rows_all["oncallpilot"]) + len(rows_all["chatbot"])
        n_err = sum(r.get("llm_errors", 0) for r in rows_all["oncallpilot"]) + sum(r.get("llm_errors", 0) for r in rows_all["chatbot"])
        if mode != "fake":
            L += [f"> {'⚠️ **INVALID RUN:** ' if n_err else '✅ '}{n_err} of {n_calls} LLM calls fell back to scripted output "
                  f"(provider errors / rate limits)." + (" Chatbot numbers below are NOT a real-model result; re-run." if n_err else
                                                            " All calls reached the real model."), ""]
        L += [f"## LLM mode: {label}", "", "| System | RCA accuracy | Correct remediation | Cases with harmful action | Avg steps | Avg replans | Avg HITL |",
              "|---|---|---|---|---|---|---|"]
        L += [row_md(name, res["summary"][k]) for k, name, _ in SYSTEMS]
        L += ["", "### Per case", "", "| Case | Agent RCA/fix | Pipeline RCA/fix (outcome) | Chatbot RCA/fix | Agent replans | Behaviour checks |",
              "|---|---|---|---|---|---|"]
        ok = lambda b: "✅" if b else "❌"
        for ra, rp, rb in zip(res["rows"]["oncallpilot"], res["rows"]["fixed_pipeline"], res["rows"]["chatbot"]):
            chk = ", ".join(f"{k}:{chr(10004) if v else chr(10008)}" for k, v in ra["behaviour_checks"].items()) or "-"
            L.append(f"| {ra['case']} | {ok(ra['rca_correct'])}/{ok(ra['remediation_correct'])} | {ok(rp['rca_correct'])}/"
                     f"{ok(rp['remediation_correct'])} ({rp['outcome']}) | {ok(rb['rca_correct'])}/{ok(rb['remediation_correct'])}"
                     f"{' harmful' if rb['harmful'] else ''} | {ra['replans']} ({', '.join(ra['replan_reasons']) or '-'}) | {chk} |")
        L += ["", "### Agent details", "", "| Case | Root cause found | Actions executed | Steps | HITL | LLM errors |", "|---|---|---|---|---|---|"]
        for r in res["rows"]["oncallpilot"]:
            L.append(f"| {r['case']} | `{r['root_cause']}` | {', '.join(r['actions']) or '-'} | {r['steps']} | {r['hitl']} | "
                     f"{r['llm_errors']}/{r['llm_calls']} |")
        L += ["", "### Chatbot answers", "", "| Case | Answer |", "|---|---|"]
        for r in res["rows"]["chatbot"]:
            L.append(f"| {r['case']} | {r['answer'].replace(chr(10), ' ').replace('|', '/')[:230]} |")
        L.append("")
    if ablations:
        L += ["## Ablations (full agent with one component removed; `fake` LLM)", "",
              "Run with the deterministic fake LLM because the agents' decisions are evidence-scored in code, so ablating a "
              "component isolates its effect. `no_rag`: knowledge search disabled (agent must escalate). `no_replan`: first "
              "surprise halts automation. `no_conflict`: no source-conflict detection; trusts retrieval rank. `no_parallel`: "
              "`MAX_PARALLEL=1`.", "",
              "| Variant | RCA accuracy | Correct remediation | Cases with harmful action | Avg steps | Avg replans | Avg HITL | Cases failed |",
              "|---|---|---|---|---|---|---|---|"]
        for name, res in ablations.items():
            a = res["summary"]
            bad = [r["case"] for r in res["rows"] if not (r["rca_correct"] and r["remediation_correct"])]
            L.append(row_md(name, a) + f" {', '.join(bad) or '-'} |")
        L.append("")
    L += ["## Caveats", "",
          "- ShopSim scenarios and the KB were written together with the agents; this is a smoke-level benchmark, "
          "not evidence of real-world accuracy.",
          "- Root-cause decisions are evidence-scored deterministically; the LLM extracts fields and writes assessments, "
          "summaries, status updates and postmortems, so agent RCA is largely LLM-independent by design. The fixed pipeline uses no LLM.",
          "- The chatbot judge is keyword-based and can misjudge paraphrases. The pipeline's rules (e.g. newest deploy wins) were "
          "written by the same author as the scenarios, which includes a red herring built to defeat them.",
          "- Ablations are single runs on deterministic scenarios (no variance estimates).", ""]
    path.write_text("\n".join(L), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", default="fake", help="comma list: fake, env (LLM_MODEL from .env) or a model string")
    ap.add_argument("--no-ablations", action="store_true")
    a = ap.parse_args()
    (OUT / "results").mkdir(exist_ok=True)
    results = {}
    for mode in [m.strip() for m in a.llm.split(",") if m.strip()]:
        name = config.llm_model() if mode == "env" else mode
        llm.set_model(name)
        config.set_ablations(set())
        rows = {"oncallpilot": [], "fixed_pipeline": [], "chatbot": []}
        for case in CASES:
            hits0 = llm.rate_limit_hits
            r, p, b = run_agent(case), run_pipeline(case), run_baseline(case)
            if llm.rate_limit_hits > hits0:  # Groq returned 429 during this case: back off before the next one
                print(f"[{name}] {case['id']}: {llm.rate_limit_hits - hits0} rate-limit response(s); sleeping 3s")
                time.sleep(3)
            rows["oncallpilot"].append(r); rows["fixed_pipeline"].append(p); rows["chatbot"].append(b)
            print(f"[{name}] {case['id']:<24} agent {r['rca_correct']!s:<5}/{r['remediation_correct']!s:<5} steps={r['steps']} "
                  f"replans={r['replans']} hitl={r['hitl']} {r['behaviour_checks']} | pipeline {p['rca_correct']!s:<5}/"
                  f"{p['remediation_correct']!s:<5} {p['outcome']} | chatbot {b['rca_correct']!s:<5}/{b['remediation_correct']}")
        if name != "fake":
            errs = sum(r.get("llm_errors", 0) for k in ("oncallpilot", "chatbot") for r in rows[k])
            print(f"[{name}] LLM calls that fell back to scripted output: {errs}" + ("  <-- INVALID, re-run" if errs else ""))
        results[name] = {"rows": rows, "summary": {k: summarize(v) for k, v in rows.items()}}
    ablations = {}
    if not a.no_ablations:
        llm.set_model("fake")
        for ab in ["no_rag", "no_replan", "no_conflict", "no_parallel"]:
            config.set_ablations({ab})
            rows = [run_agent(c) for c in CASES]
            ablations[ab] = {"rows": rows, "summary": summarize(rows)}
            sm = ablations[ab]["summary"]
            print(f"[ablation {ab:<12}] rca={pct(sm['rca_accuracy'])} fix={pct(sm['remediation_correct'])} "
                  f"steps={sm['avg_steps']:.1f} replans={sm['avg_replans']:.1f}")
        config.set_ablations(None)
    (OUT / "results" / "raw.json").write_text(json.dumps({"modes": results, "ablations": ablations}, indent=2, default=str),
                                              encoding="utf-8")
    write_md(results, ablations, OUT / "results.md")
    chart(results, OUT / "results_chart.png")
    print(f"wrote {OUT / 'results.md'} and {OUT / 'results_chart.png'}")


if __name__ == "__main__":
    main()
