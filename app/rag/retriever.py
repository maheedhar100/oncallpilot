"""Hybrid retriever: BM25 (rank_bm25) + Chroma vectors, fused with Reciprocal Rank Fusion.

Returns cited chunks. If neither the best vector similarity nor the best BM25 score clears its threshold,
the result is flagged `insufficient` and callers must say "insufficient guidance" rather than improvise.
"""
from __future__ import annotations

import logging
import re

from rank_bm25 import BM25Okapi

from app import config
from app.rag.chunking import all_chunks, load_docs

log = logging.getLogger(__name__)
RRF_K = 60
PUBLIC_WEIGHT = 0.5  # public postmortems are the lowest-priority source: their fused score is halved
STOP = set("a an the to of and or in on for is are was be with how what do does i we it this that my our at by "
           "from as if when why can should".split())


def tokenize(s: str) -> list[str]:
    toks = re.findall(r"[a-z0-9][a-z0-9_.\-]*[a-z0-9]|[a-z0-9]", s.lower())
    out = []
    for t in toks:
        if t in STOP:
            continue
        out.append(t)
        if "-" in t or "." in t or "_" in t:
            out.extend(p for p in re.split(r"[-._]", t) if p and p not in STOP)
    return out


class Retriever:
    def __init__(self):
        self.docs = load_docs()
        self.chunks = all_chunks(self.docs)
        self.by_id = {c["id"]: c for c in self.chunks}
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in self.chunks])
        self.mode = "hybrid"
        try:
            from app.rag.index import get_collection
            self.col = get_collection(self.chunks)
        except Exception as e:  # offline / embedding model unavailable
            log.warning("vector index unavailable, BM25-only: %s", e)
            self.col = None
            self.mode = "bm25_only"

    def search(self, query: str, k: int = 5, pool: int = 20) -> dict:
        scores = self.bm25.get_scores(tokenize(query))
        bm_rank = sorted(range(len(self.chunks)), key=lambda i: -scores[i])[:pool]
        bm_rank = [i for i in bm_rank if scores[i] > 0]
        fused: dict[str, float] = {}
        info: dict[str, dict] = {}
        for r, i in enumerate(bm_rank):
            cid = self.chunks[i]["id"]
            fused[cid] = fused.get(cid, 0) + 1 / (RRF_K + r + 1)
            info.setdefault(cid, {})["bm25"] = round(float(scores[i]), 3)
            info[cid]["bm25_rank"] = r + 1
        best_sim = None
        if self.col is not None:
            try:
                res = self.col.query(query_texts=[query], n_results=min(pool, len(self.chunks)))
                for r, (cid, dist) in enumerate(zip(res["ids"][0], res["distances"][0])):
                    sim = 1 - float(dist)
                    best_sim = sim if best_sim is None else max(best_sim, sim)
                    fused[cid] = fused.get(cid, 0) + 1 / (RRF_K + r + 1)
                    info.setdefault(cid, {})["vec_sim"] = round(sim, 3)
                    info[cid]["vec_rank"] = r + 1
            except Exception as e:
                log.warning("vector query failed: %s", e)
        for cid in fused:
            if self.by_id[cid].get("authority") == "public":
                fused[cid] *= PUBLIC_WEIGHT
        best_bm25 = float(max(scores)) if len(scores) else 0.0
        sim_ok = best_sim is not None and best_sim >= config.RAG_MIN_SIMILARITY
        bm_ok = best_bm25 >= config.RAG_MIN_BM25
        insufficient = not (sim_ok or bm_ok)
        hits = []
        for cid in sorted(fused, key=lambda c: -fused[c])[:k]:
            c = self.by_id[cid]
            d = self.docs[c["doc_id"]]
            hits.append({"doc_id": c["doc_id"], "chunk_id": cid, "title": c["title"], "section": c["section"],
                         "type": c["type"], "last_reviewed": c["last_reviewed"], "stale": d["stale"],
                         "authority": c.get("authority", "internal"), "source_url": c.get("source_url", ""),
                         "text": c["text"], "rrf": round(fused[cid], 5), **info.get(cid, {})})
        return {"query": query, "mode": self.mode, "insufficient": insufficient,
                "best_vec_sim": round(best_sim, 3) if best_sim is not None else None,
                "best_bm25": round(best_bm25, 3), "hits": [] if insufficient else hits,
                "message": "insufficient guidance in the knowledge base" if insufficient else None}

    def rank_docs(self, query: str, mode: str = "hybrid", depth: int = 20, pool: int = 60) -> list[str]:
        """Ranked unique doc_ids for evaluation: mode = 'bm25' | 'dense' | 'hybrid' (RRF + public down-weighting).
        No threshold gating (that is a separate behaviour, tested elsewhere)."""
        bm_ids: list[str] = []
        if mode in ("bm25", "hybrid"):
            scores = self.bm25.get_scores(tokenize(query))
            order = sorted(range(len(self.chunks)), key=lambda i: -scores[i])[:pool]
            bm_ids = [self.chunks[i]["id"] for i in order if scores[i] > 0]
        vec_ids: list[str] = []
        if mode in ("dense", "hybrid"):
            if self.col is None:
                raise RuntimeError("vector index unavailable")
            vec_ids = self.col.query(query_texts=[query], n_results=min(pool, len(self.chunks)))["ids"][0]
        if mode == "bm25":
            ranked = bm_ids
        elif mode == "dense":
            ranked = vec_ids
        else:
            fused: dict[str, float] = {}
            for ids in (bm_ids, vec_ids):
                for r, cid in enumerate(ids):
                    fused[cid] = fused.get(cid, 0) + 1 / (RRF_K + r + 1)
            for cid in fused:
                if self.by_id[cid].get("authority") == "public":
                    fused[cid] *= PUBLIC_WEIGHT
            ranked = sorted(fused, key=lambda c: -fused[c])
        docs: list[str] = []
        for cid in ranked:
            d = self.by_id[cid]["doc_id"]
            if d not in docs:
                docs.append(d)
            if len(docs) >= depth:
                break
        return docs

    def doc(self, doc_id: str) -> dict | None:
        return self.docs.get(doc_id)


_R: Retriever | None = None


def get_retriever() -> Retriever:
    global _R
    if _R is None:
        _R = Retriever()
    return _R
