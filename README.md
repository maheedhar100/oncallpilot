# OnCallPilot

A multi-agent incident responder (LangGraph) with a Streamlit Incident Console, tested against **ShopSim**, a small
simulated e-commerce stack with five incident scenarios and known ground truth.

* **Agents:** Triage, Commander (hypothesis board + task DAG, deterministic scheduler, replans), Investigator,
  Knowledge (flags source conflicts), Remediation (approve → execute → verify → replan), Scribe, and a Critic that checks the postmortem's claims
  against evidence and citations (one send-back, then flagged).
* **Tools:** alerts, metrics, logs, deploys, sandboxed analysis, hybrid-RAG knowledge search, approval-gated actions and
  status updates, postmortem generation. Every call has timeouts, bounded retries and structured errors; `FAULT_INJECT` breaks tools on purpose.
* **RAG:** Chroma default embeddings (ONNX, no torch) + BM25, fused with Reciprocal Rank Fusion; `[doc_id]` citations;
  "insufficient guidance" below threshold.
* Architecture: [docs/architecture.md](docs/architecture.md).

## Setup (Windows / PowerShell)

```powershell
python -m venv .venv
.\run.ps1 setup                 # pip install -r requirements.txt
copy .env.example .env          # then set GROQ_API_KEY (or set LLM_MODEL=fake for no key)
```

