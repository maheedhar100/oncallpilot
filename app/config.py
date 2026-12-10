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


def llm_model() -> str:
    return os.getenv("LLM_MODEL", "groq:llama-3.3-70b-versatile").strip() or "fake"


def shopsim_url() -> str | None:
    return os.getenv("SHOPSIM_URL") or None


def fault_inject_env() -> str:
    return os.getenv("FAULT_INJECT", "")


RAG_MIN_SIMILARITY = float(os.getenv("RAG_MIN_SIMILARITY", "0.30"))
RAG_MIN_BM25 = float(os.getenv("RAG_MIN_BM25", "3.0"))
