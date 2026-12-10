"""Access to ShopSim: over HTTP when SHOPSIM_URL is set, otherwise an in-process instance."""
from __future__ import annotations

import httpx

from app import config
from shopsim.model import ShopSim


class HttpSim:
    def __init__(self, base: str):
        self.c = httpx.Client(base_url=base.rstrip("/"), timeout=4.0)

    def _get(self, path, **params):
        r = self.c.get(path, params={k: v for k, v in params.items() if v is not None})
        r.raise_for_status()
        return r.json()

    def load(self, scenario, seed=7):
        r = self.c.post(f"/scenario/{scenario}", params={"seed": seed}); r.raise_for_status(); return r.json()

    def info(self): return self._get("/state")
    def topology(self): return self._get("/topology")
    def alerts(self): return self._get("/alerts")
    def metrics(self, service, metric, window=60, group_by=None):
        return self._get("/metrics", service=service, metric=metric, window=window, group_by=group_by)
    def logs(self, service, query=None, limit=50): return self._get("/logs", service=service, query=query, limit=limit)
    def deploys(self, service=None, since_minutes=10080): return self._get("/deploys", service=service, since_minutes=since_minutes)
    def ground_truth(self): return self._get("/ground_truth")

    def act(self, action, target, params=None):
        r = self.c.post("/actions", json={"action": action, "target": target, "params": params or {}})
        r.raise_for_status()
        return r.json()


_SIM = None


def get_sim():
    global _SIM
    if _SIM is None:
        url = config.shopsim_url()
        _SIM = HttpSim(url) if url else ShopSim()
    return _SIM


def set_sim(sim) -> None:
    global _SIM
    _SIM = sim
