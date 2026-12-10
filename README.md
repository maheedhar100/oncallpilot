# OnCallPilot

A multi-agent incident responder built on LangGraph, with a Streamlit console, tested against **ShopSim**, a simulated e-commerce stack with
eight incident scenarios and known ground truth. Agents investigate, cite runbooks, and propose fixes that a human approves before anything changes.

```mermaid
flowchart TD
    U([On-call engineer<br/>Streamlit console / CLI]) -->|report, approvals, messages| T
    T[Triage<br/>extract fields, active alerts<br/>interrupt if info missing] --> C
    C{{Commander<br/>hypothesis board + task DAG<br/>deterministic scheduler<br/>replans}}
    C -->|context, test_hypothesis| I[Investigator]
    C -->|context, remediation_lookup| K[Knowledge<br/>flags source conflicts]
    C -->|remediate| R[Remediation<br/>approve -> execute -> verify]
    C -->|status_update, postmortem| S[Scribe]
    I --> C
    K --> C
    R --> C
    S --> C
    C -->|review postmortem| CR[Critic<br/>claims vs evidence and citations]
    CR -->|unsupported claims, once| C
    I -->|query_metrics, query_logs,<br/>get_deploy_history, run_analysis| TR[(Tool registry<br/>timeouts, retries, structured errors,<br/>FAULT_INJECT, approval gate)]
    K -->|search_knowledge| TR
    R -->|execute_action - approval required| TR
    S -->|post_status_update - approval required,<br/>generate_postmortem| TR
    T -->|get_active_alerts| TR
    TR --> SIM[ShopSim<br/>5 incident scenarios + ground truth]
    TR --> RAG[Hybrid RAG<br/>BM25 + Chroma default embeddings<br/>fused with RRF, citations]
    RAG --- KB[(13 KB docs<br/>runbooks, postmortems, SLOs)]
    R -. interrupt: approve / reject / modify .-> U
    S -. interrupt: approve status update .-> U
    T -. interrupt: question .-> U
    U -. free-text, e.g. "no restarts" .-> C
```

Control flow, replan triggers and safety properties: [docs/architecture.md](docs/architecture.md).

## Features
* **Agents:** Triage, Commander, Investigator, Knowledge, Remediation, Scribe and Critic, coordinated through one LangGraph state.
* **Planning and replanning:** a hypothesis board and task DAG with a deterministic scheduler; replans on refuted hypotheses, tool failures, failed verification, rejections and new requirements; read-only work fans out in parallel.
* **RAG:** BM25 + Chroma default embeddings (no torch) fused with RRF, `[doc_id]` citations, stale-source conflict flags, "insufficient guidance" below threshold.
* **Tools:** alerts, metrics, logs, deploys, service graph, sandboxed analysis, approval-gated actions and status updates, tickets, postmortems (Markdown + DOCX); timeouts, retries, structured errors and fault injection.
* **Human in the loop:** approve, modify or reject every action; autonomy levels (`suggest_only`, `approve_each`, `auto_low_risk`) enforced in code.
* **Critic:** checks postmortem claims against evidence and citations; one send-back, then flagged.
* **Evaluation:** 10 scripted cases against a fixed pipeline and a single-call chatbot, ablations and a retrieval eval.

## Requirements and setup
Python 3.12 or newer (developed on 3.14) and, for real-model runs, a Groq API key. Windows / PowerShell:
```powershell
python -m venv .venv
.\run.ps1 setup                 # pip install -r requirements.txt
copy .env.example .env          # set GROQ_API_KEY and LLM_MODEL (default groq:openai/gpt-oss-120b)
```
The first run downloads Chroma's ONNX embedding model (~80 MB).

## Run
```powershell
.\run.ps1 index                 # build the knowledge index (optional warm-up)
.\run.ps1 all                   # ShopSim API on :8001 + console; open http://localhost:8501
```
`.\run.ps1 ui` runs the console with an in-process ShopSim. Set `LLM_MODEL=fake` (or type `fake` in the sidebar) for a no-key, no-network run
with the same decisions and scripted prose.

## Reproduce
* **Demo scenarios:** pick one in the sidebar or `.\run.ps1 cli bad_deploy`; scenario guide in [docs/details.md](docs/details.md), 8-minute walkthrough in [docs/demo_script.md](docs/demo_script.md).
* **Evaluation:** `python -m eval.run_eval` (use `--llm fake,env`; a full real-model run spends most of a day's free-tier tokens).
* **Tests:** `python -m pytest -q`.

## Results
Last valid real-model run (`groq:openai/gpt-oss-120b`, 10 cases, before the Critic was added):

| System | RCA accuracy | Correct remediation | Avg steps |
|---|---|---|---|
| OnCallPilot | 100% | 100% | 9.1 |
| Fixed pipeline | 80% | 60% | 7.8 |
| Chatbot | 50% | 50% | 1.0 |

Caveat: scenarios, KB and baselines were written together with the agents, so this is a smoke test, not evidence of real-world accuracy.
Ablations, retrieval eval and traces: [docs/evaluation.md](docs/evaluation.md).

## Project structure
* `app/agents/`: the seven agents and their prompts
* `app/graph/`: LangGraph wiring, state, scheduler and trace events
* `app/tools/`: tool registry and tools
* `app/rag/`: chunking, Chroma index and hybrid retriever
* `app/hitl/`: approvals and autonomy levels
* `shopsim/`: FastAPI incident simulator and scenarios
* `kb/`: runbooks, internal and public postmortems, SLOs
* `ui/`: Streamlit console
* `eval/`: evaluation harness and results
* `tests/`: pytest suite
* `docs/`: architecture, agents, evaluation, details, demo script, report assets

More docs: [architecture](docs/architecture.md) · [agents](docs/agents.md) · [evaluation](docs/evaluation.md) · [details](docs/details.md) · [demo script](docs/demo_script.md)

## Acknowledgements
[LangGraph](https://github.com/langchain-ai/langgraph) and [LangChain](https://github.com/langchain-ai/langchain) for orchestration,
[ChromaDB](https://github.com/chroma-core/chroma) and [rank_bm25](https://github.com/dorianbrown/rank_bm25) for retrieval,
[Groq](https://groq.com/) and the gpt-oss models for inference, [Streamlit](https://streamlit.io/) and [FastAPI](https://fastapi.tiangolo.com/),
and [danluu/post-mortems](https://github.com/danluu/post-mortems) for the public postmortem collection (credit to Dan Luu and its contributors).
