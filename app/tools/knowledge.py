"""Knowledge-base search (hybrid BM25 + vector, RRF)."""
from __future__ import annotations

from app.tools.registry import register


@register("search_knowledge", "Hybrid search over runbooks, postmortems and SLOs; returns cited chunks.", timeout_s=30, retries=1)
def search_knowledge(query: str, k: int = 5) -> dict:
    from app import config
    if "no_rag" in config.ablations():
        return {"query": query, "mode": "ablated", "insufficient": True, "hits": [], "best_vec_sim": None,
                "best_bm25": 0.0, "message": "knowledge base disabled (ablation no_rag)"}
    from app.rag.retriever import get_retriever
    return get_retriever().search(query, k=k)
