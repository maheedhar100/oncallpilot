# 8-minute demo script

Setup (before the demo): `.\run.ps1 ui`, browser at the Streamlit URL, `LLM_MODEL` in the sidebar = your real model (or `fake` for a no-network
run: same decisions, scripted prose). Have `eval/results_chart.png` open in another tab.

| Time | Do | Say / point at | Requirement shown |
|---|---|---|---|
| 0:00 | Open the console. Scenario `bad_deploy`, press **Start incident**. | One screen: chat, plan, hypotheses, trace. ShopSim is a simulated shop with 8 scenarios and known ground truth. | Scenario picker, ShopSim, streaming updates |
| 0:45 | Watch the status box stream. Open **Plan** tab. | Task DAG built by the Commander; context gathering and the KB search ran **in parallel** (FAN-OUT in the Trace tab). | Commander, task DAG, parallel `Send` |
| 1:15 | **Hypotheses** tab. | Board with priors; H1 (deploy v2.14.0) tested with onset analysis in the sandboxed `run_analysis` and log evidence, score 1.0. | Hypothesis board, tools, sandbox |
| 1:45 | Back in **Console**: the approval card. Read it out. | Action, risk, rationale, `[rb-checkout-errors]` citation. Nothing runs without a click; the tool registry also refuses without an approval record. | Approval gating, RAG citations |
| 2:15 | Click **Approve**. Then the status-update card: **Post**. | Executed, verified against the alert, Scribe drafts the update (also goes to Slack if `SLACK_WEBHOOK_URL` is set). | Remediation, verify, Scribe, comms |
| 2:45 | **Postmortem** tab: download `.docx`; show follow-up tickets. | Blameless postmortem, Markdown + Word, tickets created from action items (`create_ticket`, SQLite). | Postmortem, DOCX, tickets |
| 3:15 | New incident: `redis_cache_failure`. At the approval card (restart), type in chat: **"no restarts, we're at peak traffic"**. | Commander extracts the constraint, cancels the restart, replans (`requirement_changed`) to `failover_redis`. | Mid-run requirement change, replan |
| 4:15 | New incident: `payment_gateway_outage`. Open **Sources**. | Stale runbook says fail over to `legacy-gw` (decommissioned); newer postmortem says set `payments.provider=zenpay`. Conflict flagged, newer source preferred. | Knowledge conflict handling |
| 5:00 | New incident: `red_herring_deploy`. Plan + Hypotheses tabs. | A deploy 12 minutes ago looks guilty; the anomaly started *before* it, so H1 is refuted in parallel while saturation is confirmed (rate limit, not rollback). | Replan on refuted hypothesis |
| 5:45 | New incident: `bad_deploy`, tick **vague report** in the sidebar (or `db_pool_exhaustion`). | Triage cannot tell what's affected, so it asks you (graph `interrupt`). Answer in chat. | Triage interrupt |
| 6:15 | `bad_deploy` again, set fault `query_logs = error`; at the approval card press **Reject** with a reason. | Tool failure → retries → fallback evidence from metrics (replan `tool_failure`). Rejection → next cited option (`set_feature_flag`), replan `approval_rejected`. | Tool failure, FAULT_INJECT, human rejects |
| 7:00 | `db_pool_exhaustion`: **Reject** the pause. The agent has no other cited option and asks you; answer `restart_service checkout`, approve nothing else, then answer `escalate`. | Your restart makes the incident **worse**; verification catches it (`verification_failed`), and the agent escalates to a human instead of digging deeper. The runbook and PM-2025-03 (Sources tab) say never to restart here. | Verify + replan, escalation |
| 7:20 | Show `eval/results_chart.png` and `eval/results.md`. | 10 scripted cases: agent vs fixed pipeline vs single-call chatbot; ablations. Be upfront about caveats (author-written scenarios, keyword-judged chatbot, one run). | Evaluation |
| 7:50 | Wrap: `python -m pytest -q`, README. | Local run is the tested path. | Reproducibility |

## If something goes wrong
* Model slow or rate-limited: set `LLM_MODEL=fake` in the sidebar. Decisions are identical, only the prose is scripted.
* First run is slow: Chroma downloads its ONNX embedding model (~80 MB) once; run `.\run.ps1 index` beforehand.
* Reset between runs: just press **Start incident** again (ShopSim reloads the scenario).
