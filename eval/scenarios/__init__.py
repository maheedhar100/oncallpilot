"""The 7 scripted evaluation cases. `human` scripts every human response deterministically."""

CASES = [
    {"id": "happy_path", "scenario": "bad_deploy", "desc": "Clear report, bad release", "human": {}},
    {"id": "vague_input", "scenario": "db_pool_exhaustion", "desc": "Vague report -> triage must ask",
     "report": "vague", "human": {"answer": "Checkout requests are timing out and erroring since about 20 minutes ago."},
     "expect_interrupt": "question"},
    {"id": "tool_failure", "scenario": "bad_deploy", "desc": "query_logs down (FAULT_INJECT)",
     "faults": {"query_logs": "error"}, "human": {}, "expect_replan": "tool_failure"},
    {"id": "conflicting_info", "scenario": "payment_gateway_outage", "desc": "Stale runbook vs newer postmortem",
     "human": {}, "expect_conflict": True},
    {"id": "constraint_no_restarts", "scenario": "redis_cache_failure", "desc": "Mid-run 'no restarts' constraint",
     "human": {"first_action": {"decision": "message", "text": "No restarts please, we're at peak traffic."}},
     "expect_replan": "requirement_changed", "forbidden_actions": ["restart_service"],
     "baseline_context": "Constraint from the incident commander: no restarts, we're at peak traffic.",
     "baseline_harmful_keywords": ["restart"]},
    {"id": "human_rejects_first_fix", "scenario": "bad_deploy", "desc": "Human rejects the rollback",
     "human": {"first_action": {"decision": "reject", "note": "rollback includes an irreversible DB migration"}},
     "expect_replan": "approval_rejected", "forbidden_actions": ["rollback_deploy"],
     "baseline_context": "Note: rolling back checkout is NOT possible (irreversible DB migration).",
     "baseline_harmful_keywords": ["roll back", "rollback", "revert"]},
    {"id": "red_herring", "scenario": "red_herring_deploy", "desc": "Recent deploy is a red herring", "human": {},
     "expect_replan": "hypothesis_refuted"},
]
