"""SAKSHYA Complete Maximum Forensic Workbench - run with: streamlit run app.py"""
from __future__ import annotations

import importlib
import sys
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE, _HERE.parent, _HERE / "sakshya_upgraded"):
    if (_cand / "sakshya" / "db.py").exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

try:
    from sakshya import db, engine, vault
    HAS_CORE_SAKSHYA = True
except Exception as _core_err:
    HAS_CORE_SAKSHYA = False
    _CORE_ERR_MSG = str(_core_err)
    db = None
    engine = None
    vault = None

st.set_page_config(
    page_title="SAKSHYA | Complete Cyber Forensics & Intelligence Desk",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

TWO_STEP_PASSCODE = "202608"
WHY: dict[str, str] = {}

IFSC_BANK_MAP: dict[str, tuple[str, str]] = {
    "SBIN": ("State Bank of India", "Retail / Corporate Banking"),
    "HDFC": ("HDFC Bank", "Private Sector / UPI"),
    "ICIC": ("ICICI Bank", "Private Sector / UPI"),
    "AXIS": ("Axis Bank", "Private Sector / UPI"),
    "PUNB": ("Punjab National Bank", "Public Sector Banking"),
    "BARB": ("Bank of Baroda", "Public Sector Banking"),
    "CNRB": ("Canara Bank", "Public Sector Banking"),
    "UBIN": ("Union Bank of India", "Public Sector Banking"),
    "IOBA": ("Indian Overseas Bank", "Public Sector Banking"),
    "KKBK": ("Kotak Mahindra Bank", "Private Sector / UPI"),
    "YESB": ("YES Bank", "UPI / Digital Rails"),
    "IDFB": ("IDFC FIRST Bank", "Private Sector Banking"),
    "INDB": ("IndusInd Bank", "Private Sector Banking"),
    "AIRP": ("Airtel Payments Bank", "Payments Bank"),
    "PYTM": ("Paytm Payments Bank", "Payments Bank / Legacy"),
}


def opt(name: str):
    try:
        return importlib.import_module(f"sakshya.{name}")
    except ModuleNotFoundError as e:
        WHY[name] = (
            "file not written yet"
            if e.name == f"sakshya.{name}"
            else f"missing dependency {e.name!r} (install via pip install -r requirements.txt)"
        )
        return None
    except Exception as e:
        WHY[name] = f"import error: {e}"
        return None


MOD_NAMES = [
    "engine", "pipeline", "chat", "calls", "ocr_money", "audio_enf",
    "board", "llm", "qa", "source_view", "readiness", "replay",
    "alibi", "questions", "report", "timecheck", "evaluate",
]
MODS = {n: opt(n) for n in MOD_NAMES}
(
    _, pipeline, chat, calls, ocr_money, audio_enf,
    board, llm, qa, source_view, readiness, replay,
    alibi, questions, report, timecheck, evaluate,
) = [MODS[n] for n in MOD_NAMES]


@st.cache_resource
def get_case(name: str):
    if HAS_CORE_SAKSHYA and db is not None:
        return db.open_case(name)
    raise RuntimeError(
        f"sakshya.db could not be imported ({_CORE_ERR_MSG}). Make sure the sakshya/ folder is placed alongside app.py."
    )


def decode_ifsc(code: str) -> tuple[str, str, str]:
    cleaned = (code or "").strip().upper()
    if len(cleaned) != 11 or not cleaned[:4].isalpha() or cleaned[4] != "0":
        return ("Invalid/Non-standard IFSC", "Check 11-char format (AAAA0XXXXXX)", cleaned)
    prefix = cleaned[:4]
    bank_name, rail_type = IFSC_BANK_MAP.get(prefix, (f"Bank Prefix ({prefix})", "IFSC / NEFT / RTGS / IMPS"))
    return (bank_name, rail_type, cleaned[5:])


def apply_theme(warm_parchment: bool = False):
    if warm_parchment:
        canvas_bg, grid_line, sidebar_bg = "#F3EFE6", "rgba(21, 94, 99, 0.06)", "#E7E1D4"
        surface_bg, border_col = "#FCFBF8", "#CFC7B6"
        ink_main = "#17191E"
        accent_secondary, accent_tertiary = "#A84619", "#543263"
        accent_banner = "linear-gradient(125deg, #103338 0%, #1A4950 58%, #36253D 100%)"
        pill_bg, pill_fg = "rgba(94, 58, 110, 0.11)", "#4B2B59"
    else:
        canvas_bg, grid_line, sidebar_bg = "#F7F6F2", "rgba(21, 94, 99, 0.05)", "#ECE9E2"
        surface_bg, border_col = "#FFFFFF", "#D8D3C8"
        ink_main = "#181A1F"
        accent_secondary, accent_tertiary = "#B85021", "#5E3A6E"
        accent_banner = "linear-gradient(125deg, #123C42 0%, #1C5259 58%, #3A2A42 100%)"
        pill_bg, pill_fg = "rgba(21, 94, 99, 0.10)", "#114B4F"

    st.markdown(
        f"""<style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
        html, body, [class*="css"] {{font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif; color: {ink_main};}}
        code, pre, .mono {{font-family: 'JetBrains Mono', monospace !important;}}
        .stApp {{background-color: {canvas_bg}; background-image: linear-gradient(to right, {grid_line} 1px, transparent 1px), linear-gradient(to bottom, {grid_line} 1px, transparent 1px); background-size: 32px 32px;}}
        section[data-testid="stSidebar"] {{background-color: {sidebar_bg}; border-right: 1px solid {border_col};}}
        .masthead-card {{background: {accent_banner}; color: #F8FAFC; border-radius: 20px; padding: 1.5rem 1.8rem; margin-bottom: 1rem; border: 1px solid rgba(232, 197, 130, 0.35);}}
        .masthead-title {{font-size: 1.85rem; font-weight: 800; letter-spacing: -0.03em; margin: 0; color: #FFFFFF;}}
        .masthead-title span {{color: #E8C582;}}
        .masthead-sub {{font-size: 0.94rem; color: #E2E8F0; margin-top: 0.45rem;}}
        .ai-signal-bar {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_secondary}; border-radius: 12px; padding: 10px 14px; margin-bottom: 1rem; font-size: 0.88rem;}}
        .chip-pill {{display: inline-block; background: {pill_bg}; color: {pill_fg}; font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; font-weight: 600; padding: 2px 8px; border-radius: 6px; margin-right: 6px;}}
        .bait-card {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_tertiary}; padding: 14px 16px; border-radius: 12px; margin-top: 8px;}}
        </style>""",
        unsafe_allow_html=True,
    )


apply_theme(st.session_state.get("soft_tint", False))

# Sidebar controls
st.sidebar.title("🔎 SAKSHYA")
st.sidebar.caption("Offline + Intelligence Forensic Workbench (BNS 2023 / BSA Sec. 63)")
case_name = st.sidebar.text_input("Case name", value=st.session_state.get("case_name", "FIR 12/2026"), key="case_name")
actor = st.sidebar.text_input("Your name (custody log)", value=st.session_state.get("actor", "Investigator"), key="actor")

con, folder = get_case(case_name)
if st.session_state.get("shown_case") != case_name:
    for k in [k for k in st.session_state if k == "pkg" or k.startswith(("chat_EV", "enf_EV", "ocr_EV", "edit_EV", "calls_EV"))]:
        del st.session_state[k]
    st.session_state["shown_case"] = case_name

if pipeline is not None and st.sidebar.button("Analyse everything", key="analyse_all", type="primary", use_container_width=True):
    with st.spinner("Analysing chats, call logs, UPI screenshots & audio..."):
        problems = pipeline.run_all(con, actor)
    st.sidebar.success("Analysis complete")
    for p in problems:
        st.sidebar.warning(p)

n_ev = con.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
n_find = con.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
st.sidebar.metric("Sealed evidence items", n_ev)
st.sidebar.metric("Recorded leads / findings", n_find)

st.sidebar.markdown("##### Two-Step Officer Check")
if st.session_state.get("two_step_verified", False):
    st.sidebar.success(f"Verified: {st.session_state.get('verified_officer', actor)}")
    if st.sidebar.button("Lock 2-Step Session", key="lock_2fa", use_container_width=True):
        st.session_state["two_step_verified"] = False
        st.session_state["verified_officer"] = ""
        st.rerun()
else:
    s1 = st.sidebar.text_input("Officer / Desk ID", placeholder="e.g. SI-AGRA-04", key="s1_id")
    s2 = st.sidebar.text_input("Passcode", type="password", placeholder=TWO_STEP_PASSCODE, key="s2_code")
    if st.sidebar.button("Verify 2-Step", key="verify_2fa", use_container_width=True):
        if s1.strip() and s2.strip() == TWO_STEP_PASSCODE:
            st.session_state["two_step_verified"] = True
            st.session_state["verified_officer"] = s1.strip()
            db.log_custody(con, "CASE", "TWO_STEP_AUTH", s1.strip(), "2FA verified")
            st.rerun()
        else:
            st.sidebar.error("Enter an Officer ID and valid passcode.")

tint_toggle = st.sidebar.toggle("Warm Linen Ledger Theme", value=st.session_state.get("soft_tint", False))
if tint_toggle != st.session_state.get("soft_tint", False):
    st.session_state["soft_tint"] = tint_toggle
    st.rerun()

st.sidebar.caption("SAKSHYA gives investigative LEADS for human review. It never decides guilt.")

with st.sidebar.expander("Clear all stored data"):
    st.caption("Deletes every case on this laptop: sealed copies, findings, custody logs and exports. Original files are untouched.")
    sure = st.checkbox("I understand, delete everything", key="wipe_sure")
    if st.button("Delete all cases", key="wipe", disabled=not sure):
        get_case.clear()
        db.delete_all_cases()
        st.session_state.clear()
        st.rerun()


def show_html(html_str: str, height: int):
    if hasattr(st, "iframe"):
        st.iframe(html_str, height=height)
    else:
        st.components.v1.html(html_str, height=height, scrolling=True)


def pick(kind: str, key: str):
    items = vault.list_evidence(con, kind)
    if not items:
        st.info(f"No '{kind}' evidence yet - add it in the Vault tab.")
        return None
    labels = {e["id"]: f"{e['id']} - {e['filename']}" for e in items}
    return st.selectbox("Evidence item", list(labels), format_func=labels.get, key=key)


def run_tab(container, fn, *needs):
    with container:
        missing = [n for n in needs if MODS.get(n) is None]
        if missing:
            st.info("This tab switches on when these backend files exist: " + ", ".join(f"sakshya/{n}.py ({WHY.get(n, '')})" for n in missing))
        else:
            try:
                fn()
            except Exception as e:
                st.exception(e)


chain_ok, bad_entry = db.verify_chain(con)
tx_sum = con.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE amount IS NOT NULL").fetchone()[0]
hop_sum = con.execute("SELECT COALESCE(SUM(amount_inr), 0) FROM bank_hops").fetchone()[0]
shared_df = engine.shared_identifiers(con)

st.markdown(
    f"""<div class="masthead-card">
    <div class="masthead-title">SAKSHYA <span>Forensic Workbench</span></div>
    <div class="masthead-sub">Offline-first digital evidence vault, SHA-256 hash-chained custody log, Hinglish/English scam triage, ENF audio checks, timeline alignment &amp; court dossier export.</div>
    </div>""",
    unsafe_allow_html=True,
)
st.markdown(
    f"""<div class="ai-signal-bar"><span class="chip-pill">CASE: {case_name}</span>
    <strong>Custody:</strong> {'Verified' if chain_ok else f'Alert #{bad_entry}'} &nbsp;|&nbsp;
    <strong>Cross-Case Links:</strong> {len(shared_df)} &nbsp;|&nbsp;
    <strong>Traced Amount:</strong> ₹{max(float(tx_sum), float(hop_sum)):,.0f}</div>""",
    unsafe_allow_html=True,
)

tabs = st.tabs([
    "1 Vault & Custody",
    "2 Audio (ENF)",
    "3 Chats, Calls & Triage",
    "4 UPI, Bank Hops & IFSC",
    "5 Links, Review & Q&A",
    "6 Alibi, Questions & Replay",
    "7 Readiness, Board & Export",
    "8 Evaluation Suite",
])


def tab_vault():
    st.subheader("M1 · Evidence Vault & Custody")
    files = st.file_uploader("Add evidence files", accept_multiple_files=True, key="uploader")
    c1, c2, c3 = st.columns(3)
    owner = c1.text_input("Whose evidence? (e.g. Complaint-1)", key="owner")
    note = c2.text_input("Where did the file come from?", key="note")
    kind_choice = c3.selectbox("Type", ["auto-detect"] + vault.KINDS, key="kind_choice")

    if st.button("Seal evidence (hash + log)", key="seal", type="primary") and files:
        for f in files:
            kind = vault.guess_kind(f.name) if kind_choice == "auto-detect" else kind_choice
            ev_id, is_new = vault.add_evidence(con, folder, f.name, f.getvalue(), kind, owner, note, actor)
            if is_new:
                st.success(f"{f.name} -> {ev_id}")
            else:
                st.warning(f"{f.name} already in vault as {ev_id}")

    ev_df = pd.read_sql_query("SELECT id, filename, kind, owner, sha256, size, added_at, source_note FROM evidence", con)
    st.dataframe(ev_df, width="stretch", hide_index=True)

    c_v1, c_v2 = st.columns([1, 1])
    if c_v1.button("Verify all hashes", key="verify"):
        res = vault.verify_all(con, actor)
        bad = [r for r in res if not r["ok"]]
        if bad:
            st.error(f"TAMPER ALERT: {bad}")
        else:
            st.success(f"All {len(res)} files match their sealed hash")
        ok, bad_id = db.verify_chain(con)
        if ok:
            st.success("Custody chain intact")
        else:
            st.error(f"Custody log was altered at entry {bad_id}")

    custody_df = pd.read_sql_query(
        "SELECT id, ts, evidence_id, action, actor, detail, entry_hash FROM custody ORDER BY id DESC LIMIT 200",
        con,
    )
    c_v2.download_button(
        "Export custody log (CSV)",
        data=custody_df.to_csv(index=False).encode("utf-8"),
        file_name=f"{db.safe_name(case_name)}_custody_log.csv",
        mime="text/csv",
        key="dl_custody",
    )
    st.dataframe(
        custody_df[["ts", "evidence_id", "action", "actor", "detail", "entry_hash"]],
        width="stretch",
        hide_index=True,
    )


def tab_audio():
    st.subheader("M2 · Audio authenticity (mains-hum / ENF)")
    ev_id = pick("audio", "audio_pick")
    if ev_id:
        ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
        st.audio(Path(ev["stored_path"]).read_bytes())
        if st.button("Run ENF analysis", key="run_enf", type="primary"):
            st.session_state[f"enf_{ev_id}"] = audio_enf.analyse_audio(con, ev_id, actor)
        res = st.session_state.get(f"enf_{ev_id}")
        if res:
            if not res["hum_found"]:
                st.warning("No usable mains hum in this file (common for WhatsApp / compressed audio).")
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Hum strength", f"{res['snr_db']:.0f} dB")
                c2.metric("Duration", f"{res['duration_s']:.0f} s")
                c3.metric("Possible edit points", len(res["jumps"]))
                fig = go.Figure(go.Scatter(x=res["times"], y=res["enf"], mode="lines", name="hum frequency"))
                for t, d in res["jumps"]:
                    fig.add_vline(x=t, line_color="red", line_dash="dash", annotation_text=f"jump {d:+.2f} Hz")
                fig.update_layout(height=320, xaxis_title="seconds", yaxis_title="Hz", margin=dict(t=10))
                st.plotly_chart(fig, width="stretch")
            for f in con.execute("SELECT * FROM findings WHERE module='M2' AND evidence_id=?", (ev_id,)):
                st.info(f"**{f['title']}** - {f['detail']}")


def tab_chats_calls():
    st.subheader("M3 · Hinglish / English / Devanagari chat & call log triage")
    ev_id = pick("chat", "chat_pick")
    if ev_id and st.button("Analyse chat", key="run_chat", type="primary"):
        st.session_state[f"chat_{ev_id}"] = chat.analyse_chat(con, ev_id, actor)
    if ev_id and f"chat_{ev_id}" in st.session_state:
        st.dataframe(st.session_state[f"chat_{ev_id}"], width="stretch", hide_index=True)
        st.markdown("**Identifiers found**")
        st.dataframe(
            pd.read_sql_query(
                "SELECT etype AS type, value, provider_intel, location FROM entities WHERE evidence_id=? ORDER BY etype",
                con,
                params=(ev_id,),
            ),
            width="stretch",
            hide_index=True,
        )

    if calls is not None:
        st.markdown("---")
        st.markdown("**Call Detail Records (CDR) & Call Log Triage**")
        call_ev_id = pick("calls", "calls_pick")
        if call_ev_id and st.button("Analyse call log", key="run_calls"):
            st.session_state[f"calls_{call_ev_id}"] = calls.analyse_calls(con, call_ev_id, actor)
        if call_ev_id and f"calls_{call_ev_id}" in st.session_state:
            st.dataframe(st.session_state[f"calls_{call_ev_id}"], width="stretch", hide_index=True)

    with st.expander("Quick Text Triage, Manual Entity Logging & Counter-Scam Stall Script Helper"):
        sample_txt = st.text_area("Paste message to screen", placeholder="e.g. Inspector Vikram Rathore: CBI digital arrest...")
        if st.button("Score snippet", key="score_snip") and sample_txt.strip():
            hits = chat.analyze_scam_text(sample_txt)
            if hits:
                st.dataframe(pd.DataFrame(hits), width="stretch", hide_index=True)
            else:
                st.info("No high-risk scam patterns matched.")

        m1, m2, m3 = st.columns(3)
        ent_type = m1.selectbox("Entity type", ["phone", "upi", "ifsc", "account", "url", "handle"], key="man_etype")
        ent_val = m2.text_input("Identifier value", placeholder="e.g. 9876543210 or mule@okicici", key="man_eval")
        ent_loc = m3.text_input("Location / note", placeholder="e.g. line 4 or CDR row 12", key="man_eloc")
        if st.button("Log identifier to case", key="add_man_ent") and ent_val.strip():
            target_ev = ev_id or (vault.list_evidence(con)[0]["id"] if vault.list_evidence(con) else "CASE")
            con.execute(
                "INSERT INTO entities(evidence_id, etype, value, provider_intel, location) VALUES (?,?,?,?,?)",
                (target_ev, ent_type, ent_val.strip(), "Manual investigator entry", ent_loc.strip()),
            )
            db.log_custody(con, target_ev, "ADD_ENTITY", actor, f"{ent_type}: {ent_val.strip()}")
            con.commit()
            st.success("Identifier added to case graph")

        goal = st.selectbox("Counter-scam response goal", ["Request Alternate UPI / IFSC", "Keep Line Open for Trace", "Ask Official Docket ID"])
        if st.button("Generate stall script", key="gen_stall"):
            scripts = {
                "Request Alternate UPI / IFSC": "Sir, my primary UPI app is showing a daily beneficiary limit error. Can you share an alternate UPI ID or bank account with IFSC code?",
                "Keep Line Open for Trace": "Ji sir, I am inside my room and not telling anyone. Please stay connected while I check the reference on my screen.",
                "Ask Official Docket ID": "Sir, before initiating payment, please share the official case docket number and supervising officer badge ID for compliance.",
            }
            st.markdown(f'<div class="bait-card">{scripts[goal]}</div>', unsafe_allow_html=True)


def tab_upi_hops():
    st.subheader("M4 · OCR, Money-Trail, Bank Hops & IFSC Decoder")
    ev_id = pick("upi", "upi_pick")
    if ev_id:
        ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
        st.image(ev["stored_path"], width=260)
        if st.button("Read screenshot (OCR)", key="run_ocr", type="primary"):
            text = ocr_money.ocr_image(ev["stored_path"])
            st.session_state[f"ocr_{ev_id}"] = (text, ocr_money.parse_upi_text(text))
        if f"ocr_{ev_id}" in st.session_state:
            text, tx = st.session_state[f"ocr_{ev_id}"]
            with st.expander("Raw OCR text"):
                st.code(text)
            st.caption("Verify extracted fields - OCR can make mistakes on blurred or low-resolution images.")
            edited = st.data_editor(pd.DataFrame([tx]), key=f"edit_{ev_id}", hide_index=True, width="stretch")
            if st.button("Confirm & save payment", key="save_tx"):
                row = edited.iloc[0].to_dict()
                typed = {k: "" if pd.isna(row[k]) else str(row[k]).strip() for k in ("amount", "ts")}
                row["amount"] = ocr_money.clean_amount(typed["amount"])
                row["ts"] = ocr_money.clean_time(typed["ts"])
                bad = [f"'{v}'" for k, v in typed.items() if v and not row[k]]
                if bad:
                    st.error(f"Not saved: cannot read {' and '.join(bad)}. Use amount like 48000 and time like 07/12/2026 12:05.")
                else:
                    ocr_money.save_transaction(con, ev_id, row, actor, confirmed=True)
                    st.success("Payment confirmed and saved")

    st.markdown("**All confirmed / extracted payments**")
    tx_df = pd.read_sql_query("SELECT evidence_id, ts, payer, payee, amount, utr, status FROM transactions ORDER BY ts", con)
    st.dataframe(tx_df, width="stretch", hide_index=True)
    if not tx_df.empty:
        st.markdown("**Money received per payee account**")
        st.dataframe(tx_df.groupby("payee")["amount"].agg(["count", "sum"]).rename(columns={"count": "payments", "sum": "total ₹"}))

    st.markdown("---")
    st.markdown("**Mule Bank Hops & IFSC Decoder**")
    with st.form("bank_hop_form"):
        h1, h2, h3, h4 = st.columns(4)
        src_acc = h1.text_input("Source / Mule Account")
        dst_acc = h2.text_input("Destination Account / UPI")
        hop_amt = h3.number_input("Amount (INR)", min_value=0.0, step=500.0)
        hop_ifsc = h4.text_input("IFSC Code", placeholder="e.g. HDFC0001234")
        h5, h6 = st.columns([2, 1])
        hop_ts = h5.text_input("Timestamp (YYYY-MM-DD HH:MM)", value=datetime.now(db.IST).strftime("%Y-%m-%d %H:%M"))
        hop_ref = h6.text_input("UTR / Ref ID")
        if st.form_submit_button("Record bank hop"):
            if src_acc.strip() and dst_acc.strip() and hop_amt > 0:
                b_name, b_rail, b_branch = decode_ifsc(hop_ifsc)
                con.execute(
                    "INSERT INTO bank_hops(src_account, dst_account, amount_inr, ifsc, bank_name, ts, ref_id) VALUES (?,?,?,?,?,?,?)",
                    (src_acc.strip(), dst_acc.strip(), float(hop_amt), hop_ifsc.strip().upper(), f"{b_name} ({b_branch})", hop_ts.strip(), hop_ref.strip()),
                )
                db.log_custody(con, "CASE", "ADD_BANK_HOP", actor, f"{src_acc.strip()} -> {dst_acc.strip()} ₹{hop_amt:,.0f}")
                con.commit()
                st.success(f"Bank hop recorded · IFSC Bank: {b_name} ({b_rail})")
            else:
                st.warning("Provide source account, destination account, and a positive amount.")

    hops_df = pd.read_sql_query("SELECT id, ts, src_account, dst_account, amount_inr, ifsc, bank_name, ref_id FROM bank_hops ORDER BY id DESC", con)
    if not hops_df.empty:
        st.dataframe(hops_df, width="stretch", hide_index=True)
    else:
        st.info("No bank hops logged yet.")

    ifsc_query = st.text_input("Quick IFSC code lookup", placeholder="Enter 11-character IFSC (e.g. SBIN0000456)", key="ifsc_lookup")
    if ifsc_query.strip():
        b_name, b_rail, b_branch = decode_ifsc(ifsc_query)
        st.caption(f"Bank: **{b_name}** | Rail: **{b_rail}** | Branch Code: `{b_branch}`")


def tab_links_qa():
    st.subheader("M14 · Cross-Case Links & Reviewer Decisions")
    if st.button("Rebuild links", key="rebuild", type="primary"):
        engine.link_findings(con)

    st.markdown("**Identifiers shared across 2+ evidence items**")
    st.dataframe(engine.shared_identifiers(con), width="stretch", hide_index=True)

    st.markdown("**Findings - accept, edit or reject each lead**")
    fdf = pd.read_sql_query("SELECT id, module, severity, title, detail, evidence_id, location, status, note FROM findings ORDER BY id", con)
    if fdf.empty:
        st.info("No findings yet. Click 'Analyse everything' in the sidebar.")
    else:
        fdf["source"] = [db.cite(con, e, l) for e, l in zip(fdf["evidence_id"], fdf["location"])]
        shown = fdf[["id", "module", "title", "detail", "source", "status", "note"]]
        edited = st.data_editor(
            shown,
            key="findings_editor",
            hide_index=True,
            width="stretch",
            disabled=["id", "module", "title", "detail", "source"],
            column_config={"status": st.column_config.SelectboxColumn("status", options=["new", "accepted", "edited", "rejected"])},
        )
        if st.button("Save review decisions", key="save_review"):
            for old, new in zip(shown.itertuples(), edited.itertuples()):
                if old.status != new.status or (old.note or "") != (new.note or ""):
                    con.execute("UPDATE findings SET status=?, note=? WHERE id=?", (new.status, new.note or "", new.id))
                    ev = fdf.loc[fdf["id"] == new.id, "evidence_id"].iloc[0]
                    db.log_custody(con, ev, f"REVIEW_{new.status.upper()}", actor, f"finding {new.id}: {new.title[:60]}")
            con.commit()
            st.success("Review decisions saved to custody log")

        if source_view is not None:
            st.markdown("**Original record inspector**")
            labels = {int(r.id): f"#{r.id} {r.title[:70]}" for r in fdf.itertuples()}
            pid = st.selectbox("Finding", list(labels), format_func=labels.get, key="src_pick")
            row = fdf[fdf["id"] == pid].iloc[0]
            ctx = source_view.context(con, row["evidence_id"], row["location"])
            st.caption(f"Source: {row['source']} (▶ marks exact line/row)")
            if ctx["kind"] in ("chat", "calls"):
                st.dataframe(ctx["rows"], width="stretch", hide_index=True)
            elif ctx["kind"] == "upi":
                st.image(ctx["path"], width=320)
            elif ctx["kind"] == "audio":
                st.audio(Path(ctx["path"]).read_bytes(), start_time=ctx["start"])

    if qa is not None and llm is not None:
        st.markdown("---")
        st.subheader("M5 · Cited Case Q&A")
        q = st.text_input("Question (English or Hinglish)", "", placeholder="e.g. paise kisko transfer karne ko kaha?", key="qa_q")
        c1, c2 = st.columns([1, 2])
        use_llm = c1.checkbox("Use local LLM (Ollama) to phrase answer", key="qa_llm")
        model = c2.text_input("Ollama model", llm.DEFAULT_MODEL, key="qa_model")
        c1.caption("Ollama running: " + ("yes" if llm.available() else "no (extractive mode works offline)"))
        if st.button("Ask", key="qa_ask") and q:
            a = qa.answer(con, q, use_llm, model)
            st.caption(f"Mode: {a['mode']}")
            if a["warning"]:
                st.warning(a["warning"])
            st.write(a["text"])
            for h in a["sources"]:
                st.markdown(f"- **[{h['n']}]** `{h['cite']}` - {h['text'][:160]}")


def tab_alibi_replay():
    st.subheader("M6 & M7 · Alibi Cross-Check & Interrogation Questions")
    with st.form("alibi_form"):
        a1, a2 = st.columns(2)
        person = a1.text_input("Person")
        idents = a2.text_input("Their phone numbers / UPI IDs (comma separated)")
        b1, b2, b3, b4 = st.columns(4)
        d1 = b1.date_input("From date", date.today())
        t1 = b2.time_input("From time", time(0, 0))
        d2 = b3.date_input("To date", date.today())
        t2 = b4.time_input("To time", time(23, 59))
        claim = st.text_input("What did they claim?")
        if st.form_submit_button("Add alibi claim", type="primary"):
            if person.strip() and idents.strip():
                alibi.add_alibi(con, person.strip(), idents.strip(), f"{d1} {t1}", f"{d2} {t2}", claim.strip())
                st.success("Alibi added")
            else:
                st.warning("Fill in person and at least one phone number or UPI ID.")

    st.dataframe(pd.read_sql_query("SELECT person, identifiers, start_ts, end_ts, claim FROM alibis", con), width="stretch", hide_index=True)
    if st.button("Check alibis against evidence", key="check_alibi"):
        res = alibi.check_alibis(con)
        if len(res):
            st.dataframe(res, width="stretch", hide_index=True)
        else:
            st.success("No conflicts found")

    if st.button("Generate interrogation questions", key="gen_q"):
        for i, item in enumerate(questions.generate(con), 1):
            st.markdown(f"**{i}.** {item['question']}")
            st.caption(f"Evidence: {item['sources']}")

    if replay is not None:
        st.markdown("---")
        st.subheader("M8 · Case Reconstruction Replay & Clock Alignment")
        ev_all = replay.events_df(con)
        if ev_all.empty:
            st.info("No timeline events yet - seal and analyse evidence first.")
        else:
            stamps = [t.to_pydatetime() for t in ev_all["ts"]]
            upto = st.select_slider(
                "Replay up to",
                options=stamps,
                value=stamps[-1],
                key="replay_slider",
                format_func=lambda d: d.strftime("%d %b %H:%M"),
            )
            st.plotly_chart(replay.timeline_figure(ev_all, upto), width="stretch")
            st.dataframe(ev_all[ev_all["ts"] <= upto][["ts", "kind", "description", "source", "source clock"]], width="stretch", hide_index=True)

        if timecheck is not None:
            ct = timecheck.clock_table(con)
            if not ct.empty:
                edited_ct = st.data_editor(
                    ct,
                    key="clock_editor",
                    hide_index=True,
                    width="stretch",
                    disabled=["id", "file", "kind", "set by team"],
                    column_config={"clock": st.column_config.SelectboxColumn("clock", options=list(timecheck.CLOCKS))},
                )
                if st.button("Save clocks", key="save_clocks"):
                    for old_r, new_r in zip(ct.itertuples(), edited_ct.itertuples()):
                        if old_r.clock != new_r.clock:
                            timecheck.set_tz(con, new_r.id, timecheck.CLOCKS[new_r.clock], actor)
                    st.rerun()
            integ = timecheck.integrity(con)
            if len(integ):
                st.dataframe(integ, width="stretch", hide_index=True)
            else:
                st.success("No missing times or clashes found")


def tab_readiness_board_export():
    st.subheader("M9 · Documentation Readiness")
    score, items = readiness.compute(con)
    fig = go.Figure(go.Indicator(mode="gauge+number", value=score, gauge={"axis": {"range": [0, 100]}}))
    fig.update_layout(height=250, margin=dict(t=20, b=0))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pd.DataFrame(items), width="stretch", hide_index=True)

    if board is not None:
        st.markdown("---")
        st.subheader("M10 · Detective Evidence Board")
        show_html(board.build_board(con), 600)
        with st.form("link_form"):
            l1, l2, l3 = st.columns(3)
            la = l1.text_input("Node A")
            lb = l2.text_input("Node B")
            ll = l3.text_input("Label", "suspected link")
            if st.form_submit_button("Draw link") and la.strip() and lb.strip():
                con.execute("INSERT INTO board_links(a, b, label) VALUES (?,?,?)", (la.strip(), lb.strip(), ll.strip()))
                con.commit()
                st.rerun()

    if report is not None:
        st.markdown("---")
        st.subheader("M11 · Export Section 63 BSA Drafts, PDF Package & JSON Dossier")
        if st.button("Generate Section 63 BSA certificate drafts for all records", key="make_certs", type="primary"):
            for ev in vault.list_evidence(con):
                report.make_certificate(con, folder, ev["id"], actor)
            st.success("Section 63 BSA draft certificates saved under exports/")

        if st.button("Build court-ready case package (PDF)", key="make_pkg"):
            out = report.make_case_package(con, folder, actor, case_name)
            st.session_state["pkg"] = out.read_bytes()
            st.success("Case package PDF ready")

        if "pkg" in st.session_state:
            st.download_button(
                "Download case package PDF",
                st.session_state["pkg"],
                f"{db.safe_name(case_name)}_case_package.pdf",
                mime="application/pdf",
                key="dl_pkg",
            )

        dossier_json = report.build_json_dossier(con, case_name, actor)
        st.download_button(
            "Download structured case dossier (JSON)",
            data=dossier_json,
            file_name=f"{db.safe_name(case_name)}_dossier_{datetime.now(db.IST).strftime('%Y%m%d_%H%M')}.json",
            mime="application/json",
            key="dl_json",
        )


