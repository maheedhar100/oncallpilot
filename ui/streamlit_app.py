"""OnCallPilot Incident Console.  Run: python -m streamlit run ui/streamlit_app.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import config, llm  # noqa: E402
from app.graph.graph import IncidentSession  # noqa: E402
from shopsim.scenarios import SCENARIOS  # noqa: E402

st.set_page_config(page_title="OnCallPilot — Incident Console", page_icon="🚨", layout="wide")
AVATAR = {"triage": "🩺", "commander": "🎖️", "investigator": "🔎", "knowledge": "📚", "remediation": "🛠️",
          "scribe": "✍️"}
FAULT_TOOLS = ["query_logs", "query_metrics", "get_deploy_history", "search_knowledge", "get_active_alerts"]
ss = st.session_state

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("🚨 OnCallPilot")
    names = list(SCENARIOS)
    scen = st.selectbox("Scenario (ShopSim)", names, format_func=lambda n: f"{n} — {SCENARIOS[n].title}")
    vague = st.toggle("Use vague report (tests triage interrupt)", value=False)
    default_report = SCENARIOS[scen].vague_report if vague else SCENARIOS[scen].report
    report = st.text_area("Incident report", value=default_report, height=90, key=f"report_{scen}_{vague}")
    model = st.text_input("LLM_MODEL", value=llm.model_name(), help="'fake' = deterministic scripted path")
    autonomy_level = st.selectbox("Autonomy", ["approve_each", "suggest_only", "auto_low_risk"],
                                  help="suggest_only: propose, never execute. approve_each: human approves every action (default). "
                                       "auto_low_risk: read-only + clear_cache run automatically; everything else asks.")
    st.caption("Fault injection (tool registry)")
    faults = {}
    for t in FAULT_TOOLS:
        mode = st.selectbox(t, ["off", "error", "flaky", "timeout"], key=f"fault_{t}")
        if mode != "off":
            faults[t] = mode
    st.caption(f"ShopSim: {config.shopsim_url() or 'in-process'}")
    start = st.button("▶ Start incident", type="primary", width="stretch")


def run_stream(resume=None):
    """Advance the graph, streaming node updates live into a status box."""
    sess: IncidentSession = ss.sess
    with st.status("Agents working…", expanded=True) as box:
        for node, upd in sess.stream(resume):
            for m in upd.get("messages", []) or []:
                if m.get("role") != "user":
                    st.markdown(f"{AVATAR.get(m.get('agent'), '🤖')} {m['content'][:400]}")
            nt = upd.get("next_task")
            if nt:
                box.update(label=f"Agents working… next: {nt}")
        box.update(label="Waiting for you" if sess.pending else "Done", state="complete", expanded=False)
    st.rerun()


if start:
    llm.set_model(model.strip() or None)
    ss.sess = IncidentSession(scen, report, faults=faults, autonomy_level=autonomy_level)
    ss.pop("streamed", None)
    run_stream()

sess: IncidentSession | None = ss.get("sess")
st.title("Incident Console")
if not sess:
    st.info("Pick a scenario in the sidebar and press **Start incident**, or type a report below.")
    if txt := st.chat_input("Describe the incident…"):
        llm.set_model(model.strip() or None)
        ss.sess = IncidentSession(scen, txt, faults=faults, autonomy_level=autonomy_level)
        run_stream()
    st.stop()

S = sess.state
pending = sess.pending
inc = S.get("incident") or {}
c = st.columns(6)
c[0].metric("Incident", sess.incident_id)
c[1].metric("Phase", S.get("phase", "-"))
c[2].metric("Severity", inc.get("severity") or "-")
c[3].metric("Replans", len(S.get("replans") or []))
c[4].metric("Human decisions", S.get("hitl_count", 0))
c[5].metric("Agent steps", S.get("steps", 0))
if S.get("root_cause"):
    rc = S["root_cause"]
    (st.success if rc.get("confirmed") else st.warning)(
        f"Root cause {'(confirmed by verification)' if rc.get('confirmed') else '(leading hypothesis)'}: "
        f"**{rc['title']}** — `{rc['id']}`")
if S.get("proposals"):
    for p_ in S["proposals"]:
        st.info(f"🛑 **Suggest-only proposal (not executed):** `{p_['action']} {p_['target']} {p_['params'] or ''}` "
                f"[{p_.get('doc_id')}] — {p_.get('rationale', '')}")
st.caption(f"Autonomy: `{sess.autonomy or 'approve_each'}`")
if S.get("constraints"):
    st.caption("Active constraints: " + ", ".join(f"`{x}`" for x in S["constraints"]))

tabs = st.tabs(["💬 Console", "📋 Plan", "🧠 Hypotheses", "⏱️ Trace", "📚 Sources", "📝 Postmortem"])

# ------------------------------------------------------------------ console
with tabs[0]:
    for m in S.get("messages", []):
        if m.get("role") == "user":
            st.chat_message("user").markdown(m["content"])
        else:
            st.chat_message("assistant", avatar=AVATAR.get(m.get("agent"), "🤖")).markdown(m["content"])
    if pending:
        with st.container(border=True):
            if pending["type"] == "question":
                st.markdown(f"**❓ {pending.get('agent', '').title()} needs input**\n\n{pending['question']}")
                with st.form("q"):
                    ans = st.text_input("Answer")
                    if st.form_submit_button("Send", type="primary") and ans:
                        run_stream({"text": ans})
            elif pending.get("kind") == "action":
                st.markdown(f"**🛠️ Approval required — production action** (risk: `{pending.get('risk')}`)")
                st.code(f"{pending['action']} {pending['target']} {json.dumps(pending.get('params') or {})}")
                st.markdown(f"*Why:* {pending.get('rationale', '')}  \n*Hypothesis:* {pending.get('hypothesis')}  \n"
                            f"*Citations:* {', '.join('[' + x + ']' for x in pending.get('citations', [])) or 'none'}")
                b = st.columns([1, 1, 2])
                if b[0].button("✅ Approve", type="primary", width="stretch"):
                    run_stream({"decision": "approve"})
                with b[1].popover("❌ Reject", width="stretch"):
                    note = st.text_input("Reason (optional)", key="rej_note")
                    if st.button("Confirm reject"):
                        run_stream({"decision": "reject", "note": note})
                with b[2].popover("✏️ Modify action", width="stretch"):
                    from app.hitl.approvals import parse_action_text, validate_action
                    from app.tools.actions import ACTIONS, INT_RANGE, PARAM_TYPES, known_targets
                    acts = sorted(ACTIONS)
                    sel_action = st.selectbox("Action", acts, index=acts.index(pending["action"]) if pending["action"] in acts else 0,
                                              key=f"mod_action_{sess.incident_id}")
                    targets = known_targets()
                    if pending["target"] not in targets:
                        targets = [pending["target"]] + targets
                    sel_target = st.selectbox("Target", targets, index=targets.index(pending["target"]),
                                              key=f"mod_target_{sess.incident_id}")
                    same = sel_action == pending["action"]
                    params_in: dict = {}
                    for pname in ACTIONS[sel_action]["params"]:
                        default = (pending.get("params") or {}).get(pname) if same else None
                        key = f"mod_p_{sess.incident_id}_{sel_action}_{pname}"
                        if PARAM_TYPES.get(pname) == "int":
                            lo, hi = INT_RANGE[pname]
                            params_in[pname] = st.number_input(pname, min_value=lo, max_value=hi,
                                                               value=int(default) if default else lo, step=1, key=key)
                        elif PARAM_TYPES.get(pname) == "flag":
                            txt = st.text_input(f"{pname} (true / false / word)", value="" if default is None else str(default).lower(), key=key)
                            if txt.strip():
                                params_in[pname] = txt.strip()
                        else:
                            txt = st.text_input(pname, value="" if default is None else str(default), key=key)
                            if txt.strip():
                                params_in[pname] = txt.strip()
                    if st.button("Approve with changes", key="mod_go"):
                        try:
                            v = validate_action(sel_action, sel_target, params_in)
                            run_stream({"decision": "modify", **v})
                        except ValueError as err:
                            st.error(str(err))
                    st.caption("Fallback: type it")
                    free = st.text_input("action target key=value …", key=f"mod_free_{sess.incident_id}",
                                         placeholder="scale_service search replicas=8")
                    if st.button("Approve typed action", key="mod_free_go") and free:
                        try:
                            run_stream({"decision": "modify", **parse_action_text(free)})
                        except ValueError as err:
                            st.error(str(err))
                st.caption("Or type an instruction in the chat box (e.g. “no restarts — we're at peak”) to change requirements.")
            else:  # status update approval
                st.markdown("**✍️ Approval required — status update to #incidents**")
                msg_txt = st.text_area("Message", value=pending.get("message", ""), key="su_msg", height=120)
                b = st.columns(3)
                if b[0].button("✅ Post", type="primary", width="stretch"):
                    edited = msg_txt != pending.get("message", "")
                    run_stream({"decision": "modify", "message": msg_txt} if edited else {"decision": "approve"})
                if b[1].button("❌ Don't post", width="stretch"):
                    run_stream({"decision": "reject"})
    if txt := st.chat_input("Message the incident team…"):
        if pending and pending["type"] == "question":
            run_stream({"text": txt})
        elif pending and pending.get("kind") == "action":
            run_stream({"decision": "message", "text": txt})
        elif pending:
            sess.inject_message(txt)
            st.rerun()
        else:
            sess.inject_message(txt)
            st.toast("Noted. Start a new incident to act on it." if sess.done else "Queued for the Commander.")
            st.rerun()

# ------------------------------------------------------------------ plan
with tabs[1]:
    tasks = S.get("tasks") or []
    if tasks:
        df = pd.DataFrame([{"id": t["id"], "agent": t["agent"], "task": t["label"], "deps": ",".join(t["deps"]),
                            "priority": t["priority"], "status": t["status"]} for t in tasks])
        st.dataframe(df, hide_index=True, width="stretch")
    st.subheader("Replans")
    for r in S.get("replans") or []:
        st.markdown(f"- **v{r['plan_version']}** `{r['reason']}` — {r['detail']}")
    if not S.get("replans"):
        st.caption("No replans yet.")

# ------------------------------------------------------------------ hypotheses
with tabs[2]:
    hs = S.get("hypotheses") or []
    icon = {"open": "⚪", "testing": "🟡", "supported": "🟢", "confirmed": "✅", "refuted": "❌", "inconclusive": "❔"}
    for h in hs:
        with st.expander(f"{icon.get(h['status'], '')} {h['id']} — {h['title']}  ·  prior {h['prior']}  ·  "
                         f"score {h['score'] if h['score'] is not None else '–'}  ·  {h['status']}",
                         expanded=h["status"] in ("supported", "confirmed", "refuted")):
            for e in h.get("evidence") or ["(not tested yet)"]:
                st.markdown(f"- {e}")
    if not hs:
        st.caption("Hypothesis board is built after context gathering.")

# ------------------------------------------------------------------ trace
with tabs[3]:
    tr = S.get("trace") or []
    if tr:
        agents = sorted({e["agent"] for e in tr})
        pick = st.multiselect("Agents", agents, default=agents)
        df = pd.DataFrame([{"#": i, "time": e["ts"], "agent": e["agent"], "task": e.get("task"), "type": e["type"],
                            "ok": str(e.get("ok", "")), "attempts": str(e.get("attempts", "")), "ms": str(e.get("latency_ms", "")),
                            "event": e["summary"]} for i, e in enumerate(tr) if e["agent"] in pick])
        st.dataframe(df, hide_index=True, width="stretch", height=520)

# ------------------------------------------------------------------ sources
with tabs[4]:
    for cf in S.get("conflicts") or []:
        st.warning(f"**Source conflict:** {cf['detail']}. Preferred **[{cf['preferred']}]** — {cf['reason']}")
    seen = set()
    from app.rag.retriever import get_retriever
    for s_ in S.get("sources") or []:
        if s_["chunk_id"] in seen:
            continue
        seen.add(s_["chunk_id"])
        stale = " ⚠️ STALE" if s_.get("stale") else ""
        with st.expander(f"[{s_['doc_id']}] {s_['title']} — {s_['section']}{stale} · used for {s_['used_for']}"):
            st.caption(f"{s_.get('authority', 'internal')} · last reviewed {s_.get('last_reviewed')} · rrf {s_.get('rrf')} · "
                       f"bm25 {s_.get('bm25')} · vec_sim {s_.get('vec_sim')}")
            if s_.get("source_url"):
                st.markdown(f"Source: {s_['source_url']}")
            st.markdown(get_retriever().by_id.get(s_["chunk_id"], {}).get("text", ""))
    if not seen:
        st.caption("No sources cited yet.")

# ------------------------------------------------------------------ postmortem
with tabs[5]:
    for su in S.get("status_updates") or []:
        st.info(f"Posted status update: {su['message']}")
    cr = S.get("critic")
    if cr:
        n_bad = len(cr.get("unsupported", []))
        label = {"approved": "✅ Critic approved the postmortem", "approved_after_revision": "✅ Critic approved after one revision",
                 "revise": "↩️ Critic requested a revision", "flagged": "⚠️ Critic flagged unsupported claims"}.get(cr["verdict"], cr["verdict"])
        (st.warning if cr["verdict"] == "flagged" else st.success)(f"{label} ({cr['claims_checked']} claims checked, pass {cr['pass']})")
        for h_ in cr.get("history", []):
            for u_ in h_["unsupported"]:
                st.caption(f"pass {h_['pass']}: [{u_['type']}] {u_['claim']} — {u_['reason']}")
    if S.get("tickets"):
        st.markdown("**Follow-up tickets created by the Scribe**")
        st.dataframe(pd.DataFrame([{k: t[k] for k in ("ref", "title", "priority", "owner", "status")} for t in S["tickets"]]),
                     hide_index=True, width="stretch")
    if S.get("postmortem"):
        dl = st.columns(2)
        dl[0].download_button("⬇ Download Markdown", S["postmortem"], file_name=f"{sess.incident_id}.md", mime="text/markdown")
        docx = (S.get("postmortem_files") or {}).get("docx")
        if docx and Path(docx).exists():
            dl[1].download_button("⬇ Download Word (.docx)", Path(docx).read_bytes(), file_name=f"{sess.incident_id}.docx",
                                  mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        st.markdown(S["postmortem"])
    else:
        st.caption("The Scribe drafts the postmortem after the incident is resolved.")
