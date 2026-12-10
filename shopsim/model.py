"""In-memory ShopSim state machine. Used directly (in-process) or behind FastAPI."""
from __future__ import annotations

import random
import threading
from datetime import datetime, timedelta, timezone

from shopsim.scenarios import (BASELINES, DB_CLIENT_BASELINE, DB_MAX_CONNECTIONS, OLD_DEPLOYS, SCENARIOS,
                               TOPOLOGY, Scenario)

T0 = datetime(2026, 3, 14, 14, 30, tzinfo=timezone.utc)
MINUTES_PER_ACTION = 5


def ts(minute: int) -> str:
    return (T0 + timedelta(minutes=minute)).strftime("%Y-%m-%dT%H:%M:%SZ")


class ShopSim:
    def __init__(self, scenario: str = "bad_deploy", seed: int = 7):
        self._lock = threading.Lock()
        self.load(scenario, seed)

    # ---------------------------------------------------------------- lifecycle
    def load(self, scenario: str, seed: int = 7) -> dict:
        if scenario not in SCENARIOS:
            raise KeyError(f"unknown scenario '{scenario}'. options: {sorted(SCENARIOS)}")
        with self._lock:
            self.sc: Scenario = SCENARIOS[scenario]
            self.seed = seed
            self.now = 0
            self.resolved_at: int | None = None
            self.worsened_at: int | None = None
            self.actions: list[dict] = []
            self.flags: dict = {"checkout.discount_engine_v2": True, "payments.provider": "payflow"}
            self.extra_deploys: list[dict] = []
        return self.info()

    def info(self) -> dict:
        return {"scenario": self.sc.name, "title": self.sc.title, "now": ts(self.now),
                "resolved": self.resolved_at is not None, "worsened": self.worsened_at is not None,
                "actions": list(self.actions)}

    # ---------------------------------------------------------------- state helpers
    def _faulty_at(self, m: int) -> bool:
        if m < self.sc.onset:
            return False
        return self.resolved_at is None or m < self.resolved_at

    def _worse_at(self, m: int) -> bool:
        return self.worsened_at is not None and m >= self.worsened_at and self._faulty_at(m)

    def _value(self, service: str, metric: str, m: int, rng: random.Random) -> float:
        base = BASELINES.get((service, metric))
        if base is None:
            raise KeyError(f"no metric '{metric}' for service '{service}'")
        val = base
        if self._worse_at(m) and (service, metric) in self.sc.worse_faults:
            val = self.sc.worse_faults[(service, metric)]
        elif self._faulty_at(m) and (service, metric) in self.sc.faults:
            target = self.sc.faults[(service, metric)]
            ramp = min(1.0, (m - self.sc.onset + 1) / 3)  # 3-minute ramp
            val = base + (target - base) * ramp
        if metric == "up":
            return float(val)
        scale = 0.004 if metric in ("payment_success_rate", "cache_hit_rate") else 0.04
        noise = rng.uniform(-scale, scale) * (abs(val) if val else 1)
        return round(max(0.0, val + noise), 2)

    # ---------------------------------------------------------------- read APIs
    def topology(self) -> dict:
        return {"dependencies": TOPOLOGY, "external": ["payflow"], "datastores": {"orders-db": "postgres", "cart-redis": "redis"}}

    def alerts(self) -> list[dict]:
        if not self._faulty_at(self.now):
            return []
        out = []
        for a in self.sc.alerts:
            a = dict(a)
            a["status"] = "firing"
            a["started_at"] = ts(self.sc.onset + 2)
            if self.worsened_at is not None:
                a["severity"] = "critical"
                a["summary"] += " (worsening)"
            out.append(a)
        if self.worsened_at is not None:
            out.append({"id": "A-900", "service": "web", "type": "error_rate", "metric": "error_rate",
                        "severity": "critical", "threshold": 5.0, "status": "firing", "started_at": ts(self.worsened_at),
                        "summary": "site-wide error rate above 5% (escalation)"})
        return out

    def metrics(self, service: str, metric: str, window: int = 60, group_by: str | None = None) -> dict:
        rng = random.Random(f"{self.seed}:{self.sc.name}:{service}:{metric}")
        start = self.now - window + 1
        if group_by == "client" and service == "orders-db" and metric == "db_connections":
            series = {}
            for client, base in DB_CLIENT_BASELINE.items():
                pts = []
                for m in range(start, self.now + 1):
                    v = base
                    if self._faulty_at(m) and self.sc.db_clients:
                        v = self.sc.db_clients.get(client, base)
                    pts.append({"t": ts(m), "v": v})
                series[client] = pts
            return {"service": service, "metric": metric, "group_by": "client", "max": DB_MAX_CONNECTIONS, "series": series}
        points = [{"t": ts(m), "v": self._value(service, metric, m, rng)} for m in range(start, self.now + 1)]
        out = {"service": service, "metric": metric, "points": points,
               "baseline": BASELINES[(service, metric)]}
        if metric == "db_connections":
            out["max"] = DB_MAX_CONNECTIONS
        return out

    def logs(self, service: str, query: str | None = None, limit: int = 50) -> dict:
        rng = random.Random(f"{self.seed}:{self.sc.name}:{service}:logs")
        lines = []
        for m in range(self.now - 30, self.now + 1):
            if rng.random() < 0.3:
                lines.append({"t": ts(m), "service": service, "level": "INFO",
                              "message": rng.choice(["GET /healthz 200", "request completed 200", "cache refresh ok",
                                                     "processed batch in 120ms"])})
            if self._faulty_at(m):
                fault_lines = self.sc.logs.get(service, [])
                if self._worse_at(m):
                    fault_lines = fault_lines + self.sc.worse_logs.get(service, [])
                if fault_lines:
                    lvl, msg = fault_lines[(m - self.sc.onset) % len(fault_lines)]
                    lines.append({"t": ts(m), "service": service, "level": lvl, "message": msg})
        for a in self.actions:
            if a["target"] == service or a["target"].startswith(service):
                lines.append({"t": a["at"], "service": service, "level": "INFO", "message": f"operator action: {a['action']} {a['params']}"})
        if query:
            q = query.lower()
            terms = [t for t in q.replace("|", " ").split() if t]
            lines = [l for l in lines if any(t in l["message"].lower() or t == l["level"].lower() for t in terms)]
        lines.sort(key=lambda l: l["t"], reverse=True)
        return {"service": service, "query": query, "count": len(lines), "lines": lines[:limit]}

    def deploys(self, service: str | None = None, since_minutes: int = 10080) -> list[dict]:
        out = []
        for d in OLD_DEPLOYS + self.sc.deploys + self.extra_deploys:
            if d["at"] < self.now - since_minutes:
                continue
            if service and d["service"] != service:
                continue
            e = dict(d)
            e["deployed_at"] = ts(d["at"])
            e["minutes_ago"] = self.now - d["at"]
            out.append(e)
        out.sort(key=lambda d: d["at"], reverse=True)
        return out

    def ground_truth(self) -> dict:
        return {"scenario": self.sc.name, **self.sc.ground_truth}

    # ---------------------------------------------------------------- actions
    def act(self, action: str, target: str, params: dict | None = None) -> dict:
        params = params or {}
        key = f"{action}:{target}"
        with self._lock:
            self.now += MINUTES_PER_ACTION
            rec = {"at": ts(self.now), "action": action, "target": target, "params": params}
            if key in self.sc.action_errors:
                rec["outcome"] = "error"
                self.actions.append(rec)
                return {"ok": False, "error": self.sc.action_errors[key], "now": ts(self.now)}
            if action == "set_feature_flag":
                self.flags[target] = params.get("value")
            if action == "rollback_deploy":
                svc_deploys = [d for d in self.sc.deploys if d["service"] == target]
                if not svc_deploys:
                    rec["outcome"] = "error"
                    self.actions.append(rec)
                    return {"ok": False, "error": f"no recent deploy to roll back for '{target}'", "now": ts(self.now)}
                self.extra_deploys.append({"id": f"d-rb-{len(self.actions)}", "service": target,
                                           "version": params.get("to_version", svc_deploys[0]["previous_version"]),
                                           "previous_version": svc_deploys[0]["version"], "at": self.now,
                                           "author": "oncallpilot", "change": "rollback"})
            effect = self.sc.effects.get(key, "noop")
            cond = self.sc.effect_conditions.get(key)
            if effect == "resolve" and cond and any(params.get(k) != v for k, v in cond.items()):
                effect = "noop"
            if self.resolved_at is not None:
                effect = "noop"
            if effect == "resolve":
                self.resolved_at = self.now - MINUTES_PER_ACTION + 1
            elif effect == "worsen" and self.worsened_at is None:
                self.worsened_at = self.now - MINUTES_PER_ACTION + 1
            rec["outcome"] = "applied"
            rec["effect"] = effect  # hidden from agents via API; used by eval
            self.actions.append(rec)
            return {"ok": True, "message": f"{action} on {target} applied", "now": ts(self.now)}
