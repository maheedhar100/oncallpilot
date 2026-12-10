"""Download danluu/post-mortems and split it into one KB document per entry.

    python scripts/fetch_public_postmortems.py [--limit N] [--rebuild-index] [--src PATH_OR_URL]

Each entry in the source README looks like  `[Company](https://source.url). One-paragraph summary.`  under a category
heading. Output: kb/postmortems/public/pub-<company>-<hash>.md with frontmatter
(authority: public, company, category, source_url). These documents are the lowest-priority source: retrieval
down-weights them and conflict resolution never prefers them over an internal doc.

Source: https://github.com/danluu/post-mortems (a community-curated list; credit in README.md).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "kb" / "postmortems" / "public"
URL = "https://raw.githubusercontent.com/danluu/post-mortems/master/README.md"
SKIP_SECTIONS = {"table of contents", "other lists of postmortems", "analysis", "contributors"}
ENTRY = re.compile(r"^\[(?P<company>[^\]]+)\]\((?P<url>https?://[^)\s]+)\)\.?\s*(?P<summary>.*)$", re.S)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:30] or "x"


def load(src: str) -> str:
    if src.startswith("http"):
        r = httpx.get(src, timeout=30, follow_redirects=True)
        r.raise_for_status()
        return r.text
    return Path(src).read_text(encoding="utf-8")


def parse(md: str) -> list[dict]:
    entries, category, cur = [], None, None

    def flush():
        nonlocal cur
        if cur:
            m = ENTRY.match(" ".join(cur["lines"]).strip())
            if m and cur["category"]:
                entries.append({"company": m["company"].strip(), "url": m["url"], "category": cur["category"],
                                "summary": re.sub(r"\s+", " ", m["summary"]).strip()})
        cur = None

    for line in md.splitlines():
        if line.startswith("## "):
            flush()
            name = line[3:].strip()
            category = None if name.lower() in SKIP_SECTIONS else name
        elif line.startswith("["):
            flush()
            cur = {"category": category, "lines": [line.strip()]}
        elif cur and line.strip() and not line.startswith(("#", "<")):
            cur["lines"].append(line.strip())
        elif not line.strip():
            flush()
    flush()
    return [e for e in entries if len(e["summary"]) > 40]


def write_docs(entries: list[dict]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("pub-*.md"):
        old.unlink()
    for e in entries:
        did = f"pub-{slug(e['company'])}-{hashlib.sha1(e['url'].encode()).hexdigest()[:6]}"
        esc = lambda s: s.replace('"', "'")
        text = (f"---\ndoc_id: {did}\ntitle: \"Public postmortem: {esc(e['company'])} ({esc(e['category'])})\"\n"
                f"type: postmortem\nauthority: public\ncompany: \"{esc(e['company'])}\"\ncategory: \"{esc(e['category'])}\"\n"
                f"source_url: {e['url']}\nservices: []\n---\n"
                f"# {e['company']} — {e['category']}\n\n{e['summary']}\n\nSource: {e['url']}\n")
        (OUT / f"{did}.md").write_text(text, encoding="utf-8")
    return len(entries)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=URL, help="URL or local path of the README")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--rebuild-index", action="store_true")
    a = ap.parse_args()
    entries = parse(load(a.src))
    if a.limit:
        entries = entries[: a.limit]
    n = write_docs(entries)
    cats = sorted({e["category"] for e in entries})
    print(f"wrote {n} public postmortem docs to {OUT} (categories: {', '.join(cats)})")
    if a.rebuild_index:
        sys.path.insert(0, str(ROOT))
        from app.rag.chunking import all_chunks, load_docs
        from app.rag.index import get_collection
        docs = load_docs()
        chunks = all_chunks(docs)
        print(f"index rebuilt: {get_collection(chunks, rebuild=True).count()} chunks from {len(docs)} docs")


if __name__ == "__main__":
    main()
