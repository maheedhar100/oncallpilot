import pytest

from app.hitl import autonomy
from app.tools import registry
from app.tools.simclient import get_sim

HUMAN = {"approved": True, "approver": "human"}


def act(action="rollback_deploy", target="checkout", approval=HUMAN, **params):
    return registry.call("execute_action", {"action": action, "target": target, "params": params}, approval=approval)


def test_default_is_approve_each():
    assert autonomy.level() == "approve_each"
    assert autonomy.decide("action", "rollback_deploy") == "ask" and autonomy.decide("action", "clear_cache") == "ask"
    assert autonomy.decide("status_update") == "ask"


def test_set_level_validates_and_env_fails_closed(monkeypatch):
    with pytest.raises(ValueError):
        autonomy.set_level("yolo")
    monkeypatch.setenv("AUTONOMY_LEVEL", "yolo")
    assert autonomy.level() == "suggest_only"


def test_suggest_only_blocks_everything_even_with_human_approval():
    autonomy.set_level("suggest_only")
    get_sim().load("bad_deploy")
    assert autonomy.decide("action", "clear_cache") == "block" and autonomy.decide("status_update") == "block"
    for res in (act(to_version="v2.13.4"), act("clear_cache", "cart"),
                registry.call("post_status_update", {"incident_id": "I", "status": "s", "message": "m"}, approval=HUMAN)):
        assert not res["ok"] and res["error"]["type"] == "autonomy_blocked"
    assert get_sim().info()["actions"] == [] and get_sim().alerts()


def test_approve_each_requires_human_and_rejects_forged_policy_approval():
    get_sim().load("bad_deploy")
    assert act("clear_cache", "cart", approval=None)["error"]["type"] == "approval_required"
    forged = act("clear_cache", "cart", approval=autonomy.policy_approval())
    assert forged["error"]["type"] == "autonomy_blocked"
    assert act("clear_cache", "cart")["ok"]  # real human approval works
    assert act(to_version="v2.13.4")["ok"]


def test_auto_low_risk_runs_only_clear_cache_without_human():
    autonomy.set_level("auto_low_risk")
    get_sim().load("bad_deploy")
    assert autonomy.decide("action", "clear_cache") == "auto"
    for a in ("rollback_deploy", "restart_service", "scale_service", "pause_job", "set_feature_flag", "failover_redis",
              "failover_gateway", "enable_rate_limit"):
        assert autonomy.decide("action", a) == "ask"
    assert autonomy.decide("status_update") == "ask"
    assert act("clear_cache", "cart", approval=autonomy.policy_approval())["ok"]
    # the policy approval cannot be reused for anything else (tool-level enforcement)
    for res in (act(approval=autonomy.policy_approval(), to_version="v2.13.4"),
                registry.call("post_status_update", {"incident_id": "I", "status": "s", "message": "m"},
                              approval=autonomy.policy_approval())):
        assert res["error"]["type"] == "autonomy_blocked"
    assert act(to_version="v2.13.4")["ok"]  # a human can still approve a risky action


def test_read_only_tools_work_in_every_mode():
    for lv in autonomy.LEVELS:
        autonomy.set_level(lv)
        assert registry.call("get_active_alerts")["ok"]
        assert registry.call("query_logs", {"service": "checkout"})["ok"]


# ---- modify-action validation (shared by the dropdown UI, the free-text fallback and the backend)
from app.hitl.approvals import parse_action_text, validate_action  # noqa: E402


def test_validate_action_accepts_and_coerces():
    assert validate_action("scale_service", "search", {"replicas": "8"}) == {"action": "scale_service", "target": "search", "params": {"replicas": 8}}
    assert validate_action("set_feature_flag", "payments.provider", {"value": "zenpay"})["params"] == {"value": "zenpay"}
    assert validate_action("set_feature_flag", "x", {"value": "FALSE"})["params"] == {"value": False}
    assert validate_action("rollback_deploy", "checkout", {"to_version": "v2.13.4"})["params"] == {"to_version": "v2.13.4"}


@pytest.mark.parametrize("args", [("rm_rf", "checkout", {}), ("restart_service", "../etc", {}), ("restart_service", "a b", {}),
                                  ("scale_service", "search", {"replicas": 0}), ("scale_service", "search", {"replicas": "many"}),
                                  ("scale_service", "search", {"replicas": 5000}), ("pause_job", "x", {"replicas": 2}),
                                  ("rollback_deploy", "checkout", {"to_version": "; drop"}), ("set_feature_flag", "f", {"value": "a b!"})])
def test_validate_action_rejects(args):
    with pytest.raises(ValueError):
        validate_action(*args)


def test_free_text_fallback_is_validated():
    assert parse_action_text("scale_service search replicas=8")["params"] == {"replicas": 8}
    for bad in ("", "scale_service", "restart checkout", "drop table users", "scale_service search replicas=lots", "pause_job x; rm -rf"):
        with pytest.raises(ValueError):
            parse_action_text(bad)
