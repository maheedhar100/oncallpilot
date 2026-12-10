# Details

## Tools
All calls go through `app/tools/registry.py`: timeout, bounded retries, structured errors, `FAULT_INJECT` (`error`, `flaky`, `timeout`), approval gate.

| Tool | Notes |
|---|---|
| `get_active_alerts`, `query_metrics`, `query_logs`, `get_deploy_history`, `get_topology`, `get_service_graph` | read-only ShopSim telemetry; the service graph gives callers/callees (blast radius) |
| `run_analysis` | sandboxed Python (AST allow-list, isolated subprocess, hard timeout) for onset detection and ratios |
| `search_knowledge` | BM25 + Chroma default embeddings fused with RRF; `[doc_id]` citations; "insufficient guidance" below threshold |
| `execute_action` | approval-gated production actions (rollback, restart, scale, pause job, flag, failover, rate limit, clear cache) |
| `post_status_update` | approval-gated; writes the comms log and mirrors to Slack if `SLACK_WEBHOOK_URL` is set (a failure never loses the log entry) |
| `create_ticket` | SQLite follow-up tickets from postmortem action items (no approval needed) |
| `generate_postmortem` | Markdown + DOCX in `outputs/postmortems/` |

## Scenarios (ShopSim)
| Scenario | What to look for |
|---|---|
| `bad_deploy` | Rollback (or kill-switch flag). Set the `query_logs` fault to `error` to see a `tool_failure` replan. |
| `db_pool_exhaustion` | `report-exporter` holds 182/200 connections; restarting checkout makes it worse. |
| `payment_gateway_outage` | Stale runbook (`legacy-gw`) vs newer postmortem (`payments.provider=zenpay`): conflict flagged in Sources. |
| `redis_cache_failure` | Two valid fixes; say "no restarts" at the approval to see `requirement_changed` -> `failover_redis`. |
| `red_herring_deploy` | A recent config-only deploy is refuted; the scraper-bot burst is the cause. |
| `two_deploys_older_culprit` | The newest deploy is innocent; the older payments deploy is rolled back. |
| `flash_sale_traffic` | Legitimate traffic: the KB's `avoid` list blocks rate limiting; scale instead. |
| `db_pool_analytics_sync` | A different connection hog, found from telemetry rather than the KB. |

Tick "Use vague report" in the sidebar to see Triage interrupt for missing information.

## Autonomy levels
Selected in the sidebar (or `--autonomy`, `AUTONOMY_LEVEL`); enforced in `app/hitl/autonomy.py` and re-checked by the tool registry on every write.

| Level | Behaviour |
|---|---|
| `suggest_only` | read-only tools only; proposes the action and drafts the status update, nothing executes or posts |
| `approve_each` (default) | every action and status update needs a human approval |
| `auto_low_risk` | read-only tools and `clear_cache` run without asking; everything else still asks |

## Public postmortems
`scripts/fetch_public_postmortems.py` splits the [danluu/post-mortems](https://github.com/danluu/post-mortems) README into one KB document per
entry (`authority: public`, with source URL). They are the lowest-priority source: retrieval halves their score, conflict resolution never
prefers them over an internal document, they only appear as labelled "related public incidents" context above a similarity floor, and they
never drive an action. Re-fetch with `python scripts/fetch_public_postmortems.py --rebuild-index`. Credit for the collection belongs to
Dan Luu and the repository's contributors; the original articles belong to their authors.

## Optional integrations
* **Slack:** set `SLACK_WEBHOOK_URL` in `.env`; approved status updates are mirrored. Tested only against a local fake webhook, never a real workspace.
* **Docker:** `Dockerfile` and `docker-compose.yml` start ShopSim and the console as two services. They were never built or run; the tested path is the local venv.
* **Fault injection:** `FAULT_INJECT=query_logs:error,query_metrics:flaky` or the sidebar toggles.

## Limitations
* ShopSim is a simulator; nothing here has touched real infrastructure.
* The Critic is deterministic (versions, numbers, action verbs, identifiers, citations); with real models its revise and flag paths were only exercised by injected hallucinations.
* The app has no authentication: anyone who can open it can start incidents (and spend the configured API key).
* Message timestamps in the UI are arrival times, not agent timestamps. The Streamlit page was not tested across browsers.
* Hosted-model rate limits (for example Groq's daily token cap) make full real-model evals expensive; retries back off, then fall back to scripted text.
