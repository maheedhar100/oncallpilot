# Trace: `vague_report` — Vague report: Triage must ask, scripted human answers

* Scenario: `bad_deploy`  ·  incident `INC-F66778`  ·  LLM: `groq:openai/gpt-oss-20b`
* Report: “Customers are complaining, something seems off.”
* Outcome: phase `closed`, root cause `deploy:checkout:v2.14.0`, resolved=True, actions ['rollback_deploy:checkout']
* Counts: 10 agent steps, 0 replans, 3 human decisions

## 1. Agent hand-offs

Each row is one graph node execution, in order. `→` lists the tasks the Commander scheduled next (several = parallel fan-out).

| # | Node | Scheduled next |
|---|---|---|
| 1 | triage | - |
| 2 | commander | T1 (investigator.context), T2 (knowledge.context) |
| 3 | investigator | - |
| 4 | knowledge | - |
| 5 | commander | T3 (investigator.test_hypothesis), T4 (investigator.test_hypothesis) |
| 6 | investigator | - |
| 7 | investigator | - |
| 8 | commander | T5 (knowledge.remediation_lookup) |
| 9 | knowledge | - |
| 10 | commander | T6 (remediation.remediate) |
| 11 | remediation | - |
| 12 | commander | T7 (scribe.status_update) |
| 13 | scribe | - |
| 14 | commander | T8 (scribe.postmortem) |
| 15 | scribe | - |
| 16 | commander | T9 (critic.review) |
| 17 | critic | - |
| 18 | commander | - |

## 2. Tool calls

