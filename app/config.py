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


def shopsim_url() -> str | None:
    return os.getenv("SHOPSIM_URL") or None


def fault_inject_env() -> str:
    return os.getenv("FAULT_INJECT", "")


def max_parallel() -> int:
    """Max read-only tasks the Commander fans out per step via LangGraph Send (1 = sequential)."""
    return max(1, int(os.getenv("MAX_PARALLEL", "3")))


RAG_MIN_SIMILARITY = float(os.getenv("RAG_MIN_SIMILARITY", "0.30"))
RAG_MIN_BM25 = float(os.getenv("RAG_MIN_BM25", "3.0"))
