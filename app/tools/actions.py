"""Approval-gated production actions."""
from __future__ import annotations

from app.tools.registry import ToolError, register
from app.tools.simclient import get_sim

ACTIONS: dict[str, dict] = {
    "rollback_deploy": {"desc": "Roll a service back to a previous version", "params": ["to_version"]},
    "restart_service": {"desc": "Rolling restart of a service or datastore", "params": []},
    "scale_service": {"desc": "Change replica count", "params": ["replicas"]},
    "pause_job": {"desc": "Pause a batch/cron job and release its resources", "params": []},
    "set_feature_flag": {"desc": "Set a feature flag value", "params": ["value"]},
    "failover_redis": {"desc": "Promote a Redis replica to primary", "params": []},
    "failover_gateway": {"desc": "Route payments to another gateway", "params": []},
    "clear_cache": {"desc": "Flush an application cache (low risk, reversible)", "params": []},
    "enable_rate_limit": {"desc": "Per-client rate limit at the edge", "params": ["rps_per_client"]},
}


PARAM_TYPES = {"to_version": "version", "replicas": "int", "rps_per_client": "int", "value": "flag"}
INT_RANGE = {"replicas": (1, 100), "rps_per_client": (1, 100000)}
EXTRA_TARGETS = ["report-exporter", "analytics-sync", "checkout.discount_engine_v2", "payments.provider", "legacy-gw"]


def known_targets() -> list[str]:
    """Services/datastores from the topology plus known jobs and flags: what the UI offers in the dropdown."""
    try:
        topo = get_sim().topology()
        names = set(topo["dependencies"]) | {d for ds in topo["dependencies"].values() for d in ds}
    except Exception:
        names = set()
    return sorted(names | set(EXTRA_TARGETS))


@register("execute_action", "Execute a remediation action against production (requires approval).",
          timeout_s=6, retries=0, approval_required=True)
def execute_action(action: str, target: str, params: dict | None = None) -> dict:
    if action not in ACTIONS:
        raise ToolError("bad_request", f"unknown action '{action}'. allowed: {sorted(ACTIONS)}")
    res = get_sim().act(action, target, params or {})
    if not res.get("ok"):
        raise ToolError("action_failed", res.get("error", "action failed"), retryable=False)
    return res
