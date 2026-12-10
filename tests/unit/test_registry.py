from app.tools import registry
from app.tools.registry import parse_faults


def test_parse_faults():
    assert parse_faults("query_logs:error, query_metrics:flaky") == {"query_logs": "error", "query_metrics": "flaky"}


def test_flaky_fault_recovered_by_retry():
    registry.set_faults({"query_logs": "flaky"})
    res = registry.call("query_logs", {"service": "checkout"})
    assert res["ok"] and res["attempts"] == 2


def test_error_fault_fails_after_bounded_retries():
    registry.set_faults({"query_logs": "error"})
    res = registry.call("query_logs", {"service": "checkout"})
    spec = registry.specs()["query_logs"]
    assert not res["ok"]
    assert res["attempts"] == spec.retries + 1
    assert res["error"]["type"] == "injected_fault" and res["error"]["retryable"]


def test_fault_inject_env(monkeypatch):
    registry.set_faults(None)  # fall back to env
    monkeypatch.setenv("FAULT_INJECT", "get_deploy_history:error")
    assert not registry.call("get_deploy_history", {})["ok"]
    assert registry.call("get_active_alerts")["ok"]


def test_timeout_is_structured(monkeypatch):
    spec = registry.specs()["get_topology"]
    monkeypatch.setattr(spec, "timeout_s", 0.2)
    monkeypatch.setattr(spec, "retries", 0)
    registry.set_faults({"get_topology": "timeout"})
    res = registry.call("get_topology")
    assert not res["ok"] and res["error"]["type"] == "timeout"


def test_non_retryable_errors_do_not_retry():
    res = registry.call("query_metrics", {"service": "checkout", "metric": "nope"})
    assert res["attempts"] == 1 and res["error"]["type"] == "not_found"


def test_unknown_tool():
    assert registry.call("rm_rf")["error"]["type"] == "unknown_tool"


def test_sandbox_blocks_escape():
    for code in ["import os\nresult=1", "result = ().__class__", "open('x')", "result = eval('1')"]:
        res = registry.call("run_analysis", {"code": code})
        assert not res["ok"] and res["error"]["type"] in ("sandbox_violation", "bad_request")
    ok = registry.call("run_analysis", {"code": "import statistics\nresult = statistics.mean(data)", "data": [1, 2, 3]})
    assert ok["ok"] and ok["data"]["result"] == 2


def test_get_service_graph_blast_radius():
    res = registry.call("get_service_graph", {"service": "orders-db"})
    assert res["ok"]
    d = res["data"]
    assert {"checkout", "inventory", "payments", "web"} <= set(d["upstream"]) and d["downstream"] == []
    assert registry.call("get_service_graph", {"service": "nope"})["error"]["type"] == "not_found"


def test_create_ticket_is_ungated_and_idempotent():
    spec = registry.specs()["create_ticket"]
    assert not spec.approval_required
    a = registry.call("create_ticket", {"incident_id": "INC-T1", "title": "Add alert"})
    b = registry.call("create_ticket", {"incident_id": "INC-T1", "title": "Add alert"})
    assert a["ok"] and b["ok"] and a["data"]["ref"] == b["data"]["ref"]
    assert registry.call("create_ticket", {"incident_id": "INC-T1", "title": "x", "priority": "P9"})["error"]["type"] == "bad_request"
    from app.tools.tickets import list_tickets
    assert len(list_tickets("INC-T1")) == 1
