from app.graph.graph import IncidentSession


def approve_all(p):
    return {"decision": "approve"} if p["type"] == "approval" else {"text": "checkout errors since 15m"}


def test_end_to_end_happy_path_fake_llm():
    s = IncidentSession("bad_deploy")
    st = s.run(approve_all)
    assert s.done and st["phase"] == "closed" and st["resolved"]
    assert st["root_cause"]["id"] == "deploy:checkout:v2.14.0" and st["root_cause"]["confirmed"]
    assert [a["key"] for a in st["actions"]] == ["rollback_deploy:checkout"]
    assert st["hitl_count"] == 2  # action approval + status update approval
    assert st["postmortem"].startswith("# Postmortem") and "[rb-" in st["postmortem"]
    assert all(t["status"] in ("done", "cancelled") for t in st["tasks"])
    assert any(e["type"] == "llm" and e["llm"] == "fake" for e in st["trace"])


def test_red_herring_triggers_replan():
    st = IncidentSession("red_herring_deploy").run(approve_all)
    assert st["root_cause"]["id"] == "saturation:inventory"
    assert any(r["reason"] == "hypothesis_refuted" for r in st["replans"])
    assert not any(a["key"] == "rollback_deploy:inventory" for a in st["actions"])


def test_rejection_and_constraint_replans():
    n = {"a": 0}

    def resp(p):
        if p.get("kind") == "action":
            n["a"] += 1
            if n["a"] == 1:
                return {"decision": "message", "text": "no restarts please"}
        return approve_all(p)

    st = IncidentSession("redis_cache_failure").run(resp)
    assert "no_restarts" in st["constraints"]
    assert [a["key"] for a in st["actions"]] == ["failover_redis:cart-redis"]
    assert any(r["reason"] == "requirement_changed" for r in st["replans"])


def test_conflict_flagged_and_newer_source_used():
    st = IncidentSession("payment_gateway_outage").run(approve_all)
    assert st["conflicts"] and st["conflicts"][0]["preferred"] == "pm-2025-08-payflow-outage"
    assert [a["key"] for a in st["actions"]] == ["set_feature_flag:payments.provider"]


def test_parallel_fan_out_and_sequential_equivalence(monkeypatch):
    par = IncidentSession("red_herring_deploy").run(approve_all)
    fan = [e["summary"] for e in par["trace"] if e["agent"] == "commander" and e["summary"].startswith("FAN-OUT")]
    assert len(fan) >= 2 and any("test_hypothesis" in f for f in fan)
    monkeypatch.setenv("MAX_PARALLEL", "1")
    seq = IncidentSession("red_herring_deploy").run(approve_all)
    assert not [e for e in seq["trace"] if e["summary"].startswith("FAN-OUT")]
    assert seq["root_cause"]["id"] == par["root_cause"]["id"]
    assert [a["key"] for a in seq["actions"]] == [a["key"] for a in par["actions"]]


def test_older_deploy_is_culprit_not_newest():
    st = IncidentSession("two_deploys_older_culprit").run(approve_all)
    assert st["root_cause"]["id"] == "deploy:payments:v4.3.0"
    assert [a["key"] for a in st["actions"]] == ["rollback_deploy:payments"]
    assert any(h["status"] == "refuted" and "inventory" in h["title"] for h in st["hypotheses"])


def test_avoid_list_blocks_rate_limit_on_legit_traffic():
    st = IncidentSession("flash_sale_traffic").run(approve_all)
    assert [a["key"] for a in st["actions"]] == ["scale_service:search"]
    assert "enable_rate_limit" in st["remediation"]["avoid"]


def test_db_hog_is_identified_from_telemetry_not_hardcoded():
    st = IncidentSession("db_pool_analytics_sync").run(approve_all)
    assert st["root_cause"]["id"] == "db_hog:orders-db:analytics-sync"
    assert [a["key"] for a in st["actions"]] == ["pause_job:analytics-sync"]


