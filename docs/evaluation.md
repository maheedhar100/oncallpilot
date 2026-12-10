# Evaluation

## Setup
`python -m eval.run_eval --llm fake,env` writes `eval/results.md`, `eval/results_chart.png` and `eval/results/raw.json`.
Ten scripted cases run through three systems on ShopSim, with scripted human responses (`eval/scenarios/__init__.py`):

* **OnCallPilot**: the full agent system.
* **Fixed pipeline**: same tools and KB, hard-coded steps (alerts, deploys, logs, fixed diagnosis rules, top-ranked runbook action, one approval, execute, verify once). No hypothesis board, replanning, conflict handling or free-text constraints.
* **Chatbot**: a single LLM call with no tools or RAG.

Cases: happy path, vague input, tool failure, conflicting info, mid-run "no restarts", human rejects the first fix, red herring,
older-deploy-is-culprit, legitimate flash-sale traffic, a different DB connection hog.

Metrics: *RCA accuracy* (final root-cause id equals ground truth; chatbot judged by keywords), *correct remediation* (the action that
actually resolved the incident in ShopSim is acceptable and nothing harmful or forbidden ran), steps, replans, human decisions.

## Results (last valid real-model run, `groq:openai/gpt-oss-120b`)
| System | RCA accuracy | Correct remediation | Cases with a harmful action | Avg steps | Avg replans | Avg HITL |
|---|---|---|---|---|---|---|
| OnCallPilot | 100% | 100% | 0 | 9.1 | 0.7 | 2.3 |
| Fixed pipeline | 80% | 60% | 2 | 7.8 | 0.0 | 1.0 |
| Chatbot | 50% | 50% | 4 | 1.0 | 0.0 | 0.0 |

![chart](../eval/results_chart.png)

This run was made before the Critic was added (it adds about one step per case; outcomes are unaffected). A later re-run was discarded because
Groq's daily token limit was exhausted and LLM calls fell back to scripted output; `eval/run_eval.py` now flags such runs as invalid.

## Ablations (full agent minus one component, deterministic `fake` LLM)
| Variant | RCA | Correct remediation |
|---|---|---|
| no_rag (knowledge search disabled) | 100% | 0% (the agent escalates) |
| no_replan (first surprise halts automation) | 90% | 50% |
| no_conflict (trust retrieval rank) | 100% | 100% |
| no_parallel (`MAX_PARALLEL=1`) | 100% | 100% |

`no_conflict` and `no_parallel` change nothing on these cases: the newer postmortem happens to rank first in retrieval, and fan-out only saves latency.

## Retrieval
`python -m eval.retrieval_eval` compares dense-only, BM25-only and RRF-hybrid retrieval on 20 labelled queries over 253 documents (239 public
postmortems act as distractors). No reranker, no torch. Hybrid: recall@5 1.00, MRR 0.975; BM25: 1.00 / 0.895; dense: 0.95 / 0.950.
Details per query: [eval/retrieval_results.md](../eval/retrieval_results.md). The queries were written before the first run and not edited.

## Real-model traces (`groq:openai/gpt-oss-20b`, 0 scripted fallbacks)
[vague_report](report_assets/traces/vague_report_20b.md), [conflicting_info](report_assets/traces/conflicting_info_20b.md),
[constraint_no_restarts](report_assets/traces/constraint_no_restarts_20b.md). Screenshots of the same flows (replayed with `LLM_MODEL=fake`,
so the prose is scripted) are in `docs/report_assets/screenshots/`. Older traces in `docs/report_assets/traces/` predate the Critic.

## Caveats
* The scenarios, KB and pipeline rules were written together with the agents: a smoke test, not evidence of real-world accuracy.
* The chatbot is judged by keywords; every number is a single run with no confidence interval.
* In `fake` mode the chatbot is a scripted strawman (0%), so only real-model numbers are a meaningful comparison.
* Agent root-cause decisions are evidence-scored in code; the LLM extracts fields and writes prose, so agent RCA is largely LLM-independent by design.
