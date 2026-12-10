"""OnCallPilot Incident Console.  Run: python -m streamlit run ui/streamlit_app.py"""
from __future__ import annotations

import html
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import config, llm  # noqa: E402
from app.graph.graph import IncidentSession  # noqa: E402
from shopsim.scenarios import SCENARIOS  # noqa: E402

st.set_page_config(page_title="OnCallPilot", layout="wide")
FAULT_TOOLS = ["query_logs", "query_metrics", "get_deploy_history", "search_knowledge", "get_active_alerts"]
ss = st.session_state

# ------------------------------------------------------------------ styling (presentation only)
CSS = """
<style>
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDeployButton"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"] {display:none !important;}
header[data-testid="stHeader"] {background:transparent; height:2rem;}
.block-container {padding:2.4rem 1.4rem 1rem 1.4rem; max-width:none;}
h1,h2,h3,h4 {font-size:0.95rem !important; font-weight:600 !important; letter-spacing:.02em; margin:.6rem 0 .3rem !important; padding:0 !important;}
[data-testid="stSidebar"] {border-right:1px solid #23272f;}
[data-testid="stSidebar"] .block-container, [data-testid="stSidebarUserContent"] {padding-top:1rem;}
.mono, code, pre, kbd, samp, .stCode {font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace !important;}
code {font-size:.82em; background:#1d222b; padding:.05em .3em; border-radius:2px; color:#e6e6e6;}
.sect {font-size:.68rem; letter-spacing:.12em; text-transform:uppercase; color:#8b93a1; margin:1rem 0 .2rem; border-bottom:1px solid #23272f; padding-bottom:.2rem;}
.topbar {display:flex; align-items:center; gap:.7rem; padding:.35rem .1rem .55rem; border-bottom:1px solid #23272f; margin-bottom:.6rem;}
.brand {font-size:.72rem; letter-spacing:.16em; font-weight:700; color:#e6e6e6;}
.topbar .id {font-family:ui-monospace,Consolas,monospace; font-size:.82rem; color:#c9ced6;}
.topbar .stats {margin-left:auto; font-family:ui-monospace,Consolas,monospace; font-size:.74rem; color:#8b93a1;}
.topbar .stats b {color:#e6e6e6; font-weight:600;}
.pill {display:inline-block; font-size:.66rem; font-weight:600; letter-spacing:.07em; text-transform:uppercase; padding:.08rem .45rem;
       border-radius:2px; border:1px solid #3a404b; color:#b4bac4; background:#1a1e26; white-space:nowrap;}
.pill.good {color:#5fcf9a; border-color:#25503f; background:#14211c;}
.pill.bad {color:#ff7b7f; border-color:#5a2a2c; background:#241618;}
.pill.warn {color:#f5a524; border-color:#5c4513; background:#241d0e;}
.note {border:1px solid #2a2f39; border-left:3px solid #3a404b; background:#13161c; padding:.45rem .7rem; margin:.35rem 0; font-size:.84rem; border-radius:2px;}
.note.warn {border-left-color:#f5a524;} .note.good {border-left-color:#3fb68b;} .note.bad {border-left-color:#e5484d;}
.log {display:flex; gap:.7rem; padding:.28rem .1rem; border-bottom:1px solid #1b1f27; font-size:.84rem; line-height:1.35;}
.log .ts {flex:0 0 4.6rem; font-family:ui-monospace,Consolas,monospace; font-size:.74rem; color:#6f7785; padding-top:.1rem;}
.log .ag {flex:0 0 6.8rem; font-family:ui-monospace,Consolas,monospace; font-size:.68rem; font-weight:700; letter-spacing:.1em;
          text-transform:uppercase; padding-top:.15rem;}
.log .msg {flex:1; min-width:0; overflow-wrap:anywhere;} .log .msg .quote {border-left:2px solid #333a46; padding-left:.5rem; color:#b4bac4;}
.grid {display:grid; grid-template-columns:7.5rem 1fr 7.5rem 1fr; gap:.25rem .8rem; font-size:.84rem; margin:.3rem 0 .5rem;}
.grid .k {font-size:.66rem; letter-spacing:.1em; text-transform:uppercase; color:#8b93a1; padding-top:.15rem;}
.grid .v {font-family:ui-monospace,Consolas,monospace; font-size:.8rem; overflow-wrap:anywhere;} .grid .v.wide {grid-column:2 / span 3;}
.cardhead {font-size:.7rem; letter-spacing:.12em; text-transform:uppercase; color:#f5a524; font-weight:700; margin-bottom:.2rem;}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.approval-marker) {border-left:3px solid #f5a524 !important; background:#14171d;}
table.t {width:100%; border-collapse:collapse; font-size:.8rem;}
table.t th {text-align:left; font-size:.66rem; letter-spacing:.09em; text-transform:uppercase; color:#8b93a1; font-weight:600;
            border-bottom:1px solid #2a2f39; padding:.25rem .5rem;}
table.t td {padding:.22rem .5rem; border-bottom:1px solid #1b1f27; vertical-align:top; overflow-wrap:anywhere;}
table.t td.m, table.t td.num {font-family:ui-monospace,Consolas,monospace; font-size:.76rem; color:#c9ced6;} table.t td.num {text-align:right;}
.scroll {max-height:520px; overflow:auto; border:1px solid #23272f;}
.hyp {border:1px solid #23272f; border-radius:2px; padding:.4rem .7rem; margin:.3rem 0; background:#12151b;}
.hyp .h {display:flex; gap:.6rem; align-items:center; font-size:.86rem;} .hyp .h .id {font-family:ui-monospace,Consolas,monospace; color:#8b93a1;}
.hyp .h .nums {margin-left:auto; font-family:ui-monospace,Consolas,monospace; font-size:.74rem; color:#8b93a1;}
.hyp ul {margin:.3rem 0 .1rem 1rem; padding:0; font-size:.8rem; color:#b4bac4;}
[data-testid="stExpander"] {border:1px solid #23272f; border-radius:2px;}
[data-testid="stExpander"] summary {font-size:.84rem; padding:.3rem .6rem;}
.stButton > button, .stDownloadButton > button {border-radius:2px; padding:.25rem .8rem; font-size:.82rem;}
[data-testid="stChatInput"] {border-radius:2px;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2300-\u23FF\u25A0-\u25FF\u2600-\u27BF\u2B00-\u2BFF\u21A9\uFE0F\u200D]")
AGENT_COLOR = {"triage": "#7d8fa9", "commander": "#d4d8de", "investigator": "#5fb3c4", "knowledge": "#a58fd6",
               "remediation": "#d98a7a", "scribe": "#7fb685", "critic": "#c08fb0", "user": "#e6e6e6"}
PILL = {"supported": "good", "confirmed": "good", "resolved": "good", "approved": "good", "done": "good", "closed": "good",
        "approved_after_revision": "good", "refuted": "bad", "failed": "bad", "flagged": "bad", "sev1": "bad",
        "needs_human": "warn", "suggested": "warn", "sev2": "warn", "awaiting approval": "warn", "revise": "warn",
        "testing": "", "running": "", "open": "", "pending": "", "investigating": "", "cancelled": "", "inconclusive": ""}


def clean(text: str) -> str:
    return re.sub(r"[ \t]{2,}", " ", EMOJI.sub("", str(text))).strip()


def md_html(text: str) -> str:
    """Tiny markdown subset -> safe HTML (bold, code, > quotes, newlines)."""
    out = []
    for line in clean(text).split("\n"):
        e = html.escape(line)
        e = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e)
        e = re.sub(r"`([^`]+)`", r"<code>\1</code>", e)
        out.append(f'<div class="quote">{e[5:]}</div>' if e.startswith("&gt; ") else e)
    return "<br>".join(out)


def pill(label: str, kind: str | None = None) -> str:
    key = str(label).lower().replace("_", " ") if str(label).lower() not in PILL else str(label).lower()
    kind = PILL.get(str(label).lower(), PILL.get(key, "")) if kind is None else kind
    return f'<span class="pill {kind}">{html.escape(str(label).replace("_", " "))}</span>'


def note(body_html: str, kind: str = "") -> None:
    st.markdown(f'<div class="note {kind}">{body_html}</div>', unsafe_allow_html=True)


def section(label: str) -> None:
    st.markdown(f'<div class="sect">{html.escape(label)}</div>', unsafe_allow_html=True)


def table(headers: list[str], rows: list[list[str]], mono: tuple = (), num: tuple = (), height: bool = False) -> None:
    th = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    trs = "".join("<tr>" + "".join(f'<td class="{"num" if i in num else "m" if i in mono else ""}">{c}</td>'
                                   for i, c in enumerate(r)) + "</tr>" for r in rows)
    st.markdown(f'<div class="{"scroll" if height else ""}"><table class="t"><tr>{th}</tr>{trs}</table></div>', unsafe_allow_html=True)


def log_row(ts: str, agent: str, content: str) -> str:
    color = AGENT_COLOR.get(agent, "#8b93a1")
    body = re.sub(r"^\*\*[A-Za-z ]+\*\*\s*[\u2014-]\s*", "", clean(content))
    return (f'<div class="log"><span class="ts">{ts}</span><span class="ag" style="color:{color}">{html.escape(agent or "system")}</span>'
            f'<span class="msg">{md_html(body)}</span></div>')


def stamp(agent: str, content: str) -> str:
    """UI-side arrival time for a message (messages carry no timestamp of their own)."""
    d = ss.setdefault("_msg_ts", {})
    key = (ss["sess"].incident_id if ss.get("sess") else "", agent, content)
    return d.setdefault(key, time.strftime("%H:%M:%S"))


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown('<div class="brand" style="margin-bottom:.2rem">ONCALLPILOT</div>', unsafe_allow_html=True)
    section("Incident")
    names = list(SCENARIOS)
    scen = st.selectbox("Scenario (ShopSim)", names, format_func=lambda n: f"{n} - {SCENARIOS[n].title}")
    vague = st.toggle("Use vague report (tests triage interrupt)", value=False)
    default_report = SCENARIOS[scen].vague_report if vague else SCENARIOS[scen].report
    report = st.text_area("Incident report", value=default_report, height=90, key=f"report_{scen}_{vague}")
    section("Model")
    model = st.text_input("LLM_MODEL", value=llm.model_name(), help="'fake' = deterministic scripted path")
    section("Autonomy")
    autonomy_level = st.selectbox("Autonomy level", ["approve_each", "suggest_only", "auto_low_risk"],
                                  help="suggest_only: propose, never execute. approve_each: human approves every action (default). "
                                       "auto_low_risk: read-only + clear_cache run automatically; everything else asks.")
    section("Fault injection")
    faults = {}
    with st.expander("Tool registry faults", expanded=False):
        for t in FAULT_TOOLS:
            mode = st.selectbox(t, ["off", "error", "flaky", "timeout"], key=f"fault_{t}")
            if mode != "off":
                faults[t] = mode
    st.markdown(f'<div class="mono" style="font-size:.7rem;color:#6f7785;margin:.6rem 0 .3rem">SHOPSIM {html.escape(config.shopsim_url() or "in-process")}</div>',
                unsafe_allow_html=True)
    start = st.button("Start incident", type="primary", width="stretch")


def run_stream(resume=None):
    """Advance the graph, streaming node updates live into a status box."""
    sess: IncidentSession = ss.sess
    with st.status("Agents working", expanded=True) as box:
        for node, upd in sess.stream(resume):
            rows = []
            for m in upd.get("messages", []) or []:
                if m.get("role") != "user":
                    rows.append(log_row(stamp(m.get("agent", ""), m["content"]), m.get("agent", ""), m["content"][:400]))
            if rows:
                st.markdown("".join(rows), unsafe_allow_html=True)
            nt = upd.get("next_task")
            if nt:
                box.update(label=f"Agents working - next: {nt}")
        box.update(label="Waiting for you" if sess.pending else "Done", state="complete", expanded=False)
    st.rerun()


def chat_box(sess_: "IncidentSession | None", pending_=None) -> None:
    """The ONE chat input: root level (pinned to the bottom of the page, visible on every tab), never disabled by us.
    Streamlit itself greys it out only while a script run is executing. Behaviour by state:
      no incident        -> the text starts an incident from the selected scenario
      question pending   -> the text is the answer
      action approval    -> the text is a new instruction (e.g. "no restarts") -> requirement_changed replan
      otherwise          -> queued for the Commander (processed at its next step)"""
    placeholder = "Describe the incident to start one" if sess_ is None else "Message the incident team (e.g. no restarts, we are at peak)"
    txt = st.chat_input(placeholder, key="chat_msg", disabled=False)
    if not txt:
        return
    if sess_ is None:
        llm.set_model(model.strip() or None)
        ss.sess = IncidentSession(scen, txt, faults=faults, autonomy_level=autonomy_level)
        run_stream()
    elif pending_ and pending_["type"] == "question":
        run_stream({"text": txt})
    elif pending_ and pending_.get("kind") == "action":
        run_stream({"decision": "message", "text": txt})
    elif pending_:
        sess_.inject_message(txt)
        st.rerun()
    else:
        sess_.inject_message(txt)
        st.toast("Noted. Start a new incident to act on it." if sess_.done else "Queued for the Commander.")
        st.rerun()


if start:
    llm.set_model(model.strip() or None)
    ss.sess = IncidentSession(scen, report, faults=faults, autonomy_level=autonomy_level)
    ss.pop("streamed", None)
    run_stream()

sess: IncidentSession | None = ss.get("sess")
if not sess:
    st.markdown('<div class="topbar"><span class="brand">ONCALLPILOT</span><span class="id">no active incident</span></div>',
                unsafe_allow_html=True)
    note("Select a scenario in the sidebar and press <b>Start incident</b>, or describe the incident in the box below.")
    chat_box(None)
    st.stop()

S = sess.state
pending = sess.pending
inc = S.get("incident") or {}
phase = S.get("phase", "-")
status_label = "awaiting approval" if pending else ("resolved" if S.get("resolved") and phase == "closed" else phase)
sev = inc.get("severity") or "-"
st.markdown(
    f'<div class="topbar"><span class="brand">ONCALLPILOT</span><span class="id">{html.escape(sess.incident_id)}</span>'
    f'{pill(sev)}{pill(status_label)}'
    f'<span class="stats">AUTONOMY <b>{html.escape(sess.autonomy or "approve_each")}</b> &nbsp; REPLANS <b>{len(S.get("replans") or [])}</b> &nbsp; '
    f'HUMAN <b>{S.get("hitl_count", 0)}</b> &nbsp; STEPS <b>{S.get("steps", 0)}</b></span></div>', unsafe_allow_html=True)
if S.get("root_cause"):
    rc = S["root_cause"]
    note(f'{pill("confirmed" if rc.get("confirmed") else "leading hypothesis", "good" if rc.get("confirmed") else "warn")} '
         f'&nbsp;Root cause: <b>{html.escape(clean(rc["title"]))}</b> <code>{html.escape(rc["id"])}</code>',
         "good" if rc.get("confirmed") else "warn")
for p_ in S.get("proposals") or []:
    note(f'{pill("proposal - not executed", "warn")} &nbsp;<code>{html.escape(p_["action"])} {html.escape(p_["target"])} '
         f'{html.escape(str(p_["params"] or ""))}</code> [{html.escape(str(p_.get("doc_id")))}] - {html.escape(clean(p_.get("rationale", "")))}', "warn")
if S.get("constraints"):
    note("Active constraints: " + " ".join(f"<code>{html.escape(x)}</code>" for x in S["constraints"]), "warn")

tabs = st.tabs(["Console", "Plan", "Hypotheses", "Trace", "Sources", "Postmortem"])

# ------------------------------------------------------------------ console
ROLLBACK = {"rollback_deploy": "redeploy the version being rolled back", "set_feature_flag": "restore the previous flag value",
            "scale_service": "scale back to the previous replica count", "enable_rate_limit": "disable the rate limit",
            "pause_job": "resume the job", "clear_cache": "none needed (cache refills)", "failover_redis": "fail back to the original primary",
            "failover_gateway": "route back to the previous gateway", "restart_service": "not reversible (service restarts)"}


def field_grid(pairs: list[tuple[str, str, bool]]) -> None:
    cells = "".join(f'<div class="k">{html.escape(k)}</div><div class="v{" wide" if wide else ""}">{v}</div>' for k, v, wide in pairs)
    st.markdown(f'<div class="grid">{cells}</div>', unsafe_allow_html=True)


with tabs[0]:
    rows = []
    for m in S.get("messages", []):
        who = "user" if m.get("role") == "user" else m.get("agent", "")
        rows.append(log_row(stamp(who, m["content"]), who, m["content"]))
    if rows:
        st.markdown("".join(rows), unsafe_allow_html=True)
    if pending:
        with st.container(border=True):
            st.markdown('<span class="approval-marker"></span>', unsafe_allow_html=True)
            if pending["type"] == "question":
                st.markdown(f'<div class="cardhead">Input required - {html.escape(pending.get("agent", "").upper())}</div>'
                            f'<div style="font-size:.86rem">{md_html(pending["question"])}</div>', unsafe_allow_html=True)
                with st.form("q"):
                    ans = st.text_input("Answer")
                    if st.form_submit_button("Send", type="primary") and ans:
                        run_stream({"text": ans})
            elif pending.get("kind") == "action":
                rc_ = S.get("root_cause") or {}
                blast = ", ".join((inc.get("affected_services") or [])) or "-"
                ev = rc_.get("evidence") or []
                cites = ", ".join(f"[{x}]" for x in pending.get("citations", [])) or "none"
                st.markdown('<div class="cardhead">Approval required - production action</div>', unsafe_allow_html=True)
                field_grid([("Action", html.escape(pending["action"]), False), ("Risk", pill(str(pending.get("risk", "-")).upper(),
                            "warn" if pending.get("risk") != "low" else ""), False),
                            ("Target", html.escape(pending["target"]), False),
                            ("Parameters", html.escape(json.dumps(pending.get("params") or {})), False),
                            ("Blast radius", html.escape(blast), False), ("Rollback", html.escape(ROLLBACK.get(pending["action"], "see runbook")), False),
                            ("Evidence", html.escape(clean(" | ".join(ev[:2])) or clean(pending.get("hypothesis") or "-")), True),
                            ("Rationale", html.escape(clean(pending.get("rationale", ""))), True),
                            ("Citations", html.escape(cites), True)])
                b = st.columns([1, 1, 1, 3])
                if b[0].button("Approve", type="primary", width="stretch"):
                    run_stream({"decision": "approve"})
                with b[1].popover("Modify", width="stretch"):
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
                    free = st.text_input("action target key=value", key=f"mod_free_{sess.incident_id}",
                                         placeholder="scale_service search replicas=8")
                    if st.button("Approve typed action", key="mod_free_go") and free:
                        try:
                            run_stream({"decision": "modify", **parse_action_text(free)})
                        except ValueError as err:
                            st.error(str(err))
                with b[2].popover("Reject", width="stretch"):
                    note_txt = st.text_input("Reason (optional)", key="rej_note")
                    if st.button("Confirm reject"):
                        run_stream({"decision": "reject", "note": note_txt})
                st.caption("Or type an instruction in the box below (for example: no restarts, we are at peak) to change requirements.")
            else:  # status update approval
                st.markdown('<div class="cardhead">Approval required - status update</div>', unsafe_allow_html=True)
                field_grid([("Channel", "#incidents (comms log; Slack if configured)", True)])
                msg_txt = st.text_area("Message", value=pending.get("message", ""), key="su_msg", height=120)
                b = st.columns([1, 1, 4])
                if b[0].button("Post", type="primary", width="stretch"):
                    edited = msg_txt != pending.get("message", "")
                    run_stream({"decision": "modify", "message": msg_txt} if edited else {"decision": "approve"})
                if b[1].button("Don't post", width="stretch"):
                    run_stream({"decision": "reject"})

# ------------------------------------------------------------------ plan
with tabs[1]:
    tasks = S.get("tasks") or []
    if tasks:
        table(["ID", "Agent", "Task", "Deps", "Pri", "Status"],
              [[html.escape(t["id"]), f'<span style="color:{AGENT_COLOR.get(t["agent"], "#8b93a1")}">{html.escape(t["agent"].upper())}</span>',
                html.escape(clean(t["label"])), html.escape(",".join(t["deps"]) or "-"), str(t["priority"]), pill(t["status"])] for t in tasks],
              mono=(0, 3), num=(4,))
    st.markdown("### Replans")
    for r in S.get("replans") or []:
        note(f'<span class="mono">v{r["plan_version"]}</span> {pill(r["reason"])} &nbsp;{html.escape(clean(r["detail"]))}')
    if not S.get("replans"):
        st.caption("No replans.")

# ------------------------------------------------------------------ hypotheses
with tabs[2]:
    hs = S.get("hypotheses") or []
    for h in hs:
        ev = "".join(f"<li>{html.escape(clean(e))}</li>" for e in (h.get("evidence") or ["not tested yet"]))
        score = "-" if h["score"] is None else h["score"]
        st.markdown(f'<div class="hyp"><div class="h"><span class="id">{h["id"]}</span><span>{html.escape(clean(h["title"]))}</span>'
                    f'{pill(h["status"])}<span class="nums">PRIOR {h["prior"]} &nbsp; SCORE {score}</span></div><ul>{ev}</ul></div>',
                    unsafe_allow_html=True)
    if not hs:
        st.caption("The hypothesis board is built after context gathering.")

# ------------------------------------------------------------------ trace
with tabs[3]:
    tr = S.get("trace") or []
    if tr:
        agents = sorted({e["agent"] for e in tr})
        pick = st.multiselect("Agents", agents, default=agents)
        rows = [[str(i), e["ts"], f'<span style="color:{AGENT_COLOR.get(e["agent"], "#8b93a1")}">{html.escape(e["agent"].upper())}</span>',
                 html.escape(str(e.get("task") or "-")), html.escape(e["type"]),
                 "-" if e.get("ok") is None else ("OK" if e["ok"] else "FAIL"), str(e.get("attempts", "")) or "-",
                 str(e.get("latency_ms", "")) or "-", html.escape(clean(e["summary"]))]
                for i, e in enumerate(tr) if e["agent"] in pick]
        table(["#", "Time", "Agent", "Task", "Type", "Result", "Try", "ms", "Event"], rows, mono=(0, 1, 3, 4, 5), num=(6, 7), height=True)

# ------------------------------------------------------------------ sources
with tabs[4]:
    for cf in S.get("conflicts") or []:
        note(f'{pill("source conflict", "warn")} &nbsp;{html.escape(clean(cf["detail"]))}. Preferred <code>[{html.escape(cf["preferred"])}]</code> - '
             f'{html.escape(clean(cf["reason"]))}', "warn")
    seen = set()
    from app.rag.retriever import get_retriever
    for s_ in S.get("sources") or []:
        if s_["chunk_id"] in seen:
            continue
        seen.add(s_["chunk_id"])
        stale = " | STALE" if s_.get("stale") else ""
        with st.expander(f"[{s_['doc_id']}] {s_['title']} - {s_['section']}{stale} | {s_['used_for']}"):
            st.caption(f"{s_.get('authority', 'internal')} | last reviewed {s_.get('last_reviewed')} | rrf {s_.get('rrf')} | "
                       f"bm25 {s_.get('bm25')} | vec_sim {s_.get('vec_sim')}")
            if s_.get("source_url"):
                st.markdown(f"Source: {s_['source_url']}")
            st.markdown(get_retriever().by_id.get(s_["chunk_id"], {}).get("text", ""))
    if not seen:
        st.caption("No sources cited yet.")

# ------------------------------------------------------------------ postmortem
with tabs[5]:
    for su in S.get("status_updates") or []:
        note(f'{pill("posted", "good")} &nbsp;{md_html(su["message"])}', "good")
    cr = S.get("critic")
    if cr:
        label = {"approved": "approved", "approved_after_revision": "approved after revision", "revise": "revision requested",
                 "flagged": "flagged"}.get(cr["verdict"], cr["verdict"])
        kind = "bad" if cr["verdict"] == "flagged" else "warn" if cr["verdict"] == "revise" else "good"
        note(f'CRITIC {pill(label, kind)} &nbsp;<span class="mono">{cr["claims_checked"]} claims checked, pass {cr["pass"]}</span>', kind)
        for h_ in cr.get("history", []):
            for u_ in h_["unsupported"]:
                st.caption(f"pass {h_['pass']}: [{u_['type']}] {u_['claim']} - {u_['reason']}")
    if S.get("tickets"):
        st.markdown("### Follow-up tickets")
        table(["Ref", "Title", "Priority", "Owner", "Status"],
              [[html.escape(t["ref"]), html.escape(t["title"]), html.escape(t["priority"]), html.escape(t["owner"]), pill(t["status"])]
               for t in S["tickets"]], mono=(0, 2))
    if S.get("postmortem"):
        dl = st.columns([1, 1, 4])
        dl[0].download_button("Download Markdown", S["postmortem"], file_name=f"{sess.incident_id}.md", mime="text/markdown")
        docx = (S.get("postmortem_files") or {}).get("docx")
        if docx and Path(docx).exists():
            dl[1].download_button("Download Word (.docx)", Path(docx).read_bytes(), file_name=f"{sess.incident_id}.docx",
                                  mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        st.markdown(clean(S["postmortem"]))
    else:
        st.caption("The Scribe drafts the postmortem after the incident is resolved.")

# ------------------------------------------------------------------ chat input (root level, all tabs)
chat_box(sess, pending)
