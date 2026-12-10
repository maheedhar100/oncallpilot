# Agents reference

Seven agents share one LangGraph state (`app/graph/state.py`). The **Commander** is the only agent that writes the plan
(`tasks`, `hypotheses`, `replans`, `remediation`, `root_cause`, `phase`); workers return a result for the Commander to fold in.
Workers never call each other. All tool calls go through `app/tools/registry.py` (timeout, bounded retries, structured errors,
`FAULT_INJECT`, approval gate) and are recorded in `trace`.

| Agent | Module | Runs when | Tools it may call | Can interrupt for a human |
|---|---|---|---|---|
| Triage | `agents/triage.py` | once, first | `get_active_alerts`, `get_service_graph` | yes: missing information (`question`) |
| Commander | `agents/commander.py` | after every other agent | none (no LLM in scheduling) | no |
| Investigator | `agents/investigator.py` | tasks `context`, `test_hypothesis` | `get_deploy_history`, `get_topology`, `query_metrics`, `query_logs`, `run_analysis` | no |
| Knowledge | `agents/knowledge.py` | tasks `context`, `remediation_lookup` | `search_knowledge` | no |
| Remediation | `agents/remediation.py` | task `remediate` | `execute_action` (approval-gated), `get_active_alerts`, `query_metrics` | yes: `approval` (action) or `question` (no safe option) |
| Scribe | `agents/scribe.py` | tasks `status_update`, `postmortem` | `post_status_update` (approval-gated), `create_ticket`, `generate_postmortem` | yes: `approval` (status update) |
| Critic | `agents/critic.py` | task `review`, after every postmortem draft | none (deterministic checks over state) | no |

Investigator and Knowledge are read-only, so the Commander fans them out in parallel with LangGraph `Send` (up to `MAX_PARALLEL`,
default 3; hypotheses are tested two at a time). Remediation and Scribe always run alone. Results merge through the
`last_results` reducer; token/step counters use additive reducers.

## State each agent owns (writes)

| Agent | State keys written |
|---|---|
| Triage | `incident` (`service`, `symptom`, `severity`, `primary_alert`, `alerts`, `affected_services`, `suspected_origin`, `title`), `report` (appends clarification), `hitl_count`, `phase`, `messages`, `trace`, `steps` |
| Commander | `tasks`, `hypotheses`, `seq`, `replans`, `constraints`, `sources`, `conflicts`, `remediation`, `actions`, `status_updates`, `incident.deploys`, `root_cause`, `resolved`, `postmortem`, `tickets`, `postmortem_files`, `phase`, `next_task`, `next_tasks`, `inbox` (cleared), `last_results` (reset), `messages`, `trace` |
| Investigator | `last_results`, `messages`, `trace`, `steps` |
| Knowledge | `last_results`, `messages`, `trace`, `steps` |
| Remediation | `last_results`, `hitl_count`, `messages`, `trace`, `steps` |
| Scribe | `last_results`, `hitl_count`, `messages`, `trace`, `steps` |
| Critic | `last_results`, `messages`, `trace`, `steps` |

## Output schemas

All workers return a LangGraph update containing `last_results: [ {task_id, kind, status, data, failed_tools} ]`
(`status` is `done` or `failed`; `failed_tools` lists `{tool, type, message, retryable}` that failed after retries). `data` per task kind:

**Investigator `context`**: `{deploys: [{id, service, version, previous_version, minutes_ago, change}], topology}`

**Investigator `test_hypothesis`**: `{hypothesis_id, verdict: supported|refuted|inconclusive, score: 0..1, evidence: [str], params: {client?...}, assessment: str, failed_tools}`.
The verdict and score are computed in code from tool evidence (onset analysis in the sandbox, log counts, metric ratios); the LLM only writes `assessment`.

**Knowledge `context`**: `{sources: [source]}`, including up to two related public postmortems (`used_for: public_context`) above a similarity floor.

**Knowledge `remediation_lookup`**: `{candidates: [{action, target, params, rationale, doc_id, key, last_reviewed, stale, superseded, avoided_by}], insufficient, sources, conflicts: [{docs, preferred, rejected, detail, reason}], avoid: [action], summary}`.
A `source` is `{doc_id, chunk_id, title, section, type, last_reviewed, stale, authority, source_url, rrf, bm25, vec_sim, used_for}`.

**Remediation `remediate`**: `{outcome: resolved|verification_failed|worsened|rejected|requirement_changed|action_failed|escalated, key, action?: {action, target, params, doc_id, at, ok, verification}, note?, text?, error?}`.

**Critic `review`**: `{verdict: approved|revise|approved_after_revision|flagged, pass: 1|2, claims_checked, unsupported: [{type: version|number|action|identifier|citation|root_cause, claim, reason, sentence}]}`.
It scans the postmortem's free-text Summary (the part an LLM writes) and checks each claim against recorded evidence, executed actions and retrieved
citations. Pass 1 with unsupported claims -> the Commander sends them back to the Scribe **once** (replan reason `critic_revision`); pass 2 still unsupported ->
`flagged` (warning appended to the postmortem, shown in the UI), never a second loop. The verdict is in the trace as `CRITIC pass N: verdict=...`.

**Scribe `status_update`**: `{posted: bool, message, slack: {enabled, sent, error?}}`. **Scribe `postmortem`**: `{markdown, tickets: [{ref, title, priority, owner, status}], files: {md, docx}}`.

## Commander data structures

* **Task** `{id, seq, agent, kind, args, deps, priority, status: pending|running|done|failed|cancelled, label}`. The scheduler (`graph/scheduler.py`)
  runs the ready task with the lowest `(priority, seq)`, plus other ready read-only tasks as a parallel batch.
* **Hypothesis** `{id, kind: deploy|dependency|db_hog|saturation, title, params, prior, score, status: open|testing|supported|confirmed|refuted|inconclusive, evidence}`.
* **Replan** `{n, reason, detail, plan_version}`; reasons: `hypothesis_refuted`, `tool_failure`, `verification_failed`, `approval_rejected`, `requirement_changed`, `critic_revision`.
* **Constraints** (`no_restarts`, `no_rollbacks`, `no_scaling`, `no_flag_changes`) are extracted from free-text responder messages and block the matching actions.

## Human-in-the-loop payloads

Interrupt payload → resume value (`app/hitl/approvals.py`):

| Payload | Resume |
|---|---|
| `{type: question, agent, question}` | `{text}` |
| `{type: approval, kind: action, action, target, params, rationale, citations, risk, hypothesis, constraints}` | `{decision: approve}`, `{decision: reject, note?}`, `{decision: modify, action?, target?, params?}` (validated by `validate_action`; invalid → treated as a rejection), or `{decision: message, text}` (new instruction) |
| `{type: approval, kind: status_update, message}` | `{decision: approve}`, `{decision: modify, message}`, `{decision: reject}` |

Autonomy level (`suggest_only` / `approve_each` / `auto_low_risk`, `app/hitl/autonomy.py`) decides whether Remediation asks, auto-approves a low-risk
action (`clear_cache` only) or only proposes (`outcome: suggested`, phase `suggested`); the registry re-checks it on every write.
Remediation never executes without an approval record, and the registry independently refuses `execute_action` / `post_status_update` without one.
