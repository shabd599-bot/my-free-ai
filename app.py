 import streamlit as st
import hashlib
import json
import re
import math
from datetime import datetime, timezone, timedelta
import pandas as pd
from groq import Groq

st.set_page_config(page_title="SAKSHYA | Cyber Cell Workbench", page_icon="⚖️", layout="wide")

st.title("⚖️ SAKSHYA — Digital Evidence Investigation Workbench")
st.caption("Hackathon Prototype | Every machine output is an investigative lead, NOT a court verdict or legal opinion.")

if "evidence_vault" not in st.session_state:
    st.session_state.evidence_vault = []
if "custody_log" not in st.session_state:
    st.session_state.custody_log = []
if "entities" not in st.session_state:
    st.session_state.entities = []
if "reviewer_decisions" not in st.session_state:
    st.session_state.reviewer_decisions = {}

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

def append_custody_event(actor, action, object_id, details):
    prev_hash = st.session_state.custody_log[-1]["hash"] if st.session_state.custody_log else "GENESIS"
    event_body = {
        "actor": actor,
        "action": action,
        "object_id": object_id,
        "details": details,
        "timestamp_ist": datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST")
    }
    record = {"event": event_body, "prev_hash": prev_hash}
    canonical = json.dumps(record, sort_keys=True, separators=(',', ':')).encode('utf-8')
    record["hash"] = hashlib.sha256(canonical).hexdigest()
    st.session_state.custody_log.append(record)

def verify_custody_chain():
    prev = "GENESIS"
    for rec in st.session_state.custody_log:
        body = {"event": rec["event"], "prev_hash": rec["prev_hash"]}
        if rec["prev_hash"] != prev:
            return False
        canonical = json.dumps(body, sort_keys=True, separators=(',', ':')).encode('utf-8')
        if hashlib.sha256(canonical).hexdigest() != rec["hash"]:
            return False
        prev = rec["hash"]
    return True

tab1, tab2, tab3, tab4 = st.tabs([
    "1️⃣ SEAL & ANALYSE (M1, M3, M4)",
    "2️⃣ LINK & TIMELINE (M8, M10, M14)",
    "3️⃣ REASON & ALIBI (M5, M6, M7)",
    "4️⃣ PRESENT & AUDIT (M9 & Export)"
])

with tab1:
    st.header("Stage 1: Seal & Analyse Evidence")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("M1. Evidence Intake & SHA-256 Vault")
        source_type = st.selectbox("Acquisition Boundary:", [
            "User-supplied file (screenshot/chat export)",
            "Device acquisition (logical extraction)",
            "Provider response (bank/telecom record under BNSS Sec 94)"
        ])
        submitted_by = st.text_input("Submitted By:", value="COMPLAINANT-A")
        pasted_text = st.text_area("Paste Synthetic Scam Chat / Complaint Text:", height=130,
            placeholder="Example: CBI Digital Arrest warrant issued! Turant Rs 50,000 bhejo UPI fraud.desk@ybl par from +919876543210")

        if st.button("🔒 Seal Evidence & Extract"):
            if pasted_text.strip():
                raw_bytes = pasted_text.encode("utf-8")
                ev_id = f"EV-2026-{len(st.session_state.evidence_vault)+1:04d}"
                sha256_digest = hashlib.sha256(raw_bytes).hexdigest()

                item = {
                    "evidence_id": ev_id,
                    "sha256": sha256_digest,
                    "acquisition_type": source_type,
                    "submitted_by": submitted_by,
                    "intake_time_ist": datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST"),
                    "text_content": pasted_text
                }
                st.session_state.evidence_vault.append(item)
                append_custody_event("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA-256={sha256_digest[:16]}...")

                upis = re.findall(r'[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}', pasted_text)
                phones = re.findall(r'(?:\+91[\-\s]?)?[6-9]\d{9}', pasted_text)
                amounts = re.findall(r'(?:Rs\.?|INR|₹)\s?[\d,]+(?:\.\d{2})?', pasted_text, re.IGNORECASE)

                for u in set(upis):
                    st.session_state.entities.append({"type": "UPI ID", "value": u.lower(), "source_id": ev_id, "label": "Identifier observed in"})
                for p in set(phones):
                    st.session_state.entities.append({"type": "Phone Number", "value": p.strip(), "source_id": ev_id, "label": "Identifier observed in"})
                for a in set(amounts):
                    st.session_state.entities.append({"type": "Amount", "value": a.strip(), "source_id": ev_id, "label": "Amount referenced in"})

                st.success(f"Sealed as **{ev_id}** | SHA-256: `{sha256_digest}`")
            else:
                st.warning("Please paste synthetic text first.")

    with col2:
        st.subheader("M3. Hinglish Scam Lexicon Scanner")
        if st.session_state.evidence_vault:
            selected_ev = st.selectbox("Select Sealed Item:", [e["evidence_id"] for e in st.session_state.evidence_vault])
            ev_obj = next(e for e in st.session_state.evidence_vault if e["evidence_id"] == selected_ev)

            lexicon = ["digital arrest", "warrant", "cbi", "rbi", "turant", "bhejo", "transfer", "block", "kyc", "police", "customs", "parcel", "drugs", "money laundering", "arrest hoge"]
            found_terms = [term for term in lexicon if term in ev_obj["text_content"].lower()]

            st.info(ev_obj["text_content"])
            if found_terms:
                st.warning(f"⚠️ **Candidate Scam Spans Flagged:** `{', '.join(found_terms)}`")
                st.caption("Caveat: A phrase match is an investigative lead, never proof of extortion or fraud.")
                decision = st.radio("Human-in-the-Loop Review:", ["Pending", "Accept Flag as Lead", "Reject (Benign)"], key=f"rev_{selected_ev}")
                if st.button("Save Review Decision", key=f"btn_{selected_ev}"):
                    st.session_state.reviewer_decisions[selected_ev] = decision
                    append_custody_event("INVESTIGATOR-01", "HUMAN_REVIEW", selected_ev, decision)
                    st.success("Decision logged to custody chain.")
            else:
                st.write("Result: **Inconclusive / No Lexicon Match**")

    if st.session_state.evidence_vault:
        st.divider()
        st.subheader("Sealed Evidence Manifest (Read-Only)")
        st.dataframe(pd.DataFrame(st.session_state.evidence_vault)[["evidence_id", "sha256", "acquisition_type", "submitted_by", "intake_time_ist"]], use_container_width=True)

