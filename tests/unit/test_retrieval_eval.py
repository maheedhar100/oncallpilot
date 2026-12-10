import json

from eval import retrieval_eval as re_
from app.rag.retriever import get_retriever


def test_labelled_queries_are_valid():
    qs = json.loads(re_.QUERIES.read_text(encoding="utf-8"))
    assert len(qs) >= 20
    docs = get_retriever().docs
    for q in qs:
        assert q["q"].strip() and q["gold"] and all(g in docs for g in q["gold"]), q


def test_rank_docs_modes_and_metrics():
    r = get_retriever()
    for mode in ("bm25", "dense", "hybrid"):
        ranked = r.rank_docs("orders database connection pool exhausted", mode, depth=5)
        assert 0 < len(ranked) <= 5 and len(set(ranked)) == len(ranked)
    assert re_.first_rank(["a", "b", "c"], ["c", "z"]) == 3 and re_.first_rank(["a"], ["z"]) is None
    e = re_.evaluate()
    assert e["summary"]["hybrid"]["recall@5"] >= 0.8 and e["summary"]["hybrid"]["mrr"] >= e["summary"]["bm25"]["mrr"] - 0.1
