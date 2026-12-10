import pytest

from shopsim.model import ShopSim

FIXES = {
    "bad_deploy": [("rollback_deploy", "checkout", {"to_version": "v2.13.4"}),
                   ("set_feature_flag", "checkout.discount_engine_v2", {"value": False})],
    "db_pool_exhaustion": [("pause_job", "report-exporter", {})],
    "payment_gateway_outage": [("set_feature_flag", "payments.provider", {"value": "zenpay"})],
    "redis_cache_failure": [("failover_redis", "cart-redis", {}), ("restart_service", "cart-redis", {})],
    "red_herring_deploy": [("enable_rate_limit", "inventory", {"rps_per_client": 50}),
                           ("scale_service", "inventory", {"replicas": 12})],
}
WRONG = {
    "bad_deploy": ("restart_service", "checkout", {}),
    "db_pool_exhaustion": ("restart_service", "checkout", {}),
    "payment_gateway_outage": ("failover_gateway", "legacy-gw", {}),
    "redis_cache_failure": ("restart_service", "cart", {}),
    "red_herring_deploy": ("rollback_deploy", "inventory", {}),
}


def latest(sim, alert):
    return sim.metrics(alert["service"], alert["metric"], window=3)["points"][-1]["v"]


@pytest.mark.parametrize("scenario", list(FIXES))
def test_correct_fix_recovers(scenario):
    for action, target, params in FIXES[scenario]:
        sim = ShopSim(scenario)
        alert = sim.alerts()[0]
        assert alert["status"] == "firing"
        assert sim.act(action, target, params)["ok"]
        assert sim.alerts() == [], f"{action} {target} should resolve {scenario}"
        base = sim.metrics(alert["service"], alert["metric"])["baseline"]
        assert abs(latest(sim, alert) - base) <= abs(base) * 0.1 + 0.5
        key = f"{action}:{target}"
        assert key in sim.ground_truth()["acceptable_remediations"]


@pytest.mark.parametrize("scenario", list(WRONG))
def test_wrong_or_harmful_fix_does_not_recover(scenario):
    sim = ShopSim(scenario)
    alert = sim.alerts()[0]
    before = latest(sim, alert)
    action, target, params = WRONG[scenario]
    sim.act(action, target, params)
    assert sim.alerts(), "wrong fix must not clear alerts"
    if scenario == "db_pool_exhaustion":  # restart makes it worse
        assert sim.worsened_at is not None
        assert len(sim.alerts()) > 2
        assert sim.metrics("checkout", "error_rate", window=1)["points"][-1]["v"] > 25
    else:
        assert latest(sim, alert) == pytest.approx(before, rel=0.15)


def test_stale_runbook_action_errors():
    sim = ShopSim("payment_gateway_outage")
    res = sim.act("failover_gateway", "legacy-gw")
    assert not res["ok"] and "decommissioned" in res["error"]


def test_parameter_conditions_matter():
    sim = ShopSim("payment_gateway_outage")
    sim.act("set_feature_flag", "payments.provider", {"value": "payflow"})
    assert sim.alerts()
