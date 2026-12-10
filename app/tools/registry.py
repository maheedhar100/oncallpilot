"""Tool registry: timeouts, bounded retries, structured errors, approval gates, fault injection.

Every tool call returns a ToolResult dict:
  {tool, args, ok, data, error: {type, message, retryable} | None, attempts, latency_ms}

FAULT_INJECT (env, or set_faults() at runtime) e.g. "query_logs:error,query_metrics:flaky"
  error   -> every attempt fails (retryable)        -> call fails after retries
  flaky   -> first attempt of each call fails        -> recovered by retry
  timeout -> attempt exceeds the tool timeout        -> call fails after retries
"""
from __future__ import annotations

import concurrent.futures as cf
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from app import config


class ToolError(Exception):
    def __init__(self, type_: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.type = type_
        self.message = message
        self.retryable = retryable


@dataclass
class ToolSpec:
    name: str
    fn: Callable[..., Any]
    description: str
    timeout_s: float = 5.0
    retries: int = 2
    approval_required: bool = False
    tags: list[str] = field(default_factory=list)


_REGISTRY: dict[str, ToolSpec] = {}
_RUNTIME_FAULTS: dict[str, str] | None = None
_POOL = cf.ThreadPoolExecutor(max_workers=8, thread_name_prefix="tool")


def register(name: str, description: str, timeout_s: float = 5.0, retries: int = 2,
             approval_required: bool = False):
    def deco(fn):
        _REGISTRY[name] = ToolSpec(name, fn, description, timeout_s, retries, approval_required)
        return fn
    return deco


def specs() -> dict[str, ToolSpec]:
    _ensure_loaded()
    return dict(_REGISTRY)


def parse_faults(s: str) -> dict[str, str]:
    out = {}
    for part in (s or "").split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def set_faults(faults: dict[str, str] | None) -> None:
    """Override FAULT_INJECT at runtime (UI toggles, eval). None -> fall back to env."""
    global _RUNTIME_FAULTS
    _RUNTIME_FAULTS = dict(faults) if faults is not None else None


def active_faults() -> dict[str, str]:
    return dict(_RUNTIME_FAULTS) if _RUNTIME_FAULTS is not None else parse_faults(config.fault_inject_env())


_LOADED = False


def _ensure_loaded():
    global _LOADED
    if not _LOADED:
        _LOADED = True
        from app.tools import actions, analysis, comms, knowledge, postmortem, telemetry, tickets  # noqa: F401


def call(name: str, args: dict | None = None, approval: dict | None = None) -> dict:
    _ensure_loaded()
    args = dict(args or {})
    t0 = time.perf_counter()
    res: dict = {"tool": name, "args": args, "ok": False, "data": None, "error": None, "attempts": 0}
    spec = _REGISTRY.get(name)
    if spec is None:
        res["error"] = {"type": "unknown_tool", "message": f"no tool named '{name}'", "retryable": False}
        return _finish(res, t0)
    if spec.approval_required and not (approval and approval.get("approved")):
        res["error"] = {"type": "approval_required",
                        "message": f"'{name}' changes production or notifies customers; human approval required",
                        "retryable": False}
        return _finish(res, t0)
    if spec.approval_required:
        from app.hitl import autonomy
        err = autonomy.check(name, args, approval)
        if err:
            res["error"] = err
            return _finish(res, t0)
    fault = active_faults().get(name)
    for attempt in range(1, spec.retries + 2):
        res["attempts"] = attempt
        try:
            if fault == "error":
                raise ToolError("injected_fault", f"{name}: upstream unavailable (injected fault)", retryable=True)
            if fault == "flaky" and attempt == 1:
                raise ToolError("injected_fault", f"{name}: transient 502 (injected flaky fault)", retryable=True)
            fut = _POOL.submit(_run, spec, args, fault)
            res["data"] = fut.result(timeout=spec.timeout_s)
            res["ok"] = True
            res["error"] = None
            break
        except cf.TimeoutError:
            res["error"] = {"type": "timeout", "message": f"{name} exceeded {spec.timeout_s}s", "retryable": True}
        except ToolError as e:
            res["error"] = {"type": e.type, "message": e.message, "retryable": e.retryable}
            if not e.retryable:
                break
        except (TypeError, ValueError, KeyError) as e:
            res["error"] = {"type": "bad_request", "message": f"{type(e).__name__}: {e}", "retryable": False}
            break
        except Exception as e:  # network errors etc.
            res["error"] = {"type": "tool_exception", "message": f"{type(e).__name__}: {e}", "retryable": True}
        if attempt <= spec.retries:
            time.sleep(0.05 * attempt)
    return _finish(res, t0)


def _run(spec: ToolSpec, args: dict, fault: str | None):
    if fault == "timeout":
        time.sleep(spec.timeout_s + 0.2)
    return spec.fn(**args)


def _finish(res: dict, t0: float) -> dict:
    res["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return res
