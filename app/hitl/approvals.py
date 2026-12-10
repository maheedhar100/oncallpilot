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
