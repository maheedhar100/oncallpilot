from app.rag.retriever import get_retriever
from app.tools import registry


def test_hybrid_search_returns_cited_chunks():
    res = get_retriever().search("orders-db connection pool exhausted report-exporter", k=4)
    assert not res["insufficient"]
    hits = res["hits"]
    assert hits and hits[0]["doc_id"] in ("rb-db-connection-pool", "pm-2025-03-db-pool-restart")
    for h in hits:
        assert h["doc_id"] and h["chunk_id"].startswith(h["doc_id"] + "#") and h["rrf"] > 0
    rrf = [h["rrf"] for h in hits]
    assert rrf == sorted(rrf, reverse=True)


def test_rrf_fuses_both_retrievers():
    r = get_retriever()
    res = r.search("payflow 503 gateway failover", k=5)
    if r.mode == "hybrid":
        assert any("bm25" in h and "vec_sim" in h for h in res["hits"])
    assert {"pm-2025-08-payflow-outage", "rb-payments-gateway"} <= {h["doc_id"] for h in res["hits"]}


def test_insufficient_guidance_below_threshold():
    res = registry.call("search_knowledge", {"query": "how do I bake sourdough bread"})
    assert res["ok"] and res["data"]["insufficient"] and res["data"]["hits"] == []


def test_stale_doc_flagged():
    assert get_retriever().doc("rb-payments-gateway")["stale"] is True
    assert get_retriever().doc("pm-2025-08-payflow-outage")["stale"] is False
