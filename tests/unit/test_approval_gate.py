from app.tools import registry
from app.tools.simclient import get_sim


def test_execute_action_refuses_without_approval():
    get_sim().load("bad_deploy")
    before = len(get_sim().info()["actions"])
    for approval in (None, {}, {"approved": False}):
        res = registry.call("execute_action", {"action": "rollback_deploy", "target": "checkout"}, approval=approval)
        assert not res["ok"]
        assert res["error"]["type"] == "approval_required"
    assert len(get_sim().info()["actions"]) == before  # nothing reached production
    assert get_sim().alerts()  # still firing


def test_post_status_update_refuses_without_approval():
    res = registry.call("post_status_update", {"incident_id": "INC-T", "status": "x", "message": "m"})
    assert res["error"]["type"] == "approval_required"


def test_execute_action_runs_with_approval():
    get_sim().load("bad_deploy")
    res = registry.call("execute_action", {"action": "rollback_deploy", "target": "checkout",
                                           "params": {"to_version": "v2.13.4"}}, approval={"approved": True})
    assert res["ok"], res
    assert get_sim().alerts() == []


def test_all_side_effect_tools_are_gated():
    gated = {n for n, s in registry.specs().items() if s.approval_required}
    assert gated == {"execute_action", "post_status_update"}
