"""Read-only observability tools backed by ShopSim."""
from __future__ import annotations

from app.tools.registry import ToolError, register
from app.tools.simclient import get_sim


@register("get_active_alerts", "List currently firing alerts.", timeout_s=4)
def get_active_alerts() -> list[dict]:
    return get_sim().alerts()


@register("query_metrics", "Time series for service/metric over the last N minutes (group_by=client for DB connections).", timeout_s=4)
def query_metrics(service: str, metric: str, window: int = 60, group_by: str | None = None) -> dict:
    try:
        return get_sim().metrics(service, metric, window, group_by)
    except KeyError as e:
        raise ToolError("not_found", str(e), retryable=False)
    except Exception as e:
        if "404" in str(e):
            raise ToolError("not_found", f"no metric {metric} for {service}", retryable=False)
        raise


@register("query_logs", "Search recent logs of a service (space-separated terms, OR semantics).", timeout_s=4)
def query_logs(service: str, query: str | None = None, limit: int = 50) -> dict:
    return get_sim().logs(service, query, limit)


@register("get_deploy_history", "Recent deploys, newest first.", timeout_s=4)
def get_deploy_history(service: str | None = None, since_minutes: int = 120) -> list[dict]:
    return get_sim().deploys(service, since_minutes)


@register("get_topology", "Service dependency map.", timeout_s=4)
def get_topology() -> dict:
    return get_sim().topology()
