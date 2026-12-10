# Trace: `constraint_no_restarts` — db pool exhaustion; mid-incident the human says: no restarts, sale in progress

* Scenario: `db_pool_exhaustion`  ·  incident `INC-22FD39`  ·  LLM: `groq:openai/gpt-oss-20b`
* Report: “Checkout requests are timing out and orders-db connection alerts are firing. Started ~20 min ago.”
* Outcome: phase `closed`, root cause `db_hog:orders-db:report-exporter`, resolved=True, actions ['pause_job:report-exporter']
* Counts: 10 agent steps, 1 replans, 3 human decisions

## 1. Agent hand-offs

Each row is one graph node execution, in order. `→` lists the tasks the Commander scheduled next (several = parallel fan-out).

| # | Node | Scheduled next |
|---|---|---|
| 1 | triage | - |
| 2 | commander | T1 (investigator.context), T2 (knowledge.context) |
| 3 | investigator | - |
| 4 | knowledge | - |
| 5 | commander | T3 (investigator.test_hypothesis) |
| 6 | investigator | - |
| 7 | commander | T4 (knowledge.remediation_lookup) |
| 8 | knowledge | - |
| 9 | commander | T5 (remediation.remediate) |
| 10 | remediation | - |
| 11 | commander | T6 (remediation.remediate) |
| 12 | remediation | - |
| 13 | commander | T7 (scribe.status_update) |
| 14 | scribe | - |
| 15 | commander | T8 (scribe.postmortem) |
| 16 | scribe | - |
| 17 | commander | T9 (critic.review) |
| 18 | critic | - |
| 19 | commander | - |

## 2. Tool calls

