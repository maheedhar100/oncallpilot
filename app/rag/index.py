"""Chroma vector index with Chroma's DEFAULT embedding function (ONNX MiniLM, no torch).

python -m app.rag.index --rebuild
"""
from __future__ import annotations

import argparse
import logging

from app import config
from app.rag.chunking import all_chunks, corpus_hash, load_docs

log = logging.getLogger(__name__)
COLLECTION = "oncallpilot_kb"


def get_collection(chunks: list[dict], rebuild: bool = False):
    """Return a Chroma collection in sync with `chunks`, or raise if Chroma/embeddings are unavailable."""
    import chromadb
    from chromadb.utils import embedding_functions

    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    ef = embedding_functions.DefaultEmbeddingFunction()
    h = corpus_hash(chunks)
    if not rebuild:
        try:
            col = client.get_collection(COLLECTION, embedding_function=ef)
            if (col.metadata or {}).get("corpus_hash") == h and col.count() == len(chunks):
                return col
        except Exception:
            pass
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    col = client.create_collection(COLLECTION, embedding_function=ef,
                                   metadata={"hnsw:space": "cosine", "corpus_hash": h})
    col.add(ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks],
            metadatas=[{k: c[k] for k in ("doc_id", "title", "section", "type", "last_reviewed", "stale", "services", "authority", "source_url")}
                       for c in chunks])
    log.info("indexed %d chunks", len(chunks))
    return col


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()
    docs = load_docs()
    chunks = all_chunks(docs)
    col = get_collection(chunks, rebuild=a.rebuild)
    print(f"{len(docs)} docs, {len(chunks)} chunks, collection count={col.count()} at {config.CHROMA_DIR}")
