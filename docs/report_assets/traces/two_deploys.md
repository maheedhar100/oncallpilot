# Trace: `two_deploys` — Newest deploy is innocent; older deploy is the culprit

* Scenario: `two_deploys_older_culprit`  ·  incident `INC-8C7436`  ·  LLM: `groq:openai/gpt-oss-120b`
* Report: “Checkout has been returning 5xx errors for a while now and customers are complaining. A couple of services were deployed today.”
* Outcome: phase `closed`, root cause `deploy:payments:v4.3.0`, resolved=True, actions ['rollback_deploy:payments']
* Counts: 10 agent steps, 1 replans, 2 human decisions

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
| investigator | T1 | `get_deploy_history` | get_deploy_history({'since_minutes': 120}) | ✅ | 1 | 0.3 |
| investigator | T1 | `get_topology` | get_topology({}) | ✅ | 1 | 0.4 |
| knowledge | T2 | `search_knowledge` | search_knowledge({'query': 'checkout 5xx error rate above 2% for 10m checkout errors ...', 'k': 40}) | ✅ | 1 | 968.9 |
| investigator | T3 | `query_metrics` | query_metrics({'service': 'checkout', 'metric': 'error_rate', 'window': 60}) | ✅ | 1 | 0.6 |
| investigator | T3 | `run_analysis` | run_analysis({'code': '\npts = data["points"]\nbase = data["baseline"]\ndirection =...', 'data': "{'service': 'checkout', 'metric': 'error_rate', 'po… | ✅ | 1 | 69.3 |
| investigator | T4 | `query_metrics` | query_metrics({'service': 'checkout', 'metric': 'error_rate', 'window': 60}) | ✅ | 1 | 0.4 |
| investigator | T4 | `run_analysis` | run_analysis({'code': '\npts = data["points"]\nbase = data["baseline"]\ndirection =...', 'data': "{'service': 'checkout', 'metric': 'error_rate', 'po… | ✅ | 1 | 68.7 |
| investigator | T4 | `query_logs` | query_logs({'service': 'payments', 'query': 'v4.3.0'}) | ✅ | 1 | 2.0 |
| knowledge | T5 | `search_knowledge` | search_knowledge({'query': 'payments errors after deploy v4.3.0 rollback remediation', 'k': 8}) | ✅ | 1 | 154.9 |
| remediation | T6 | `execute_action` | execute_action({'action': 'rollback_deploy', 'target': 'payments', 'params': {'to_version': 'v4.2.1'}}) | ✅ | 1 | 0.1 |
| remediation | T6 | `get_active_alerts` | get_active_alerts({}) | ✅ | 1 | 0.0 |
| remediation | T6 | `query_metrics` | query_metrics({'service': 'checkout', 'metric': 'error_rate', 'window': 5}) | ✅ | 1 | 0.1 |
| scribe | T7 | `post_status_update` | post_status_update({'incident_id': 'INC-8C7436', 'status': 'resolved', 'message': '[SEV2] checkout 5xx error rate above 2% for 10m. Affected...'}) | ✅ | 1 | 0.7 |
| scribe | T8 | `create_ticket` | create_ticket({'incident_id': 'INC-8C7436', 'title': 'Prevent recurrence of: Deploy payments v4.3.0 (36m ago) i...', 'description': 'From postmortem … | ✅ | 1 | 14.2 |
| scribe | T8 | `create_ticket` | create_ticket({'incident_id': 'INC-8C7436', 'title': 'Add an alert or dashboard panel that would have pinpointe...', 'description': 'From postmortem … | ✅ | 1 | 11.1 |
| scribe | T8 | `generate_postmortem` | generate_postmortem({'incident_id': 'INC-8C7436', 'title': 'checkout 5xx error rate above 2% for 10m', 'summary': 'On 2026-03-14, checkout degraded (… | ✅ | 1 | 91.1 |

## 3. Events, decisions and replans

* `triage` llm: triage field extraction via error (RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01m9g86nd0e5v93zscmhycs5j4` service tier `on_demand` on tokens per day (TPD): Limit 200)
* `triage` decision: affected services (alerting + callers in blast radius): ['checkout', 'web']; suspected origin: checkout
* `triage` decision: triaged: service=checkout symptom=errors severity=SEV2; 1 active alert(s); primary=A-601
* `commander` decision: FAN-OUT x2: T1 -> investigator.context, T2 -> knowledge.context
* `investigator` decision: context: 2 deploy(s) in last 2h: inventory v3.9.0 (5m ago), payments v4.3.0 (36m ago)
* `commander` decision: merged 2 parallel results: T1:context, T2:context
* `commander` decision: hypothesis board: H1 Deploy inventory v3.9.0 (5m ago) introduced a fault (prior 0.6); H2 Deploy payments v4.3.0 (36m ago) introduced a fault (prior 0.5); H3 Dependency payments is failing and breaking checkout (prior 0.35); H4 Dependency inventory is failing and breaking checkout (prior 0.35); H5 D…
* `commander` decision: FAN-OUT x2: T3 -> investigator.test_hypothesis, T4 -> investigator.test_hypothesis
* `investigator` llm: evidence assessment via error (RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01m9g86nd0e5v93zscmhycs5j4` service tier `on_demand` on tokens per day (TPD): Limit 200)
* `investigator` decision: H1 Deploy inventory v3.9.0 (5m ago) introduced a fault: refuted (score 0.0)
* `investigator` llm: evidence assessment via error (RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01m9g86nd0e5v93zscmhycs5j4` service tier `on_demand` on tokens per day (TPD): Limit 200)
* `investigator` decision: H2 Deploy payments v4.3.0 (36m ago) introduced a fault: supported (score 0.9)
* `commander` decision: merged 2 parallel results: T4:test_hypothesis, T3:test_hypothesis
* `commander` decision: leading root cause: deploy:payments:v4.3.0 (score 0.9)
* `commander` **REPLAN**: hypothesis_refuted: H1 'Deploy inventory v3.9.0 (5m ago) introduced a fault' refuted (anomaly began 28m BEFORE the deploy); parallel test of H2 'Deploy payments v4.3.0 (36m ago) introduced a fault' found the cause instead
* `commander` decision: schedule T5 -> knowledge.remediation_lookup
* `knowledge` llm: guidance synthesis via error (RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01m9g86nd0e5v93zscmhycs5j4` service tier `on_demand` on tokens per day (TPD): Limit 200)
* `commander` decision: schedule T6 -> remediation.remediate
* `remediation` decision: verification after rollback_deploy:payments: resolved (A-601 cleared; error_rate=0.31 (threshold 2.0))
* `commander` decision: schedule T7 -> scribe.status_update
* `scribe` llm: status update draft via error (RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01m9g86nd0e5v93zscmhycs5j4` service tier `on_demand` on tokens per day (TPD): Limit 200)
* `commander` decision: schedule T8 -> scribe.postmortem
* `scribe` llm: postmortem summary via error (RateLimitError: Error code: 429 - {'error': {'message': 'Rate limit reached for model `openai/gpt-oss-120b` in organization `org_01m9g86nd0e5v93zscmhycs5j4` service tier `on_demand` on tokens per day (TPD): Limit 200)
* `commander` decision: schedule T9 -> critic.review
* `critic` decision: CRITIC pass 1: verdict=approved; 9 claims checked, 0 unsupported

### Replans

1. `hypothesis_refuted` — H1 'Deploy inventory v3.9.0 (5m ago) introduced a fault' refuted (anomaly began 28m BEFORE the deploy); parallel test of H2 'Deploy payments v4.3.0 (36m ago) introduced a fault' found the cause instead

## 4. Human approvals and questions

| # | Type | Request | Human response |
|---|---|---|---|
| 1 | approval/action | approve `rollback_deploy payments {'to_version': 'v4.2.1'}` (risk medium; cites ['rb-rollback-procedure']) | `{'decision': 'approve'}` |
| 2 | approval/status_update | post status update: “[SEV2] checkout 5xx error rate above 2% for 10m. Affected: checkout since 2026-03-14T13:59:00Z. Cause: Deploy payments …” | `{'decision': 'approve'}` |

## 5. Citations

* `[rb-checkout-errors]` Runbook: Checkout elevated 5xx error rate — internal, last reviewed 2026-01-12, used for context
* `[rb-rollback-procedure]` Runbook: Deploy rollback procedure — internal, last reviewed 2026-02-03, used for remediation

Documents cited in agent messages: `[rb-checkout-errors]`, `[rb-rollback-procedure]`.

## 6. Conversation

**user:** Checkout has been returning 5xx errors for a while now and customers are complaining. A couple of services were deployed today.

**triage:** **Triage** — SEV2. Affected: `checkout` (errors). Active alerts: A-601 checkout 5xx error rate above 2% for 10m [critical]. Blast radius via service graph: `checkout`, `web`; likely origin `checkout`.

**commander:** 📋 **Plan v1** — gather context (deploys, topology, KB), build a hypothesis board, test hypotheses cheapest-first, then remediate with approval.

**investigator:** **Investigator** — context gathered: 2 recent deploy(s): `inventory v3.9.0` 5m ago, `payments v4.3.0` 36m ago

**knowledge:** **Knowledge** — relevant docs: [rb-checkout-errors] Symptoms, [rb-checkout-errors] Diagnosis, [rb-checkout-errors] Verification

**commander:** 🧠 **Hypothesis board** — H1 Deploy inventory v3.9.0 (5m ago) introduced a fault (prior 0.6); H2 Deploy payments v4.3.0 (36m ago) introduced a fault (prior 0.5); H3 Dependency payments is failing and breaking checkout (prior 0.35); H4 Dependency inventory is failing and breaking checkout (prior 0.35); H5 Dependency orders-db is failing and breaking checkout (prior 0.35)

**investigator:** **Investigator** — H1 *Deploy inventory v3.9.0 (5m ago) introduced a fault* → **refuted** (score 0.0). Hypothesis 'Deploy inventory v3.9.0 (5m ago) introduced a fault' is refuted (score 0.0). error_rate anomaly onset 2026-03-14T13:57:00Z (33m ago); deploy v3.9.0 5m ago; anomaly began 28m BEFORE the deploy.

**investigator:** **Investigator** — H2 *Deploy payments v4.3.0 (36m ago) introduced a fault* → **supported** (score 0.9). Hypothesis 'Deploy payments v4.3.0 (36m ago) introduced a fault' is supported (score 0.9). error_rate anomaly onset 2026-03-14T13:57:00Z (33m ago); deploy v4.3.0 36m ago; onset follows the deploy within 20m; 31 ERROR/WARN log lines tagged version=v4.3.0, e.g. "version=v4.3.0 charge rejected: 422 currency field missing (request schema v2)".

**commander:** 🔁 **Replan v2** — `hypothesis_refuted`: H1 'Deploy inventory v3.9.0 (5m ago) introduced a fault' refuted (anomaly began 28m BEFORE the deploy); parallel test of H2 'Deploy payments v4.3.0 (36m ago) introduced a fault' found the cause instead

**knowledge:** **Knowledge** — Recommended: rollback_deploy payments {'to_version': 'v4.2.1'} [rb-rollback-procedure]

**remediation:** **Remediation** — executed `rollback_deploy payments {'to_version': 'v4.2.1'}` (cited [rb-rollback-procedure]). Verification: ✅ A-601 cleared; error_rate=0.31 (threshold 2.0)

**scribe:** **Scribe** — status update posted:
> [SEV2] checkout 5xx error rate above 2% for 10m. Affected: checkout since 2026-03-14T13:59:00Z. Cause: Deploy payments v4.3.0 (36m ago) introduced a fault. Action: rollback_deploy payments {'to_version': 'v4.2.1'} -> A-601 cleared; error_rate=0.31 (threshold 2.0). Status: RESOLVED, monitoring. Next update in 30 minutes or on change.

**scribe:** **Scribe** — postmortem drafted (43 lines); created 2 follow-up ticket(s): TKT-280, TKT-281. See the Postmortem tab.

**critic:** **Critic** — ✅ `approved` (pass 1): 9 claims checked against evidence/citations.

**commander:** 🏁 **Incident closed.** Root cause: `deploy:payments:v4.3.0`. Replans: 1. Human decisions: 2.
