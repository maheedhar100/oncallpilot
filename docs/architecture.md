# OnCallPilot architecture

OnCallPilot is a multi-agent incident responder built on LangGraph. A deterministic Commander owns the plan; specialist
agents do the work; every production-changing or customer-facing action waits for a human.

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

## Control flow

1. **Triage** structures the report (service, symptom, severity), reads active alerts and, if it cannot tell what is
   affected, calls `interrupt()` to ask the human.
2. **Commander** runs after every agent. It folds the last result into state, applies replan rules, then the scheduler
   picks the next ready task: the lowest `(priority, seq)` among pending tasks whose dependencies are done. No LLM is
   involved in scheduling, so the same state always yields the same step.
3. Workers return a `last_result` and go back to the Commander. The graph ends when the Commander has nothing to schedule.

## Replan triggers

| Trigger | Commander reaction |
|---|---|
| `hypothesis_refuted` | mark refuted, test the next hypothesis |
| `tool_failure` | re-test the hypothesis with fallback evidence (metrics + sandboxed analysis) |
| `verification_failed` | executed action did not clear the alert (or made it worse): try the next cited option or refute the hypothesis |
| `approval_rejected` | human rejected: pick the next cited option |
| `requirement_changed` | new constraint such as "no restarts": cancel pending remediation and re-pick under the constraint |

## Safety properties

- `execute_action` and `post_status_update` refuse to run without an approval record (enforced in the registry, not in the agents).
- Retrieval below threshold returns "insufficient guidance"; Remediation then asks the human instead of improvising.
- Runbooks carry `last_reviewed`; Knowledge flags conflicts between sources and prefers the newer one.
- The Critic verifies postmortem claims (versions, numbers, action verbs, identifiers, citations) against recorded evidence; unsupported claims go back to the Scribe once, then are flagged.
- `run_analysis` runs in an AST-checked, isolated subprocess with a hard timeout.
