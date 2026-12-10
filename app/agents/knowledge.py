"""Knowledge: retrieves runbooks/postmortems, extracts cited remediation candidates, flags source conflicts."""
from __future__ import annotations

from app import config, llm
from app.agents import prompts
from app.graph.events import Tracer, msg

CONFLICT_MIN_AGE_GAP_DAYS = 180
PUBLIC_MIN_SIM = 0.40
AUTHORITY_RANK = {"internal": 0, "public": 1}  # lower wins; public sources never beat internal ones


def _auth(ret, doc_id: str) -> int:
    return AUTHORITY_RANK.get(ret.doc(doc_id).get("authority", "internal"), 0)


def _query_for(h: dict) -> str:
    p = h["params"]
    return {
        "deploy": f"{p.get('service')} errors after deploy {p.get('version')} rollback remediation",
        "dependency": f"{p.get('dep')} {p.get('service')} failure outage remediation failover",
        "db_hog": f"{p.get('db')} connection pool exhausted {p.get('client', '')} job remediation",
        "saturation": f"{p.get('service')} traffic spike saturation cpu rate limit remediation",
    }.get(h["kind"], h["title"])


def _matches(when: dict, h: dict) -> bool:
    if when.get("kind") != h["kind"]:
        return False
    for k in ("service", "dep"):
        if k in when and when[k] != h["params"].get(k):
            return False
    return True


def _render(v, params: dict):
    if isinstance(v, str):
        try:
            return v.format(**params)
        except (KeyError, IndexError):
            return v
    if isinstance(v, dict):
        return {k: _render(x, params) for k, x in v.items()}
    return v


def _source(hit: dict, used_for: str) -> dict:
    return {k: hit.get(k) for k in ("doc_id", "chunk_id", "title", "section", "type", "last_reviewed", "stale", "rrf",
                                    "bm25", "vec_sim", "authority", "source_url")} | {"used_for": used_for}


def context_search(state: dict, task: dict, tr: Tracer) -> dict:
    inc = state["incident"]
    a = inc.get("primary_alert") or {}
    q = f"{a.get('summary', '')} {inc.get('service') or ''} {inc.get('symptom') or ''} diagnosis"
    r = tr.tool("search_knowledge", {"query": q, "k": 40})
    if not r["ok"]:
        return {"status": "failed", "data": {}, "message": "**Knowledge** — search failed; continuing without KB context."}
    if r["data"]["insufficient"]:
        return {"status": "done", "data": {"sources": []},
                "message": "**Knowledge** — insufficient guidance in the knowledge base for this symptom."}
    internal = [h for h in r["data"]["hits"] if h.get("authority") != "public"][:4]
    public = [h for h in r["data"]["hits"] if h.get("authority") == "public"
              and (h.get("vec_sim") or 0) >= PUBLIC_MIN_SIM][:2]  # lowest-priority context, only if actually related
    srcs = [_source(h, "context") for h in internal] + [_source(h, "public_context") for h in public]
    cites = ", ".join(f"[{h['doc_id']}] {h['section']}" for h in internal[:3])
    msg_txt = f"**Knowledge** — relevant docs: {cites}"
    if public:
        msg_txt += ("\n\nRelated public incidents (lowest-priority context, not runbooks): " +
                    "; ".join(f"{h['title'].split(': ', 1)[-1]} — {h['source_url']} [{h['doc_id']}]" for h in public))
    return {"status": "done", "data": {"sources": srcs}, "message": msg_txt}


