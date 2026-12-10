from app.agents.critic import extract_and_check, review

STATE = {
    "report": "Checkout is throwing 5xx errors", "incident": {"title": "checkout 5xx error rate above 2% for 10m", "alerts": [
        {"id": "A-101", "summary": "checkout 5xx error rate above 2% for 10m", "threshold": 2.0, "started_at": "2026-03-14T14:16:00Z"}],
        "deploys": [{"service": "checkout", "version": "v2.14.0", "previous_version": "v2.13.4", "change": "Discount engine v2", "minutes_ago": 18}]},
    "hypotheses": [{"id": "H1", "title": "Deploy checkout v2.14.0 introduced a fault", "score": 1.0,
                    "evidence": ["error_rate anomaly onset 2026-03-14T14:14:00Z (16m ago); deploy v2.14.0 18m ago",
                                 "17 ERROR/WARN log lines tagged version=v2.14.0"]}],
    "root_cause": {"id": "deploy:checkout:v2.14.0", "title": "Deploy checkout v2.14.0 introduced a fault", "evidence": ["17 ERROR/WARN log lines"]},
    "actions": [{"action": "rollback_deploy", "target": "checkout", "params": {"to_version": "v2.13.4"}, "ok": True,
                 "verification": "A-101 cleared; error_rate=0.31 (threshold 2.0)"}],
    "sources": [{"doc_id": "rb-checkout-errors", "title": "Runbook: Checkout elevated 5xx error rate"}],
    "replans": [], "steps": 8, "hitl_count": 2,
}


def check(text, **over):
    return extract_and_check(text, {**STATE, **over})[0]


def test_supported_summary_has_no_findings():
    ok = ("Checkout v2.14.0 raised the 5xx error rate; the deploy was rolled back and error_rate recovered to 0.31 against a threshold "
          "of 2.0 [rb-checkout-errors]. 17 log lines carried the new version.")
    assert check(ok) == []


def test_unsupported_claims_are_flagged_by_type():
    bad = check("Roughly 12,000 customers were affected for 47 minutes. The checkout v2.15.1 build was also rolled back and "
                "orders-db was restarted. See [pm-2025-03-db-pool-restart].")
    kinds = {(b["type"], b["claim"].lower()) for b in bad}
    assert ("version", "v2.15.1") in kinds
    assert any(t == "number" and "12,000" in c for t, c in kinds) and any(t == "number" and "47" in c for t, c in kinds)
    assert ("action", "restart") in kinds
    assert ("identifier", "orders-db") in kinds
    assert ("citation", "[pm-2025-03-db-pool-restart]") in kinds
    assert not any(t == "action" and c == "rollback" for t, c in kinds)  # the rollback really happened


def test_claimed_action_that_never_ran_is_unsupported():
    assert [b["claim"] for b in check("The service was rolled back.", actions=[])] == ["rollback"]


def test_negated_or_recommended_actions_are_not_claims():
    assert check("We did not restart checkout. Restarting would not have helped and should be avoided.") == []


def test_review_verdicts_follow_pass_number():
    md = "# P\n\n## Summary\nAbout 900 customers were hit.\n\n## Impact\nx\n\n## Root cause\n`deploy:checkout:v2.14.0`\n"
    assert review({**STATE, "postmortem": md}, 1)["verdict"] == "revise"
    assert review({**STATE, "postmortem": md}, 2)["verdict"] == "flagged"
    clean = md.replace("About 900 customers were hit.", "Checkout v2.14.0 failed and was rolled back.")
    assert review({**STATE, "postmortem": clean}, 1)["verdict"] == "approved"
    assert review({**STATE, "postmortem": clean}, 2)["verdict"] == "approved_after_revision"
    wrong_rc = clean.replace("deploy:checkout:v2.14.0", "dependency:x:y")
    assert any(u["type"] == "root_cause" for u in review({**STATE, "postmortem": wrong_rc}, 1)["unsupported"])