def test_ablation_no_rag_escalates(monkeypatch):
    from app import config
    config.set_ablations({"no_rag"})
    try:
        st = IncidentSession("bad_deploy").run(lambda p: {"text": "escalate"} if p["type"] == "question" else {"decision": "approve"})
        assert st["phase"] == "needs_human" and not st["actions"]
    finally:
        config.set_ablations(None)


def test_public_postmortems_cited_with_url_as_context_only():
    st = IncidentSession("db_pool_exhaustion").run(approve_all)
    pub = [s for s in st["sources"] if s.get("authority") == "public"]
    assert pub and all(s["source_url"].startswith("http") and s["used_for"] == "public_context" for s in pub)
    assert any("Related public incidents" in m["content"] and pub[0]["source_url"] in m["content"]
               for m in st["messages"] if m.get("agent") == "knowledge")
    assert [a["key"] for a in st["actions"]] == ["pause_job:report-exporter"]  # public docs never drive the action


def test_triage_uses_service_graph_and_scribe_creates_tickets():
    s = IncidentSession("db_pool_exhaustion")
    st = s.run(approve_all)
    inc = st["incident"]
    assert inc["suspected_origin"] == "orders-db" and {"orders-db", "checkout", "web"} <= set(inc["affected_services"])
    assert any(e["agent"] == "triage" and e.get("tool") == "get_service_graph" for e in st["trace"])
    from app.tools.tickets import list_tickets
    rows = list_tickets(s.incident_id)
    assert rows and len(rows) == len(st["tickets"]) and all(r["ref"] in st["postmortem"] for r in rows)
    assert not any(e.get("tool") == "create_ticket" and e["agent"] != "scribe" for e in st["trace"])


def test_autonomy_suggest_only_executes_and_posts_nothing():
    s = IncidentSession("bad_deploy", autonomy_level="suggest_only")
    asked = []
    st = s.run(lambda p: asked.append(p) or approve_all(p))
    assert st["phase"] == "suggested" and not st["resolved"] and not st["actions"]
    assert get_sim_actions() == []
    assert st["proposals"][0]["action"] == "rollback_deploy" and st["proposals"][0]["doc_id"]
    assert not [p for p in asked if p["type"] == "approval"]  # nothing to approve: nothing executes
    assert any("Suggest-only" in m["content"] for m in st["messages"])


def get_sim_actions():
    from app.tools.simclient import get_sim
    return get_sim().info()["actions"]


def test_autonomy_approve_each_is_default_and_asks():
    asked = []
    st = IncidentSession("bad_deploy").run(lambda p: asked.append(p.get("kind")) or approve_all(p))
    assert asked.count("action") == 1 and st["resolved"]


def test_autonomy_auto_low_risk_skips_approval_only_for_clear_cache(monkeypatch):
    from app.agents import remediation as rem
    real_pick = rem.pick

    def pick_cache_first(r, constraints):  # inject a low-risk candidate ahead of the cited ones
        if "cache:cart" not in r.get("tried", []):
            return {"action": "clear_cache", "target": "cart", "params": {}, "rationale": "flush stale entries",
                    "doc_id": "rb-redis-cache", "key": "clear_cache:cart"}
        return real_pick(r, constraints)

    monkeypatch.setattr(rem, "pick", lambda r, c: pick_cache_first(r, c) if "clear_cache:cart" not in r.get("tried", []) else real_pick(r, c))
    asked = []
    st = IncidentSession("redis_cache_failure", autonomy_level="auto_low_risk").run(lambda p: asked.append((p.get("kind"), p.get("action"))) or approve_all(p))
    keys = [a["key"] for a in st["actions"]]
    assert keys[0] == "clear_cache:cart" and ("action", "clear_cache") not in asked  # ran with no human prompt
    assert any(a == "restart_service" or a == "failover_redis" for k, a in asked if k == "action")  # risky one asked
    assert st["resolved"] and any(e["type"] == "hitl" and "auto-approved by policy" in e["summary"] for e in st["trace"])


def test_modify_can_change_action_target_and_params():
    def resp(p):
        if p.get("kind") == "action":
            return {"decision": "modify", "action": "set_feature_flag", "target": "checkout.discount_engine_v2",
                    "params": {"value": False}}
        return approve_all(p)

    st = IncidentSession("bad_deploy").run(resp)
    assert [a["key"] for a in st["actions"]] == ["set_feature_flag:checkout.discount_engine_v2"] and st["resolved"]
    assert any("MODIFIED action" in e["summary"] for e in st["trace"])


