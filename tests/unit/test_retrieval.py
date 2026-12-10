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


def test_public_docs_are_indexed_with_source_url_and_lowest_priority():
    r = get_retriever()
    public = [d for d in r.docs.values() if d.get("authority") == "public"]
    assert len(public) > 100 and all(d["source_url"].startswith("http") for d in public)
    res = r.search("config change outage marketing campaign traffic spike autoscaling", k=8)
    pub_hits = [h for h in res["hits"] if h["authority"] == "public"]
    assert pub_hits and all(h["source_url"].startswith("http") for h in pub_hits)
    # an incident-specific query still ranks internal runbooks above public stories
    top = r.search("orders-db connection pool exhausted report-exporter", k=3)["hits"]
    assert top[0]["authority"] == "internal"


def test_public_source_never_wins_a_conflict():
    from app.agents.knowledge import _auth
    r = get_retriever()
    pub = next(d for d in r.docs if d.startswith("pub-"))
    assert _auth(r, pub) > _auth(r, "rb-payments-gateway")
