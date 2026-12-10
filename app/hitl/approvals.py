"""Human-in-the-loop payloads and decision normalisation.

Interrupt payload types:
  question  -> {"type": "question", "question": str}                 resume: {"text": str}
  approval  -> {"type": "approval", "kind": "action"|"status_update", ...}
               resume: {"decision": "approve"|"reject"|"modify", "params"?: dict, "message"?: str, "note"?: str}
               or      {"decision": "message", "text": str}   (free-text instruction, e.g. a new constraint)
"""
from __future__ import annotations

import re

CONSTRAINT_BLOCKS = {"no_restarts": {"restart_service"}, "no_rollbacks": {"rollback_deploy"},
                     "no_scaling": {"scale_service"}, "no_flag_changes": {"set_feature_flag"}}
_NEG = r"(no|don'?t|do not|avoid|without|never|stop|not allowed|forbid\w*|freeze)"
_KW = {"no_restarts": r"restart\w*|reboot\w*|bounce\w*", "no_rollbacks": r"roll ?back\w*|revert\w*",
       "no_scaling": r"scal\w*", "no_flag_changes": r"flag\w*"}


def normalize(decision) -> dict:
    if isinstance(decision, str):
        d = decision.strip().lower()
        if d in ("approve", "approved", "yes", "y", "ok"):
            return {"decision": "approve"}
        if d in ("reject", "rejected", "no", "n"):
            return {"decision": "reject"}
        return {"decision": "message", "text": decision}
    if not isinstance(decision, dict):
        return {"decision": "reject", "note": "unrecognised response"}
    d = dict(decision)
    d["decision"] = str(d.get("decision", "message")).lower()
    return d


def rule_constraints(text: str) -> list[str]:
    t = text.lower()
    out = []
    for cid, kw in _KW.items():
        if re.search(rf"{_NEG}\b[^.]{{0,30}}\b({kw})", t) or re.search(rf"\b({kw})\b[^.]{{0,20}}\b(not allowed|forbidden|prohibited)", t):
            out.append(cid)
    return out


def parse_constraints(text: str) -> list[str]:
    """Rule-based extraction, unioned with the LLM's when a real model is configured."""
    from app import llm
    from app.agents import prompts
    rules = rule_constraints(text)
    data, _ = llm.complete_json(prompts.CONSTRAINTS, text, {"constraints": rules})
    got = [c for c in (data.get("constraints") or []) if c in CONSTRAINT_BLOCKS] if isinstance(data, dict) else []
    return sorted(set(rules) | set(got))


# ----------------------------------------------------------------------------- modify / human-typed actions
import re as _re  # noqa: E402

_TARGET = _re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")
_VERSION = _re.compile(r"^v?[0-9][\w.\-]{0,30}$")
_FLAG_VALUE = _re.compile(r"^[\w.\-]{1,40}$")


def validate_action(action: str, target: str, params: dict | None = None) -> dict:
    """Validate a human-modified or human-typed action against the allowed set. Returns the cleaned
    {action, target, params} or raises ValueError with a message safe to show in the UI."""
    from app.tools.actions import ACTIONS, INT_RANGE, PARAM_TYPES
    if action not in ACTIONS:
        raise ValueError(f"unknown action '{action}'. Allowed: {', '.join(sorted(ACTIONS))}")
    if not isinstance(target, str) or not _TARGET.match(target):
        raise ValueError(f"invalid target {target!r} (letters, digits, '.', '_', '-' only)")
    allowed = ACTIONS[action]["params"]
    clean: dict = {}
    for k, v in (params or {}).items():
        if k not in allowed:
            raise ValueError(f"'{action}' does not take parameter '{k}' (allowed: {allowed or 'none'})")
        kind = PARAM_TYPES.get(k, "str")
        if kind == "int":
            try:
                iv = int(v)
            except (TypeError, ValueError):
                raise ValueError(f"parameter '{k}' must be an integer, got {v!r}")
            lo, hi = INT_RANGE[k]
            if not lo <= iv <= hi:
                raise ValueError(f"parameter '{k}' must be between {lo} and {hi}")
            clean[k] = iv
        elif kind == "version":
            if not _VERSION.match(str(v)):
                raise ValueError(f"parameter '{k}' must look like v1.2.3, got {v!r}")
            clean[k] = str(v)
        elif kind == "flag":
            if isinstance(v, bool):
                clean[k] = v
            elif str(v).lower() in ("true", "false"):
                clean[k] = str(v).lower() == "true"
            elif _FLAG_VALUE.match(str(v)):
                clean[k] = str(v)
            else:
                raise ValueError(f"parameter '{k}' must be true/false or a simple word, got {v!r}")
    return {"action": action, "target": target, "params": clean}


def parse_action_text(text: str) -> dict:
    """Free-text fallback: `<action> <target> key=value ...`. Validated like the dropdowns. Raises ValueError."""
    m = _re.match(r"^\s*(\w+)\s+(\S+)((?:\s+\w+=\S+)*)\s*$", text or "")
    if not m:
        raise ValueError("expected: <action> <target> [key=value ...], e.g. scale_service search replicas=8")
    params = dict(_re.findall(r"(\w+)=(\S+)", m.group(3)))
    return validate_action(m.group(1), m.group(2), params)
