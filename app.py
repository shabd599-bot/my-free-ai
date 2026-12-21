"""SAKSHYA - run with:  streamlit run app.py

This is the FRONTEND.  Each tab is one small function (tab_xxx) that calls the BACKEND files in sakshya/.
A tab switches itself on as soon as the backend files it needs exist, so you can build step by step."""
import importlib
from datetime import date, datetime, time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from sakshya import db, vault                      # the two files every step needs

st.set_page_config(page_title="SAKSHYA", page_icon="\U0001F50E", layout="wide")

WHY = {}                                           # module name -> why it could not be loaded


def opt(name):
    """Load sakshya/<name>.py if it exists.  Returns None (and remembers why) if it does not yet."""
    try:
        return importlib.import_module(f"sakshya.{name}")
    except ModuleNotFoundError as e:
        WHY[name] = ("file not written yet" if e.name == f"sakshya.{name}"
                     else f"it needs {e.name!r}: install it with  pip install -r requirements.txt")
        return None


MODS = {n: opt(n) for n in ["engine", "pipeline", "chat", "calls", "ocr_money", "audio_enf", "board", "llm", "qa",
                            "readiness", "replay", "alibi", "questions", "report", "timecheck", "source_view",
                            "evaluate"]}
engine, pipeline, chat, calls, ocr_money, audio_enf, board, llm, qa, readiness, replay, alibi, questions, report, \
    timecheck, source_view, evaluate = MODS.values()


@st.cache_resource
def get_case(name):
    return db.open_case(name)


# ------------------------------------------------------------------ sidebar
st.sidebar.title("\U0001F50E SAKSHYA")
st.sidebar.caption("Offline AI workbench for digital evidence")
case_name = st.sidebar.text_input("Case name", "", placeholder="e.g. FIR 12/2026", key="case_name")
actor = st.sidebar.text_input("Your name (goes in the custody log)", "Investigator", key="actor")
con, folder = get_case(case_name)
if st.session_state.get("shown_case") != case_name:      # another case was opened: forget the results of the previous one
    for k in [k for k in st.session_state if k == "pkg" or k.startswith(("chat_EV", "enf_EV", "ocr_EV", "edit_EV"))]:
        del st.session_state[k]
    st.session_state["shown_case"] = case_name
if pipeline is not None:
    if st.sidebar.button("Analyse everything", key="analyse_all"):
        with st.spinner("Reading chats, OCR-ing screenshots, checking audio..."):
            problems = pipeline.run_all(con, actor)
        st.sidebar.success("Done")
        for p in problems:
            st.sidebar.warning(p)
n_ev = con.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
st.sidebar.metric("Evidence items", n_ev)
st.sidebar.caption("SAKSHYA gives investigative LEADS for human review. It never decides guilt.")
with st.sidebar.expander("Clear all stored data"):
    st.caption("Deletes every case on this laptop: sealed copies, findings, custody logs and exports. "
               "Your original files are not touched. This cannot be undone.")
    sure = st.checkbox("I understand, delete everything", key="wipe_sure")
    if st.button("Delete all cases", key="wipe", disabled=not sure):
        get_case.clear()
        db.delete_all_cases()
        st.session_state.clear()
        st.rerun()


