"""Central configuration (env + .env)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)

DATA_DIR = ROOT / "data"
KB_DIR = ROOT / "kb"
CHROMA_DIR = DATA_DIR / "chroma"
COMMS_LOG = DATA_DIR / "comms_log.jsonl"
POSTMORTEM_DIR = DATA_DIR / "postmortems"


DEFAULT_LLM_MODEL = "groq:openai/gpt-oss-120b"  # the only place the default model name lives (besides .env.example)


def llm_model() -> str:
    return os.getenv("LLM_MODEL", DEFAULT_LLM_MODEL).strip() or DEFAULT_LLM_MODEL


def tickets_db() -> Path:
    return Path(os.getenv("TICKETS_DB") or (DATA_DIR / "tickets.db"))


def shopsim_url() -> str | None:
    return os.getenv("SHOPSIM_URL") or None


def fault_inject_env() -> str:
    return os.getenv("FAULT_INJECT", "")


_ABLATE: set[str] | None = None
KNOWN_ABLATIONS = {"no_rag", "no_replan", "no_conflict", "no_parallel"}


def set_ablations(names) -> None:
    """Runtime override for eval/UI (None -> read ABLATE env)."""
    global _ABLATE
    _ABLATE = None if names is None else set(names)


def ablations() -> set[str]:
    if _ABLATE is not None:
        return set(_ABLATE)
    return {x.strip() for x in os.getenv("ABLATE", "").split(",") if x.strip()}


def max_parallel() -> int:
    """Max read-only tasks the Commander fans out per step via LangGraph Send (1 = sequential)."""
    return 1 if "no_parallel" in ablations() else max(1, int(os.getenv("MAX_PARALLEL", "3")))


RAG_MIN_SIMILARITY = float(os.getenv("RAG_MIN_SIMILARITY", "0.30"))
RAG_MIN_BM25 = float(os.getenv("RAG_MIN_BM25", "3.0"))