| Agent | Task | Tool | Arguments / result | OK | Attempts | ms |
|---|---|---|---|---|---|---|
| triage | - | `get_active_alerts` | get_active_alerts({}) | ✅ | 1 | 0.3 |
| triage | - | `get_service_graph` | get_service_graph({}) | ✅ | 1 | 0.1 |
| investigator | T1 | `get_deploy_history` | get_deploy_history({'since_minutes': 120}) | ✅ | 1 | 0.6 |
| investigator | T1 | `get_topology` | get_topology({}) | ✅ | 1 | 0.3 |
| knowledge | T2 | `search_knowledge` | search_knowledge({'query': 'checkout 5xx error rate above 2% for 10m checkout errors ...', 'k': 40}) | ✅ | 1 | 1368.5 |
| investigator | T3 | `query_metrics` | query_metrics({'service': 'checkout', 'metric': 'error_rate', 'window': 60}) | ✅ | 1 | 0.4 |
| investigator | T3 | `run_analysis` | run_analysis({'code': '\npts = data["points"]\nbase = data["baseline"]\ndirection =...', 'data': "{'service': 'checkout', 'metric': 'error_rate', 'po… | ✅ | 1 | 62.7 |
| investigator | T3 | `query_logs` | query_logs({'service': 'checkout', 'query': 'v2.14.0'}) | ✅ | 1 | 0.3 |
| investigator | T4 | `query_logs` | query_logs({'service': 'checkout', 'query': 'payments'}) | ✅ | 1 | 0.2 |
| knowledge | T5 | `search_knowledge` | search_knowledge({'query': 'checkout errors after deploy v2.14.0 rollback remediation', 'k': 8}) | ✅ | 1 | 173.3 |
| remediation | T6 | `execute_action` | execute_action({'action': 'rollback_deploy', 'target': 'checkout', 'params': {'to_version': 'v2.13.4'}}) | ✅ | 1 | 0.4 |
| remediation | T6 | `get_active_alerts` | get_active_alerts({}) | ✅ | 1 | 0.2 |
| remediation | T6 | `query_metrics` | query_metrics({'service': 'checkout', 'metric': 'error_rate', 'window': 5}) | ✅ | 1 | 0.4 |
| scribe | T7 | `post_status_update` | post_status_update({'incident_id': 'INC-F66778', 'status': 'resolved', 'message': 'Checkout service affected since 2026-03-14T14:16:00Z. Rol...'}) | ✅ | 1 | 2.2 |
| scribe | T8 | `create_ticket` | create_ticket({'incident_id': 'INC-F66778', 'title': 'Prevent recurrence of: Deploy checkout v2.14.0 (18m ago) ...', 'description': 'From postmortem … | ✅ | 1 | 13.1 |
| scribe | T8 | `create_ticket` | create_ticket({'incident_id': 'INC-F66778', 'title': 'Add an alert or dashboard panel that would have pinpointe...', 'description': 'From postmortem … | ✅ | 1 | 7.5 |
| scribe | T8 | `generate_postmortem` | generate_postmortem({'incident_id': 'INC-F66778', 'title': 'checkout 5xx error rate above 2% for 10m', 'summary': 'The checkout service experienced a… | ✅ | 1 | 125.3 |

## 3. Events, decisions and replans

* `triage` llm: triage field extraction via groq:openai/gpt-oss-20b
* `triage` llm: triage field extraction via groq:openai/gpt-oss-20b
* `triage` decision: affected services (alerting + callers in blast radius): ['checkout', 'web']; suspected origin: checkout
* `triage` decision: triaged: service=checkout symptom=errors severity=SEV2; 1 active alert(s); primary=A-101
* `commander` decision: FAN-OUT x2: T1 -> investigator.context, T2 -> knowledge.context
* `investigator` decision: context: 1 deploy(s) in last 2h: checkout v2.14.0 (18m ago)
* `commander` decision: merged 2 parallel results: T1:context, T2:context
* `commander` decision: hypothesis board: H1 Deploy checkout v2.14.0 (18m ago) introduced a fault (prior 0.7); H2 Dependency payments is failing and breaking checkout (prior 0.35); H3 Dependency inventory is failing and breaking checkout (prior 0.35); H4 Dependency orders-db is failing and breaking checkout (prior 0.35); …
* `commander` decision: FAN-OUT x2: T3 -> investigator.test_hypothesis, T4 -> investigator.test_hypothesis
* `investigator` llm: evidence assessment via groq:openai/gpt-oss-20b
* `investigator` decision: H1 Deploy checkout v2.14.0 (18m ago) introduced a fault: supported (score 1.0)
* `investigator` llm: evidence assessment via groq:openai/gpt-oss-20b
* `investigator` decision: H2 Dependency payments is failing and breaking checkout: refuted (score 0.0)
* `commander` decision: merged 2 parallel results: T3:test_hypothesis, T4:test_hypothesis
* `commander` decision: leading root cause: deploy:checkout:v2.14.0 (score 1.0)
* `commander` decision: H2 refuted in parallel with the winning hypothesis (evidence does not support it)
* `commander` decision: schedule T5 -> knowledge.remediation_lookup
* `knowledge` llm: guidance synthesis via groq:openai/gpt-oss-20b
* `commander` decision: schedule T6 -> remediation.remediate
* `remediation` decision: verification after rollback_deploy:checkout: resolved (A-101 cleared; error_rate=0.31 (threshold 2.0))
* `commander` decision: schedule T7 -> scribe.status_update
* `scribe` llm: status update draft via groq:openai/gpt-oss-20b
* `commander` decision: schedule T8 -> scribe.postmortem
* `scribe` llm: postmortem summary via groq:openai/gpt-oss-20b
* `commander` decision: schedule T9 -> critic.review
* `critic` decision: CRITIC pass 1: verdict=approved; 8 claims checked, 0 unsupported

### Replans

None.

## 4. Human approvals and questions

| # | Type | Request | Human response |
|---|---|---|---|
| 1 | question/- | I couldn't tell what's affected. Which user-facing flow or service is impacted, what are users seeing (errors, slowness, failed payments), and since when? | `{'text': 'Checkout is returning 500 errors for many customers since about 15 minutes ago.'}` |
| 2 | approval/action | approve `rollback_deploy checkout {'to_version': 'v2.13.4'}` (risk medium; cites ['rb-rollback-procedure']) | `{'decision': 'approve'}` |
| 3 | approval/status_update | post status update: “Checkout service affected since 2026-03-14T14:16:00Z. Rollback to v2.13.4 performed, error rate dropped to 0.31%. Curre…” | `{'decision': 'approve'}` |

## 5. Citations

* `[rb-checkout-errors]` Runbook: Checkout elevated 5xx error rate — internal, last reviewed 2026-01-12, used for context
* `[rb-rollback-procedure]` Runbook: Deploy rollback procedure — internal, last reviewed 2026-02-03, used for remediation

Documents cited in agent messages: `[rb-checkout-errors]`, `[rb-rollback-procedure]`.

## 6. Conversation

**user:** Customers are complaining, something seems off.

**user:** Checkout is returning 500 errors for many customers since about 15 minutes ago.

**triage:** **Triage** — SEV2. Affected: `checkout` (errors). Active alerts: A-101 checkout 5xx error rate above 2% for 10m [critical]. Blast radius via service graph: `checkout`, `web`; likely origin `checkout`.

**commander:** 📋 **Plan v1** — gather context (deploys, topology, KB), build a hypothesis board, test hypotheses cheapest-first, then remediate with approval.

**investigator:** **Investigator** — context gathered: 1 recent deploy(s): `checkout v2.14.0` 18m ago

**knowledge:** **Knowledge** — relevant docs: [rb-checkout-errors] Symptoms, [rb-checkout-errors] Diagnosis, [rb-checkout-errors] Verification

**commander:** 🧠 **Hypothesis board** — H1 Deploy checkout v2.14.0 (18m ago) introduced a fault (prior 0.7); H2 Dependency payments is failing and breaking checkout (prior 0.35); H3 Dependency inventory is failing and breaking checkout (prior 0.35); H4 Dependency orders-db is failing and breaking checkout (prior 0.35); H5 Dependency cart is failing and breaking checkout (prior 0.35)

**investigator:** **Investigator** — H1 *Deploy checkout v2.14.0 (18m ago) introduced a fault* → **supported** (score 1.0). The evidence supports the hypothesis that the 18‑minute‑ago deployment of checkout v2.14.0 introduced a fault. The error‑rate anomaly began at 2026‑03‑14T14:14:00Z, only 16 minutes after the deployment, and 17 ERROR/WARN logs tagged “version=v2.14.0” (e.g., “version=v2.14.0 POST /api/checkout 500 KeyError: 'discount_code'”) confirm the fault is tied to that release.

**investigator:** **Investigator** — H2 *Dependency payments is failing and breaking checkout* → **refuted** (score 0.0). The evidence shows **0 ERROR/WARN lines** in the checkout logs that mention payments, indicating no failures in the payments dependency during checkout. Therefore, the hypothesis that dependency payments is failing and breaking checkout is refuted.

**knowledge:** **Knowledge** — If a new release correlates with elevated 5xx errors and new exception signatures include the new version tag, the recommended remediation is to roll back checkout to the previous version, or alternatively disable the `checkout.discount_engine_v2` feature flag to avoid the new discount path [rb-checkout-errors]. After performing the rollback, monitor the alerting metric for at least 5 minutes to confirm recovery; if the metric does not improve, cease rolling back further versions and continue investigation, noting that config‑only or logging‑only changes are rarely the cause of latency or saturation incidents [rb-rollback-procedure]. The rollback command `rollback_deploy checkout to_version=<previous>` takes roughly 3 minutes and requires incident commander approval during an incident, and restarting checkout alone does not resolve code defects [rb-rollback-procedure][rb-checkout-errors].

**remediation:** **Remediation** — executed `rollback_deploy checkout {'to_version': 'v2.13.4'}` (cited [rb-rollback-procedure]). Verification: ✅ A-101 cleared; error_rate=0.31 (threshold 2.0)

**scribe:** **Scribe** — status update posted:
> Checkout service affected since 2026-03-14T14:16:00Z. Rollback to v2.13.4 performed, error rate dropped to 0.31%. Current state: resolved. Next update: none pending.

**scribe:** **Scribe** — postmortem drafted (39 lines); created 2 follow-up ticket(s): TKT-297, TKT-298. See the Postmortem tab.

**critic:** **Critic** — ✅ `approved` (pass 1): 8 claims checked against evidence/citations.

**commander:** 🏁 **Incident closed.** Root cause: `deploy:checkout:v2.14.0`. Replans: 0. Human decisions: 3.