| Agent | Task | Tool | Arguments / result | OK | Attempts | ms |
|---|---|---|---|---|---|---|
| triage | - | `get_active_alerts` | get_active_alerts({}) | ✅ | 1 | 0.1 |
| triage | - | `get_service_graph` | get_service_graph({}) | ✅ | 1 | 0.1 |
| investigator | T1 | `get_deploy_history` | get_deploy_history({'since_minutes': 120}) | ✅ | 1 | 0.1 |
| investigator | T1 | `get_topology` | get_topology({}) | ✅ | 1 | 0.0 |
| knowledge | T2 | `search_knowledge` | search_knowledge({'query': 'orders-db active connections > 90% of max (200) checkout ...', 'k': 40}) | ✅ | 1 | 167.8 |
| investigator | T3 | `query_metrics` | query_metrics({'service': 'orders-db', 'metric': 'db_connections', 'window': 5, 'group_by': 'client'}) | ✅ | 1 | 0.2 |
| investigator | T3 | `query_logs` | query_logs({'service': 'orders-db', 'query': 'idle transaction'}) | ✅ | 1 | 0.2 |
| knowledge | T4 | `search_knowledge` | search_knowledge({'query': 'orders-db connection pool exhausted report-exporter job r...', 'k': 8}) | ✅ | 1 | 175.2 |
| remediation | T6 | `execute_action` | execute_action({'action': 'pause_job', 'target': 'report-exporter', 'params': {}}) | ✅ | 1 | 0.1 |
| remediation | T6 | `get_active_alerts` | get_active_alerts({}) | ✅ | 1 | 0.0 |
| remediation | T6 | `query_metrics` | query_metrics({'service': 'orders-db', 'metric': 'db_connections', 'window': 5}) | ✅ | 1 | 0.1 |
| scribe | T7 | `post_status_update` | post_status_update({'incident_id': 'INC-22FD39', 'status': 'resolved', 'message': 'Orders‑db connections in checkout service were affected. ...'}) | ✅ | 1 | 1.1 |
| scribe | T8 | `create_ticket` | create_ticket({'incident_id': 'INC-22FD39', 'title': 'Prevent recurrence of: report-exporter is hogging orders-...', 'description': 'From postmortem … | ✅ | 1 | 18.0 |
| scribe | T8 | `create_ticket` | create_ticket({'incident_id': 'INC-22FD39', 'title': 'Add an alert or dashboard panel that would have pinpointe...', 'description': 'From postmortem … | ✅ | 1 | 15.1 |
| scribe | T8 | `generate_postmortem` | generate_postmortem({'incident_id': 'INC-22FD39', 'title': 'orders-db active connections > 90% of max (200)', 'summary': 'On March\u202f14\u202f2026 … | ✅ | 1 | 57.0 |

## 3. Events, decisions and replans

* `triage` llm: triage field extraction via groq:openai/gpt-oss-20b
* `triage` decision: affected services (alerting + callers in blast radius): ['checkout', 'inventory', 'orders-db', 'payments', 'report-exporter', 'web']; suspected origin: orders-db
* `triage` decision: triaged: service=checkout symptom=latency severity=SEV2; 2 active alert(s); primary=A-201
* `commander` decision: FAN-OUT x2: T1 -> investigator.context, T2 -> knowledge.context
* `investigator` decision: context: 0 deploy(s) in last 2h: none
* `commander` decision: merged 2 parallel results: T1:context, T2:context
* `commander` decision: hypothesis board: H1 A client is hogging orders-db connections (prior 0.65)
* `commander` decision: schedule T3 -> investigator.test_hypothesis
* `investigator` llm: evidence assessment via groq:openai/gpt-oss-20b
* `investigator` decision: H1 A client is hogging orders-db connections: supported (score 0.9)
* `commander` decision: leading root cause: db_hog:orders-db:report-exporter (score 0.9)
* `commander` decision: schedule T4 -> knowledge.remediation_lookup
* `knowledge` llm: guidance synthesis via groq:openai/gpt-oss-20b
* `commander` decision: schedule T5 -> remediation.remediate
* `commander` **REPLAN**: requirement_changed: new constraint(s) ['no_restarts'] from responder: "No restarts, sale in progress."; blocked actions ['restart_service']
* `commander` decision: schedule T6 -> remediation.remediate
* `remediation` decision: verification after pause_job:report-exporter: resolved (A-201 cleared; db_connections=57.99 (threshold 180))
* `commander` decision: schedule T7 -> scribe.status_update
* `scribe` llm: status update draft via groq:openai/gpt-oss-20b
* `commander` decision: schedule T8 -> scribe.postmortem
* `scribe` llm: postmortem summary via groq:openai/gpt-oss-20b
* `commander` decision: schedule T9 -> critic.review
* `critic` decision: CRITIC pass 1: verdict=approved; 7 claims checked, 0 unsupported

### Replans

1. `requirement_changed` — new constraint(s) ['no_restarts'] from responder: "No restarts, sale in progress."; blocked actions ['restart_service']

## 4. Human approvals and questions

| # | Type | Request | Human response |
|---|---|---|---|
| 1 | approval/action | approve `pause_job report-exporter ` (risk low; cites ['rb-db-connection-pool']) | `{'decision': 'message', 'text': 'No restarts, sale in progress.'}` |
| 2 | approval/action | approve `pause_job report-exporter ` (risk low; cites ['rb-db-connection-pool']) | `{'decision': 'approve'}` |
| 3 | approval/status_update | post status update: “Orders‑db connections in checkout service were affected. Since 2026‑03‑14T14:11:00Z, report‑exporter was hogging connec…” | `{'decision': 'approve'}` |

## 5. Citations

* `[rb-db-connection-pool]` Runbook: orders-db connection pool exhaustion — internal, last reviewed 2025-04-02, used for context
* `[rb-checkout-errors]` Runbook: Checkout elevated 5xx error rate — internal, last reviewed 2026-01-12, used for context
* `[pub-incident-io-1eb8c1]` Public postmortem: incident.io (Database) — public, last reviewed , used for public_context, https://incident.io/blog/database-performance
* `[pub-amazon-a54870]` Public postmortem: Amazon (Uncategorized) — public, last reviewed , used for public_context, https://aws.amazon.com/message/12721/
* `[pm-2025-03-db-pool-restart]` Postmortem PM-2025-03: Restart turned DB pool exhaustion into a SEV1 — internal, last reviewed 2025-03-30, used for remediation

Documents cited in agent messages: `[pub-amazon-a54870]`, `[pub-incident-io-1eb8c1]`, `[rb-db-connection-pool]`.

## 6. Conversation

**user:** Checkout requests are timing out and orders-db connection alerts are firing. Started ~20 min ago.

**triage:** **Triage** — SEV2. Affected: `checkout` (latency). Active alerts: A-201 orders-db active connections > 90% of max (200) [critical], A-202 checkout 5xx error rate above 2% [high]. Blast radius via service graph: `checkout`, `inventory`, `orders-db`, `payments`, `report-exporter`, `web`; likely origin `orders-db`.

**commander:** 📋 **Plan v1** — gather context (deploys, topology, KB), build a hypothesis board, test hypotheses cheapest-first, then remediate with approval.

**investigator:** **Investigator** — context gathered: 0 recent deploy(s)

**knowledge:** **Knowledge** — relevant docs: [rb-db-connection-pool] Symptoms, [rb-db-connection-pool] Verification, [rb-db-connection-pool] Diagnosis

Related public incidents (lowest-priority context, not runbooks): incident.io (Database) — https://incident.io/blog/database-performance [pub-incident-io-1eb8c1]; Amazon (Uncategorized) — https://aws.amazon.com/message/12721/ [pub-amazon-a54870]

**commander:** 🧠 **Hypothesis board** — H1 A client is hogging orders-db connections (prior 0.65)

**investigator:** **Investigator** — H1 *A client is hogging orders-db connections* → **supported** (score 0.9). The evidence supports the hypothesis that the client is hogging orders‑db connections. Report‑exporter is using 182 out of 200 available connections, and pg_stat_activity shows 182 idle‑in‑transaction sessions with the oldest session open for 19 minutes. This high, long‑lived connection count indicates that report‑exporter is monopolizing the database.

**knowledge:** **Knowledge** — Batch jobs such as **report‑exporter** are the usual offenders of orders‑db connection‑pool exhaustion, so the runbook recommends immediately pausing the job to release its idle connections within a minute and then filing a ticket to move the job to a read replica [rb-db-connection-pool]. Restarting the service or scaling the service is explicitly discouraged because it can worsen the exhaustion and trigger a SEV1, as noted in the March 2025 postmortem [pm-2025-03-db-pool-restart, rb-db-connection-pool]. Symptoms of exhaustion include active connections exceeding 90 % of the 200‑connection limit and 503 errors, and the issue is considered resolved when connections fall below 120 and the checkout error rate returns to normal [rb-db-connection-pool].

**remediation:** **Remediation** — holding `pause_job report-exporter`; new instruction received: "No restarts, sale in progress."

**commander:** 🔁 **Replan v2** — `requirement_changed`: new constraint(s) ['no_restarts'] from responder: "No restarts, sale in progress."; blocked actions ['restart_service']

**remediation:** **Remediation** — executed `pause_job report-exporter ` (cited [rb-db-connection-pool]). Verification: ✅ A-201 cleared; db_connections=57.99 (threshold 180)

**scribe:** **Scribe** — status update posted:
> Orders‑db connections in checkout service were affected. Since 2026‑03‑14T14:11:00Z, report‑exporter was hogging connections. We paused the job, cleared A‑201, and connections dropped to 57.99 (below 180). Current state: resolved. Next update: none pending.

**scribe:** **Scribe** — postmortem drafted (43 lines); created 2 follow-up ticket(s): TKT-302, TKT-303. See the Postmortem tab.

**critic:** **Critic** — ✅ `approved` (pass 1): 7 claims checked against evidence/citations.

**commander:** 🏁 **Incident closed.** Root cause: `db_hog:orders-db:report-exporter`. Replans: 1. Human decisions: 3.
