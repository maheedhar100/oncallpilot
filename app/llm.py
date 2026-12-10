"""LLM access via LangChain init_chat_model(LLM_MODEL). LLM_MODEL=fake -> scripted, deterministic path.

Every call site passes a deterministic `fallback`; in fake mode the fallback IS the scripted output, and in
real mode it is used when the provider errors or times out (the trace records which happened).
"""
from __future__ import annotations

import json
import re
import threading

from app import config

_MODEL = None
_MODEL_NAME: str | None = None
_OVERRIDE: str | None = None
_LOCK = threading.Lock()


def set_model(name: str | None) -> None:
    """Override LLM_MODEL for this process (eval / UI)."""
    global _OVERRIDE, _MODEL, _MODEL_NAME
    with _LOCK:
        _OVERRIDE = name
        _MODEL, _MODEL_NAME = None, None


def model_name() -> str:
    return _OVERRIDE or config.llm_model()


def is_fake() -> bool:
    return model_name().lower() == "fake"


def _get():
    global _MODEL, _MODEL_NAME
    name = model_name()
    with _LOCK:
        if _MODEL is None or _MODEL_NAME != name:
            from langchain.chat_models import init_chat_model
            _MODEL = init_chat_model(name, temperature=0, timeout=30, max_retries=2)
            _MODEL_NAME = name
        return _MODEL


def complete(system: str, prompt: str, fallback: str) -> tuple[str, dict]:
    if is_fake():
        return fallback, {"llm": "fake"}
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        out = _get().invoke([SystemMessage(content=system), HumanMessage(content=prompt)])
        text = out.content if isinstance(out.content, str) else str(out.content)
        return text.strip() or fallback, {"llm": model_name()}
    except Exception as e:
        return fallback, {"llm": "error", "error": f"{type(e).__name__}: {str(e)[:200]}"}


def complete_json(system: str, prompt: str, fallback: dict) -> tuple[dict, dict]:
    if is_fake():
        return fallback, {"llm": "fake"}
    text, meta = complete(system + "\nRespond with a single JSON object and nothing else.", prompt, "")
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return fallback, {**meta, "llm": meta.get("llm") if meta.get("llm") == "error" else "unparseable"}
    try:
        return json.loads(m.group(0)), meta
    except json.JSONDecodeError:
        return fallback, {**meta, "llm": "unparseable"}