The first run downloads Chroma's ONNX MiniLM model (~80 MB) once.
`LLM_MODEL` is any LangChain `init_chat_model` string; default `groq:openai/gpt-oss-120b`. `LLM_MODEL=fake` is a
scripted, deterministic path that needs no network or key (the agents' decisions are evidence-scored in code, so the same incidents resolve).

## Run

```powershell
.\run.ps1 ui                    # Streamlit console (in-process ShopSim)
.\run.ps1 all                   # ShopSim API on :8001 in a second window + console pointed at it
.\run.ps1 shopsim               # just the API:  python -m uvicorn shopsim.main:app --port 8001
.\run.ps1 cli bad_deploy        # headless run, auto-approves  (python -m app.cli --scenario bad_deploy --llm fake)
.\run.ps1 test                  # python -m pytest -q
.\run.ps1 eval                  # python -m eval.run_eval
```

## Docker (not tested)

`Dockerfile` and `docker-compose.yml` start ShopSim and the console as two services (`docker compose up --build`, console on
http://localhost:8501, `.env` passed in, `data/` and `outputs/` mounted). They were written but **never built or run**: the tested path is the
local venv above. Expect to debug them if you use them.

## Reproduce the scenarios

Pick one in the console sidebar (or `python -m app.cli --scenario <name>`):

| Scenario | What to look for |
|---|---|
| `bad_deploy` | Rollback (or kill-switch flag) fixes it. Re-run with the `query_logs` fault set to `error` to see a `tool_failure` replan. |
| `db_pool_exhaustion` | `report-exporter` holds 182/200 connections. Restarting checkout makes it worse; the runbook says don't. Reject the pause and type "restart checkout" to see the `verification_failed` path. |
| `payment_gateway_outage` | The old runbook says fail over to `legacy-gw` (decommissioned); the newer postmortem says set `payments.provider=zenpay`. The Sources tab flags the conflict. |
| `redis_cache_failure` | Two valid fixes. Send "no restarts, we're at peak" when asked to approve the restart and watch the `requirement_changed` replan to `failover_redis`. |
| `red_herring_deploy` | A config-only deploy 12 min ago; the latency onset predates it. The deploy hypothesis is refuted; the scraper-bot burst is found. |

Toggle **Use vague report** to see Triage interrupt for missing information.

## Autonomy levels

Chosen in the console sidebar (or `--autonomy`, or `AUTONOMY_LEVEL`), enforced in code in `app/hitl/autonomy.py` and re-checked by the tool
registry on every write, so a prompt or an agent bug cannot bypass them:

| Level | Behaviour |
|---|---|
| `suggest_only` | read-only tools only; the agent proposes the action and drafts the status update, nothing is executed or posted |
| `approve_each` (default) | every action and status update needs a human approval |
| `auto_low_risk` | read-only tools and `clear_cache` run without asking; everything else still asks |

## Evaluation

```powershell
python -m eval.run_eval --llm fake,env      # writes eval/results.md and eval/results_chart.png
```

Ten scripted cases (happy path, vague input, tool failure, conflicting info, mid-run "no restarts", human rejects the first fix,
red herring, older-deploy-is-culprit, legitimate flash-sale traffic, a different DB connection hog) run through three systems:
the full agent system, a **fixed pipeline** (same tools and KB, hard-coded steps, no replanning) and a **single-call chatbot** (no tools/RAG).
Latest valid real-model run (`groq:openai/gpt-oss-120b`, made before the Critic was added, which adds ~1 step per case):

| System | RCA accuracy | Correct remediation | Cases with a harmful action | Avg steps | Avg replans | Avg HITL |
|---|---|---|---|---|---|---|
| OnCallPilot | 100% | 100% | 0 | 9.1 | 0.7 | 2.3 |
| Fixed pipeline | 80% | 60% | 2 | 7.8 | 0.0 | 1.0 |
| Chatbot | 50% | 50% | 4 | 1.0 | 0.0 | 0.0 |

![chart](eval/results_chart.png)

Ablations (full agent minus one component, deterministic `fake` LLM) are in `eval/results.md`: removing RAG drops correct remediation to 0%
(the agent escalates), removing replanning drops it to 50%, removing conflict resolution or parallel fan-out changed nothing on these cases
(the newer postmortem happens to rank first in retrieval, and fan-out only saves latency).

Caveats: the scenarios, KB and pipeline rules were authored together with the agents, so this is a smoke test, not evidence of real-world
accuracy; the chatbot is judged by keywords; each number is one run. In `fake` mode the chatbot is a scripted strawman, so only the
real-model numbers are a meaningful comparison.

### Retrieval

`python -m eval.retrieval_eval` compares dense-only, BM25-only and RRF-hybrid retrieval on 20 labelled queries (recall@5 and MRR; no
reranker, no torch): see [eval/retrieval_results.md](eval/retrieval_results.md). All three are near the ceiling on this small set;
treat differences of a query or two as noise.

## Layout

`shopsim/` simulator · `app/tools/` registry + tools · `app/rag/` index/retriever · `kb/` documents ·
`app/agents/`, `app/graph/` LangGraph · `ui/` console · `eval/` harness · `tests/` pytest.

## Acknowledgements

* **[danluu/post-mortems](https://github.com/danluu/post-mortems)**: a community-curated list of public incident postmortems. `scripts/fetch_public_postmortems.py`
  downloads its README and splits it into one KB document per entry (company, category, short summary, source URL; `authority: public`).
  These are the lowest-priority source: retrieval halves their score, conflict resolution never prefers them over an internal doc, they only
  appear as clearly labelled "related public incidents" context (with the original source URL) above a similarity floor, and never drive an action.
  All credit for the collection belongs to Dan Luu and the repository's contributors; the original articles belong to their authors.
  Re-fetch with `python scripts/fetch_public_postmortems.py --rebuild-index`.
* Built with [LangGraph](https://github.com/langchain-ai/langgraph), [LangChain](https://github.com/langchain-ai/langchain), [Chroma](https://github.com/chroma-core/chroma)
  (default ONNX embeddings), [rank_bm25](https://github.com/dorianbrown/rank_bm25), [FastAPI](https://fastapi.tiangolo.com/),
  [Streamlit](https://streamlit.io/), [python-docx](https://github.com/python-openxml/python-docx) and Groq-hosted models.
* The agent docs are in [docs/agents.md](docs/agents.md); an 8-minute walkthrough is in [docs/demo_script.md](docs/demo_script.md).