def test_invalid_modification_is_not_executed():
    n = {"a": 0}

    def resp(p):
        if p.get("kind") == "action":
            n["a"] += 1
            if n["a"] == 1:
                return {"decision": "modify", "action": "rm_rf", "target": "everything"}
        return approve_all(p)

    st = IncidentSession("bad_deploy").run(resp)
    assert not any(a["action"] == "rm_rf" for a in st["actions"])
    assert any(r["reason"] == "approval_rejected" and "invalid modification" in r["detail"] for r in st["replans"])
    assert st["resolved"]  # recovers with the next cited option


# ---------------------------------------------------------------------------------------------- Critic
HALLUCINATION = ("Approximately 12,000 customers were affected for 47 minutes. The team also restarted orders-db and rolled back "
                 "checkout v2.15.1 as described in [pm-2025-03-db-pool-restart].")


def patch_postmortem_llm(monkeypatch, first, after_revision):
    from app import llm as llm_mod
    from app.agents import prompts
    calls = []

    def fake(system, prompt, fallback):
        if system == prompts.SCRIBE_PM:
            revised = "UNSUPPORTED" in prompt
            calls.append("revised" if revised else "first")
            out = after_revision if revised else first
            return (fallback if out is None else out), {"llm": "fake"}
        return fallback, {"llm": "fake"}

    monkeypatch.setattr(llm_mod, "complete", fake)
    return calls


def critic_tasks(st):
    return [t for t in st["tasks"] if t["agent"] == "critic"], [t for t in st["tasks"] if t["kind"] == "postmortem"]


def test_critic_approves_a_supported_postmortem():
    st = IncidentSession("bad_deploy").run(approve_all)
    assert st["critic"]["verdict"] == "approved" and st["critic"]["claims_checked"] > 0 and not st["critic"]["unsupported"]
    crit, pms = critic_tasks(st)
    assert len(crit) == 1 and len(pms) == 1
    assert any(e["agent"] == "critic" and "CRITIC pass 1: verdict=approved" in e["summary"] for e in st["trace"])
    assert not any(r["reason"] == "critic_revision" for r in st["replans"])


def test_critic_sends_unsupported_claims_back_once_and_accepts_the_fix(monkeypatch):
    calls = patch_postmortem_llm(monkeypatch, first=HALLUCINATION, after_revision=None)  # None -> supported fallback text
    st = IncidentSession("bad_deploy").run(approve_all)
    assert calls == ["first", "revised"]
    assert [h["verdict"] for h in st["critic"]["history"]] == ["revise", "approved_after_revision"]
    kinds = {u["type"] for u in st["critic"]["history"][0]["unsupported"]}
    assert {"number", "version", "action", "identifier", "citation"} <= kinds
    assert "12,000" not in st["postmortem"] and "v2.15.1" not in st["postmortem"]
    assert any(r["reason"] == "critic_revision" for r in st["replans"])
    crit, pms = critic_tasks(st)
    assert len(crit) == 2 and len(pms) == 2
    assert any("Critic sent unsupported claims back" in e["summary"] for e in st["trace"] if e["agent"] == "scribe")
    assert any("verdict=revise" in e["summary"] for e in st["trace"] if e["agent"] == "critic")


def test_critic_revision_happens_only_once_then_flags(monkeypatch):
    calls = patch_postmortem_llm(monkeypatch, first=HALLUCINATION, after_revision=HALLUCINATION)
    st = IncidentSession("bad_deploy").run(approve_all)
    assert calls == ["first", "revised"]  # exactly one revision, never a loop
    assert st["critic"]["verdict"] == "flagged" and st["critic"]["unsupported"]
    crit, pms = critic_tasks(st)
    assert len(crit) == 2 and len(pms) == 2
    assert "Critic: unverified claims remain" in st["postmortem"]
    assert st["phase"] == "closed"