with tab2:
    st.header("Stage 2: Cross-Evidence Linking (M14 & M10)")
    st.caption("Rule: Shared UPI IDs or phone numbers are labelled as 'Identifier Match', NEVER 'Proof of Ownership'.")
    if st.session_state.entities:
        df_ent = pd.DataFrame(st.session_state.entities)
        st.dataframe(df_ent, use_container_width=True)

        grouped = df_ent.groupby(["type", "value"])["source_id"].apply(list).reset_index()
        matches = grouped[grouped["source_id"].apply(lambda x: len(set(x)) > 1)]
        if not matches.empty:
            st.error("🔗 **Cross-Evidence Identifier Matches Detected:**")
            for _, row in matches.iterrows():
                st.markdown(f"- **{row['type']}** `{row['value']}` appears in multiple records: `{', '.join(set(row['source_id']))}` *(Identifier match only; verify ownership via bank KYC under BNSS Sec 94)*.")
        else:
            st.info("Seal a second complaint with the same UPI ID or phone number in Tab 1 to see automatic linking.")
    else:
        st.info("No identifiers extracted yet.")

with tab3:
    st.header("Stage 3: Cited Case Q&A (M5), Alibi Check (M6) & Neutral Questions (M7)")
    col_q, col_alibi = st.columns(2)

    with col_q:
        st.subheader("M5. Cited Case Q&A (Refuses Without Proof)")
        question = st.text_input("Ask a question about the sealed evidence:", placeholder="e.g., Which UPI ID was mentioned?")
        if st.button("Ask Cited Q&A"):
            if not st.session_state.evidence_vault:
                st.warning("Seal evidence in Tab 1 first.")
            elif question.strip():
                corpus = "\n\n".join([f"[{e['evidence_id']} | SHA256:{e['sha256'][:12]}]\n{e['text_content']}" for e in st.session_state.evidence_vault])
                system_prompt = """
                You are the SAKSHYA Cited Case Q&A module (M5).
                1. Answer ONLY using facts explicitly in the Case Corpus below.
                2. Cite the exact Evidence ID (e.g., EV-2026-0001) after every factual claim.
                3. NEVER change any number, amount, phone number, or UPI ID.
                4. NEVER state someone is guilty or owns an account.
                5. If the corpus does not contain enough information, reply EXACTLY: 'REFUSAL: The sealed case files do not contain enough information to answer this question.'
                """
                res = client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": f"CORPUS:\n{corpus}\n\nQUESTION: {question}"}],
                    temperature=0.0
                )
                ans = res.choices[0].message.content
                if "REFUSAL:" in ans:
                    st.error(ans)
                else:
                    st.success(ans)

    with col_alibi:
        st.subheader("M6. Alibi Geospatial Cross-Check (Haversine)")
        c1, c2 = st.columns(2)
        lat1 = c1.number_input("Claimed Latitude:", value=27.2152, format="%.4f")
        lon1 = c2.number_input("Claimed Longitude:", value=78.0125, format="%.4f")
        lat2 = c1.number_input("Photo/Record Latitude:", value=27.2580, format="%.4f")
        lon2 = c2.number_input("Photo/Record Longitude:", value=78.0450, format="%.4f")
        tol = st.slider("Tolerance Window (km):", 0.5, 20.0, 2.0)

        if st.button("Check Alibi Distance"):