def remediation_lookup(state: dict, task: dict, tr: Tracer) -> dict:
    from app.rag.retriever import get_retriever
    h = next(x for x in state["hypotheses"] if x["id"] == task["args"]["hypothesis_id"])
    r = tr.tool("search_knowledge", {"query": _query_for(h), "k": 8})
    if not r["ok"]:
        return {"status": "failed", "data": {}, "message": "**Knowledge** — knowledge search failed."}
    res = r["data"]
    if res["insufficient"]:
        tr.decision("insufficient guidance: retrieval below threshold")
        return {"status": "done", "data": {"candidates": [], "insufficient": True, "sources": [], "conflicts": [], "avoid": []},
                "message": "**Knowledge** — insufficient guidance in the knowledge base; a human must choose the action."}
    ret = get_retriever()
    doc_order: list[str] = []
    for hit in res["hits"]:
        if hit["doc_id"] not in doc_order:
            doc_order.append(hit["doc_id"])
    per_doc: dict[str, list[dict]] = {}
    avoid: set[str] = set()
    avoid_src: dict[str, list[str]] = {}
    for did in doc_order:
        d = ret.doc(did)
        for a in d.get("avoid", []) or []:
            avoid.add(a)
            avoid_src.setdefault(a, []).append(did)
        for rem in d.get("remediations", []) or []:
            if _matches(rem.get("when", {}), h):
                per_doc.setdefault(did, []).append({
                    "action": rem["action"], "target": _render(rem["target"], h["params"]),
                    "params": _render(rem.get("params", {}) or {}, h["params"]), "rationale": rem.get("rationale", ""),
                    "doc_id": did, "last_reviewed": d.get("last_reviewed"), "stale": d["stale"]})
    # conflict detection: two docs proposing disjoint action sets for the same hypothesis
    conflicts = []
    docs_with = list(per_doc) if "no_conflict" not in config.ablations() else []
    superseded_docs: set[str] = set()
    for i in range(len(docs_with)):
        for j in range(i + 1, len(docs_with)):
            a, b = docs_with[i], docs_with[j]
            ka = {f"{c['action']}:{c['target']}" for c in per_doc[a]}
            kb = {f"{c['action']}:{c['target']}" for c in per_doc[b]}
            if ka & kb:
                continue
            da, db = ret.doc(a), ret.doc(b)
            gap = abs((da.get("age_days") or 0) - (db.get("age_days") or 0))
            if gap < CONFLICT_MIN_AGE_GAP_DAYS and not (da["stale"] or db["stale"]):
                continue
            newer, older = sorted([a, b], key=lambda d: (_auth(ret, d), ret.doc(d).get("age_days") or 0))
            superseded_docs.add(older)
            conflicts.append({"hypothesis": h["id"], "docs": [newer, older], "preferred": newer, "rejected": older,
                              "detail": f"[{older}] recommends {sorted(ka if older == a else kb)} but newer "
                                        f"[{newer}] recommends {sorted(kb if older == a else ka)}",
                              "reason": f"[{older}] last reviewed {ret.doc(older)['last_reviewed']}"
                                        + (" (stale)" if ret.doc(older)["stale"] else "")
                                        + f"; [{newer}] last reviewed {ret.doc(newer)['last_reviewed']}"})
            tr.decision(f"SOURCE CONFLICT: {conflicts[-1]['detail']} -> prefer [{newer}]")
    # order: non-superseded first, newest doc first, preserve within-doc order; dedupe by action:target
    ordered_docs = sorted(per_doc, key=lambda d: (d in superseded_docs, _auth(ret, d), ret.doc(d).get("age_days") or 0))
    if "no_conflict" in config.ablations():  # naive: trust whatever ranked first in retrieval
        ordered_docs = [d for d in doc_order if d in per_doc]
    cands, seen = [], set()
    for did in ordered_docs:
        for c in per_doc[did]:
            key = f"{c['action']}:{c['target']}"
            if key in seen:
                continue
            seen.add(key)
            c["key"] = key
            c["superseded"] = did in superseded_docs
            c["avoided_by"] = avoid_src.get(c["action"], [])
            cands.append(c)
    used = set(per_doc) | {d for a in avoid for d in avoid_src.get(a, [])}
    srcs = [_source(hit, "remediation") for hit in res["hits"] if hit["doc_id"] in used] or \
           [_source(hit, "remediation") for hit in res["hits"][:3]]
    fb_lines = [f"{c['action']} {c['target']} {c['params'] or ''} [{c['doc_id']}]" +
                (" (superseded)" if c["superseded"] else "") for c in cands]
    fb = ("Recommended: " + "; then ".join(fb_lines) if fb_lines else "No matching remediation in retrieved docs.")
    if conflicts:
        fb += " Conflict: " + " ".join(f"{c['detail']}; preferring the newer source ({c['reason']})." for c in conflicts)
    pub = [hit for hit in res["hits"] if hit.get("authority") == "public"][:2]
    if pub:
        fb += " Related public incidents (lowest-priority context, not runbooks): " + "; ".join(
            f"{h_['title'].split(': ', 1)[-1]} {h_['source_url']} [{h_['doc_id']}]" for h_ in pub) + "."
    if avoid:
        fb += " Avoid: " + ", ".join(f"{a} [{', '.join(avoid_src[a])}]" for a in sorted(avoid)) + "."
    ctx = "\n\n".join(f"[{hit['doc_id']}] ({'PUBLIC, lowest priority, source ' + hit['source_url'] if hit.get('authority') == 'public' else 'internal'}; "
                      f"last_reviewed {hit['last_reviewed']}{', STALE' if hit['stale'] else ''}) "
                      f"{hit['text'][:700]}" for hit in res["hits"][:5])
    text, meta = llm.complete(prompts.KNOWLEDGE, f"Hypothesis: {h['title']}\nCandidate actions: {fb}\n\nDocuments:\n{ctx}", fb)
    tr.llm("guidance synthesis", meta)
    return {"status": "done",
            "data": {"candidates": cands, "insufficient": not cands, "sources": srcs, "conflicts": conflicts,
                     "avoid": sorted(avoid), "summary": text},
            "message": f"**Knowledge** — {text}" + ("\n\n⚠️ **Source conflict flagged:** " +
                                                     " ".join(c["detail"] + f" → using [{c['preferred']}]." for c in conflicts)
                                                     if conflicts else "")}


def knowledge_node(state: dict) -> dict:
    task = next(t for t in state["tasks"] if t["id"] == state["next_task"])
    tr = Tracer("knowledge", task["id"])
    fn = {"context": context_search, "remediation_lookup": remediation_lookup}[task["kind"]]
    out = fn(state, task, tr)
    return {"last_results": [{"task_id": task["id"], "kind": task["kind"], "status": out["status"], "data": out["data"],
                            "failed_tools": tr.failed_tools}],
            "trace": tr.events, "messages": [msg("knowledge", out["message"])], "steps": 1}