def show_html(html, height):
    """st.iframe is the new name of components.html (falls back for older Streamlit)."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height, scrolling=True)


def pick(kind, key):
    items = vault.list_evidence(con, kind)
    if not items:
        st.info(f"No '{kind}' evidence yet - add it in the Vault tab.")
        return None
    labels = {e["id"]: f"{e['id']} - {e['filename']}" for e in items}
    return st.selectbox("Evidence item", list(labels), format_func=labels.get, key=key)


def run_tab(container, fn, *needs):
    """Show the tab if every backend file it needs exists, otherwise explain what to build."""
    with container:
        missing = [n for n in needs if MODS.get(n) is None]
        if missing:
            st.info("This tab switches on when these backend files work: "
                    + ", ".join(f"sakshya/{n}.py ({WHY.get(n, '')})" for n in missing))
        else:
            try:
                fn()
            except Exception as e:             # show the error in this tab only: the tabs after it still work
                st.exception(e)


tabs = st.tabs(["1 Vault", "2 Audio", "3 Chats", "4 UPI & money", "5 Links & review", "6 Ask the case",
                "7 Alibi & questions", "8 Replay & time", "9 Readiness", "10 Board", "11 Export", "12 Test results"])

# ------------------------------------------------------------------ M1 vault
def tab_vault():
    st.subheader("M1 \u00b7 Evidence Vault & Custody")
    files = st.file_uploader("Add evidence files", accept_multiple_files=True, key="uploader")
    c1, c2, c3 = st.columns(3)
    owner = c1.text_input("Whose evidence? (e.g. Complaint-1)", key="owner")
    note = c2.text_input("Where did the file come from?", key="note")
    kind_choice = c3.selectbox("Type", ["auto-detect"] + vault.KINDS, key="kind_choice")
    if st.button("Seal evidence (hash + log)", key="seal") and files:
        for f in files:
            kind = vault.guess_kind(f.name) if kind_choice == "auto-detect" else kind_choice
            ev_id, new = vault.add_evidence(con, folder, f.name, f.getvalue(), kind, owner, note, actor)
            if new:                            # a normal if/else: Streamlit prints the value of a bare "a if x else b" line
                st.success(f"{f.name} -> {ev_id}")
            else:
                st.warning(f"{f.name} already in vault as {ev_id}")
    ev_df = pd.read_sql_query("SELECT id, filename, kind, owner, sha256, size, added_at, source_note FROM evidence", con)
    st.dataframe(ev_df, width="stretch", hide_index=True)
    if st.button("Verify all hashes", key="verify"):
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
    st.dataframe(pd.read_sql_query(
        "SELECT ts, evidence_id, action, actor, substr(detail,1,80) AS detail, substr(entry_hash,1,12) AS hash "
        "FROM custody ORDER BY id DESC LIMIT 100", con), width="stretch", hide_index=True)

# ------------------------------------------------------------------ M2 audio
def tab_audio():
    st.subheader("M2 \u00b7 Audio authenticity (mains-hum / ENF)")
    st.caption("Tracks the 50 Hz electrical hum in a recording. A sudden jump can mean two recordings were joined. "
               "A flag is a lead for an expert, not proof.")
    ev_id = pick("audio", "audio_pick")
    if ev_id:
        ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
        st.audio(open(ev["stored_path"], "rb").read())
        if st.button("Run ENF analysis", key="run_enf"):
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

# ------------------------------------------------------------------ M3 chats
def tab_chats():
    st.subheader("M3 \u00b7 Hinglish chat analysis")
    ev_id = pick("chat", "chat_pick")
    if ev_id and st.button("Analyse chat", key="run_chat"):
        st.session_state[f"chat_{ev_id}"] = chat.analyse_chat(con, ev_id, actor)
    if ev_id and f"chat_{ev_id}" in st.session_state:
        df = st.session_state[f"chat_{ev_id}"]
        st.dataframe(df, width="stretch", hide_index=True)
        st.markdown("**Identifiers found**")
        st.dataframe(pd.read_sql_query(
            "SELECT etype AS type, value, location FROM entities WHERE evidence_id=? ORDER BY etype", con,
            params=(ev_id,)), width="stretch", hide_index=True)

# ------------------------------------------------------------------ M4 UPI
def tab_upi():
    st.subheader("M4 \u00b7 OCR & money-trail")
    ev_id = pick("upi", "upi_pick")
    if ev_id:
        ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
        st.image(ev["stored_path"], width=260)
        if st.button("Read screenshot (OCR)", key="run_ocr"):
            text = ocr_money.ocr_image(ev["stored_path"])
            st.session_state[f"ocr_{ev_id}"] = (text, ocr_money.parse_upi_text(text))
        if f"ocr_{ev_id}" in st.session_state:
            text, tx = st.session_state[f"ocr_{ev_id}"]
            with st.expander("Raw OCR text"):
                st.code(text)
            st.caption("Check the values - OCR can make mistakes. Fix them, then confirm.")
            edited = st.data_editor(pd.DataFrame([tx]), key=f"edit_{ev_id}", hide_index=True, width="stretch")
            if st.button("Confirm & save payment", key="save_tx"):
                row = edited.iloc[0].to_dict()
                typed = {k: "" if pd.isna(row[k]) else str(row[k]).strip() for k in ("amount", "ts")}
                row["amount"], row["ts"] = ocr_money.clean_amount(typed["amount"]), ocr_money.clean_time(typed["ts"])
                bad = [f"'{v}'" for k, v in typed.items() if v and not row[k]]
                if bad:
                    st.error(f"Not saved: cannot read {' and '.join(bad)}. Type an amount like 48000 and a time like 07/12/2026 12:05")
                else:
                    ocr_money.save_transaction(con, ev_id, row, actor)
                    st.success("Saved")
    st.markdown("**All payments**")
    tx_df = pd.read_sql_query("SELECT evidence_id, ts, payer, payee, amount, utr FROM transactions ORDER BY ts", con)
    st.dataframe(tx_df, width="stretch", hide_index=True)
    if not tx_df.empty:
        st.markdown("**Money received per account**")
        st.dataframe(tx_df.groupby("payee")["amount"].agg(["count", "sum"]).rename(columns={"count": "payments", "sum": "total \u20b9"}))

# ------------------------------------------------------------------ M14 links + review
def tab_links():
    st.subheader("M14 \u00b7 Evidence Intelligence Engine - links & human review")
    if st.button("Rebuild links", key="rebuild"):
        engine.link_findings(con)
    st.markdown("**Identifiers shared between evidence items**")
    st.dataframe(engine.shared_identifiers(con), width="stretch", hide_index=True)
    st.markdown("**Findings - accept, edit or reject each lead (every decision is logged)**")
    fdf = pd.read_sql_query("SELECT id, module, severity, title, detail, evidence_id, location, status, note FROM findings ORDER BY id", con)
    if fdf.empty:
        st.info("No findings yet. Click 'Analyse everything' in the sidebar.")
    else:
        fdf["source"] = [db.cite(con, e, l) for e, l in zip(fdf["evidence_id"], fdf["location"])]
        shown = fdf[["id", "module", "title", "detail", "source", "status", "note"]]
        edited = st.data_editor(
            shown, key="findings_editor", hide_index=True, width="stretch",
            disabled=["id", "module", "title", "detail", "source"],
            column_config={"status": st.column_config.SelectboxColumn("status", options=["new", "accepted", "edited", "rejected"])})
        if st.button("Save review decisions", key="save_review"):
            for old, new in zip(shown.itertuples(), edited.itertuples()):
                if old.status != new.status or (old.note or "") != (new.note or ""):
                    con.execute("UPDATE findings SET status=?, note=? WHERE id=?", (new.status, new.note or "", new.id))
                    ev = fdf.loc[fdf["id"] == new.id, "evidence_id"].iloc[0]
                    db.log_custody(con, ev, f"REVIEW_{new.status.upper()}", actor, f"finding {new.id}: {new.title[:60]}")
            con.commit()
            st.success("Decisions saved and logged")

        if source_view is not None:
            st.markdown("**Original record - inspect the source behind any finding**")
            labels = {int(r.id): f"#{r.id}  {r.title[:70]}" for r in fdf.itertuples()}
            pid = st.selectbox("Finding", list(labels), format_func=labels.get, key="src_pick")
            row = fdf[fdf["id"] == pid].iloc[0]
            ctx = source_view.context(con, row["evidence_id"], row["location"])
            st.caption(f"Source: {row['source']}   (\u25b6 marks the exact line)")
            if ctx["kind"] in ("chat", "calls"):
                st.dataframe(ctx["rows"], width="stretch", hide_index=True)
            elif ctx["kind"] == "upi":
                st.image(ctx["path"], width=320)
            elif ctx["kind"] == "audio":
                st.audio(open(ctx["path"], "rb").read(), start_time=ctx["start"])

# ------------------------------------------------------------------ M5 Q&A
def tab_ask():
    st.subheader("M5 \u00b7 Ask the case (every answer cites its source)")
    q = st.text_input("Question (English or Hinglish)", "", placeholder="e.g. paise kisko transfer karne ko kaha?", key="qa_q")
    c1, c2 = st.columns([1, 2])
    use_llm = c1.checkbox("Use local LLM (Ollama) to phrase the answer", key="qa_llm")
    model = c2.text_input("Ollama model", llm.DEFAULT_MODEL, key="qa_model")
    c1.caption("Ollama running: " + ("yes" if llm.available() else "no (extractive mode works fine)"))
    if st.button("Ask", key="qa_ask") and q:
        a = qa.answer(con, q, use_llm, model)
        st.caption(f"Mode: {a['mode']}")
        if a["warning"]:
            st.warning(a["warning"])
            if a.get("raw"):
                with st.expander("What the language model said (not used)"):
                    st.text(a["raw"])
        st.write(a["text"])
        for h in a["sources"]:
            st.markdown(f"- **[{h['n']}]** `{h['cite']}` - {h['text'][:160]}")

# ------------------------------------------------------------------ M6 + M7
def tab_alibi():
    st.subheader("M6 \u00b7 Alibi cross-check  &  M7 \u00b7 Question assistant")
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
        if st.form_submit_button("Add alibi claim"):
            if person.strip() and idents.strip():
                alibi.add_alibi(con, person, idents, f"{d1} {t1}", f"{d2} {t2}", claim)
            else:
                st.warning("Fill in the person and at least one phone number or UPI ID.")
    st.dataframe(pd.read_sql_query("SELECT person, identifiers, start_ts, end_ts, claim FROM alibis", con),
                 width="stretch", hide_index=True)
    if st.button("Check alibis against the evidence", key="check_alibi"):
        res = alibi.check_alibis(con)
        if len(res):
            st.dataframe(res, width="stretch", hide_index=True)
        else:
            st.success("No conflicts found")
    st.markdown("---")
    if st.button("Generate questions for the interrogation", key="gen_q"):
        for i, item in enumerate(questions.generate(con), 1):
            st.markdown(f"**{i}.** {item['question']}")
            st.caption(f"Evidence: {item['sources']}")

# ------------------------------------------------------------------ M8 replay
def tab_replay():
    st.subheader("M8 \u00b7 Case reconstruction replay")
    ev_all = replay.events_df(con)
    if ev_all.empty:
        st.info("No timeline yet - analyse evidence first.")
    else:
        stamps = [t.to_pydatetime() for t in ev_all["ts"]]
        upto = st.select_slider("Replay up to", options=stamps, value=stamps[-1], key="replay_slider",
                                format_func=lambda d: d.strftime("%d %b %H:%M"))
        st.plotly_chart(replay.timeline_figure(ev_all, upto), width="stretch")
        st.dataframe(ev_all[ev_all["ts"] <= upto][["ts", "kind", "description", "source", "source clock"]],
                     width="stretch", hide_index=True)
    if timecheck is not None:
        st.markdown("---")
        st.markdown("**Time zones & timeline integrity** - how the timestamps were aligned")
        st.caption("Each source file can come from a device with a different clock. Set the clock of each file and every "
                   "event is moved to IST (UTC+05:30). Missing or clashing times are listed for manual review.")
        ct = timecheck.clock_table(con)
        if not ct.empty:
            edited_ct = st.data_editor(ct, key="clock_editor", hide_index=True, width="stretch",
                                       disabled=["id", "file", "kind", "set by team"],
                                       column_config={"clock": st.column_config.SelectboxColumn("clock", options=list(timecheck.CLOCKS))})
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

# ------------------------------------------------------------------ M9 readiness
def tab_readiness():
    st.subheader("M9 \u00b7 Documentation readiness")
    score, items = readiness.compute(con)
    fig = go.Figure(go.Indicator(mode="gauge+number", value=score, gauge={"axis": {"range": [0, 100]}}))
    fig.update_layout(height=260, margin=dict(t=20, b=0))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pd.DataFrame(items), width="stretch", hide_index=True)

# ------------------------------------------------------------------ M10 board
def tab_board():
    st.subheader("M10 \u00b7 Detective evidence board (drag the nodes!)")
    show_html(board.build_board(con), 660)
    with st.form("link_form"):
        l1, l2, l3 = st.columns(3)
        la, lb, ll = l1.text_input("Node A"), l2.text_input("Node B"), l3.text_input("Label", "suspected link")
        if st.form_submit_button("Draw my own link") and la and lb:
            con.execute("INSERT INTO board_links(a,b,label) VALUES (?,?,?)", (la.strip(), lb.strip(), ll))
            con.commit()
            st.rerun()

# ------------------------------------------------------------------ export
def tab_export():
    st.subheader("Export")
    if st.button("Generate Section 63 BSA certificate drafts for all records", key="make_certs"):
        for ev in vault.list_evidence(con):
            report.make_certificate(con, folder, ev["id"], actor)
        st.success("Certificates saved in the case folder / exports")
    if st.button("Build court-ready case package (PDF)", key="make_pkg"):
        out = report.make_case_package(con, folder, actor, case_name)
        st.session_state["pkg"] = out.read_bytes()
        st.success("Case package ready")
    if "pkg" in st.session_state:
        st.download_button("Download case package PDF", st.session_state["pkg"], f"{case_name}_case_package.pdf", key="dl_pkg")
    st.caption("Certificate text is a DRAFT - validate the legal format with a qualified expert.")


def tab_tests():
    st.subheader("Test results - examples with known answers")
    st.caption("Measured on a SMALL synthetic suite: 15 labelled chat messages, 5 UPI screenshots (clean, noisy, blurred, tiny), "
               "3 audio files, the planted links of the known-answer case and a time-zone check. These are test results, not promises for real cases.")
    if st.button("Run the test suite", key="run_eval"):
        try:
            with st.spinner("Running tests (about 10 seconds)..."):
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
        ch = s["chat"]
        st.write(f"**Chat:** caught {ch['tp']} scam messages, missed {ch['fn']}, raised {ch['fp']} false alarms, "
                 f"correctly ignored {ch['tn']}.")
        st.write("**OCR accuracy by image quality:** " + ", ".join(f"{k}: {int(v)}%" for k, v in s["ocr_by_condition"].items()))
        st.write(f"**Cross-complaint links:** {s['links']}.   **Time-zone alignment test:** {s['time zone']}.")
        st.markdown("**What the tool got wrong (known limitations)**")
        st.dataframe(df[df["outcome"] != "correct"][["test", "item", "expected", "got", "outcome", "note"]],
                     width="stretch", hide_index=True)
        with st.expander("All test cases"):
            st.dataframe(df, width="stretch", hide_index=True)
        st.download_button("Download results (CSV)", df.to_csv(index=False).encode("utf-8"),
                           "sakshya_test_results.csv", key="dl_eval")


# ------------------------------------------------------------------ switch the tabs on
run_tab(tabs[0], tab_vault)
run_tab(tabs[1], tab_audio, 'audio_enf')
run_tab(tabs[2], tab_chats, 'chat')
run_tab(tabs[3], tab_upi, 'ocr_money')
run_tab(tabs[4], tab_links, 'engine')
run_tab(tabs[5], tab_ask, 'qa', 'llm')
run_tab(tabs[6], tab_alibi, 'alibi', 'questions')
run_tab(tabs[7], tab_replay, 'replay')
run_tab(tabs[8], tab_readiness, 'readiness')
run_tab(tabs[9], tab_board, 'board')
run_tab(tabs[10], tab_export, 'report')
run_tab(tabs[11], tab_tests, 'evaluate')
