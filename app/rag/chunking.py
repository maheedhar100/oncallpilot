"""Load markdown docs with YAML frontmatter and split them into heading-level chunks."""
from __future__ import annotations

import hashlib
import re
from datetime import date
from pathlib import Path

import yaml

from app import config

STALE_AFTER_DAYS = 540  # docs not reviewed in ~18 months are flagged stale
REFERENCE_DATE = date(2026, 3, 14)  # ShopSim "today"


def load_docs(kb_dir: Path | None = None) -> dict[str, dict]:
    kb_dir = kb_dir or config.KB_DIR
    docs = {}
    for p in sorted(kb_dir.rglob("*.md")):
        text = p.read_text(encoding="utf-8")
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
        if not m:
            continue
        meta = yaml.safe_load(m.group(1)) or {}
        body = m.group(2)
        doc_id = meta.get("doc_id") or p.stem
        reviewed = meta.get("last_reviewed")
        if isinstance(reviewed, str):
            reviewed = date.fromisoformat(reviewed)
        age = (REFERENCE_DATE - reviewed).days if reviewed else None
        meta.update({"doc_id": doc_id, "path": str(p.relative_to(config.ROOT)).replace("\\", "/"),
                     "last_reviewed": str(reviewed) if reviewed else None, "age_days": age,
                     "stale": bool(age is not None and age > STALE_AFTER_DAYS), "body": body})
        docs[doc_id] = meta
    return docs


def chunk_doc(doc: dict) -> list[dict]:
    body = doc["body"]
    parts = re.split(r"\n(?=## )", body)
    chunks = []
    head = parts[0].strip()
    for i, part in enumerate(parts[1:] if len(parts) > 1 else parts):
        heading = part.strip().splitlines()[0].lstrip("# ").strip()
        text = part.strip()
        if i == 0 and len(parts) > 1 and head:
            text = head + "\n" + text
        chunks.append({"id": f"{doc['doc_id']}#{i}", "doc_id": doc["doc_id"], "title": doc.get("title", ""),
                       "section": heading, "text": f"{doc.get('title', '')}\n{text}",
                       "type": doc.get("type", ""), "last_reviewed": doc.get("last_reviewed") or "",
                       "stale": doc["stale"], "services": ",".join(map(str, doc.get("services") or [])),
                       "authority": doc.get("authority", "internal"), "source_url": doc.get("source_url", "")})
    return chunks


def all_chunks(docs: dict[str, dict]) -> list[dict]:
    return [c for d in docs.values() for c in chunk_doc(d)]


def corpus_hash(chunks: list[dict]) -> str:
    h = hashlib.sha256()
    for c in chunks:
        h.update(c["id"].encode()); h.update(c["text"].encode()); h.update(c["authority"].encode())
    return h.hexdigest()[:16]
