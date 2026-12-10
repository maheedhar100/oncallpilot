"""ShopSim HTTP API. Run: python -m uvicorn shopsim.main:app --port 8001"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from shopsim.model import ShopSim
from shopsim.scenarios import SCENARIOS

app = FastAPI(title="ShopSim", version="1.0")
sim = ShopSim()


class ActionIn(BaseModel):
    action: str
    target: str
    params: dict = {}


@app.get("/health")
def health():
    return {"ok": True, **sim.info()}


@app.get("/scenarios")
def scenarios():
    return [{"name": s.name, "title": s.title, "report": s.report} for s in SCENARIOS.values()]


@app.post("/scenario/{name}")
def load(name: str, seed: int = 7):
    try:
        return sim.load(name, seed)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.get("/topology")
def topology():
    return sim.topology()


@app.get("/alerts")
def alerts():
    return sim.alerts()


@app.get("/metrics")
def metrics(service: str, metric: str, window: int = 60, group_by: str | None = None):
    try:
        return sim.metrics(service, metric, window, group_by)
    except KeyError as e:
        raise HTTPException(404, str(e))


@app.get("/logs")
def logs(service: str, query: str | None = None, limit: int = 50):
    return sim.logs(service, query, limit)


@app.get("/deploys")
def deploys(service: str | None = None, since_minutes: int = 10080):
    return sim.deploys(service, since_minutes)


@app.post("/actions")
def act(a: ActionIn):
    return sim.act(a.action, a.target, a.params)


@app.get("/ground_truth")
def ground_truth():
    """For the evaluation harness only; agents never call this."""
    return sim.ground_truth()


@app.get("/state")
def state():
    return sim.info()
