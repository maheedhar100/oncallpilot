"""Autonomy levels, enforced in code below the agents (not in prompts).

  suggest_only   : agents may investigate (read-only tools) and *propose*; nothing is executed or posted.
  approve_each   : (default) every production action and status update needs a human approval.
  auto_low_risk  : read-only tools + `clear_cache` run without asking; everything else still needs a human.

Two layers: (1) `decide()` tells Remediation/Scribe whether to ask, auto-approve or only propose;
(2) `check()` is called by the tool registry on every approval-gated tool call and refuses anything the active
level does not allow, including a forged "policy" approval record, so an agent bug or a prompt cannot bypass it.
"""
from __future__ import annotations

import os

LEVELS = ("suggest_only", "approve_each", "auto_low_risk")
DEFAULT = "approve_each"
AUTO_ACTIONS = frozenset({"clear_cache"})  # the only write that auto_low_risk may run without a human
POLICY_APPROVER = "policy:auto_low_risk"

_level: str | None = None


def set_level(level: str | None) -> None:
    global _level
    if level is not None and level not in LEVELS:
        raise ValueError(f"unknown autonomy level {level!r}; choose one of {LEVELS}")
    _level = level


def level() -> str:
    if _level:
        return _level
    env = os.getenv("AUTONOMY_LEVEL", "").strip() or DEFAULT
    return env if env in LEVELS else "suggest_only"  # unknown value in env: fail closed


def decide(kind: str, action: str | None = None) -> str:
    """kind: 'action' | 'status_update'. Returns 'ask' | 'auto' | 'block'."""
    lv = level()
    if lv == "suggest_only":
        return "block"
    if lv == "auto_low_risk" and kind == "action" and action in AUTO_ACTIONS:
        return "auto"
    return "ask"


def policy_approval() -> dict:
    return {"approved": True, "approver": POLICY_APPROVER, "decision": "auto"}


def check(tool: str, args: dict, approval: dict | None) -> dict | None:
    """Registry hook for approval-gated tools. Returns a structured error dict, or None if allowed."""
    lv = level()
    if lv == "suggest_only":
        return {"type": "autonomy_blocked", "retryable": False,
                "message": f"autonomy level 'suggest_only' forbids '{tool}': agents may only propose"}
    approver = (approval or {}).get("approver", "")
    if str(approver).startswith("policy:"):
        allowed = lv == "auto_low_risk" and approver == POLICY_APPROVER and tool == "execute_action" \
            and args.get("action") in AUTO_ACTIONS
        if not allowed:
            return {"type": "autonomy_blocked", "retryable": False,
                    "message": f"policy approval is only valid for {sorted(AUTO_ACTIONS)} under 'auto_low_risk' "
                               f"(got tool={tool}, action={args.get('action')}, level={lv})"}
    return None