def tab_tests():
    st.subheader("M12 · Known-answer evaluation suite")
    if st.button("Run the test suite", key="run_eval", type="primary"):
        try:
            with st.spinner("Running evaluation suite..."):
                st.session_state["eval"] = evaluate.run_all()
        except FileNotFoundError as e:
            st.error(str(e))

    if "eval" in st.session_state:
        df, s = st.session_state["eval"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Chat precision", f"{s['chat']['precision']}%")
        c2.metric("Chat recall", f"{s['chat']['recall']}%")
        c3.metric("OCR fields right", f"{s['ocr_overall']}%")
        c4.metric("Audio verdicts right", s["audio"])
        st.write(f"**Cross-complaint links:** {s['links']} | **Time-zone alignment:** {s['time zone']}")
        st.dataframe(df, width="stretch", hide_index=True)
        st.download_button("Download results (CSV)", df.to_csv(index=False).encode("utf-8"), "sakshya_test_results.csv", key="dl_eval")


run_tab(tabs[0], tab_vault)
run_tab(tabs[1], tab_audio, "audio_enf")
run_tab(tabs[2], tab_chats_calls, "chat")
run_tab(tabs[3], tab_upi_hops, "ocr_money")
run_tab(tabs[4], tab_links_qa, "engine")
run_tab(tabs[5], tab_alibi_replay, "alibi", "questions")
run_tab(tabs[6], tab_readiness_board_export, "readiness")
run_tab(tabs[7], tab_tests, "evaluate")
