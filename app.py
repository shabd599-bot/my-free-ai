import streamlit as st
import hashlib, json, re, math
from datetime import datetime, timezone, timedelta
import pandas as pd
from groq import Groq

st.set_page_config(page_title="SAKSHYA | Cyber Cell Workbench", page_icon="⚖️", layout="wide")
st.title("⚖️ SAKSHYA — Digital Evidence Investigation Workbench")
st.caption("Hackathon Prototype | Every output is an investigative lead, NOT a court verdict or legal opinion.")

for key in ["vault", "log", "entities", "reviews"]:
    if key not in st.session_state:
        st.session_state[key] = {} if key == "reviews" else []

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

def log_custody(actor, action, obj_id, details):
    prev = st.session_state.log[-1]["hash"] if st.session_state.log else "GENESIS"
    rec = {"event": {"actor": actor, "action": action, "id": obj_id, "details": details, "time": datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST")}, "prev_hash": prev}
    rec["hash"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
    st.session_state.log.append(rec)

def verify_chain():
    prev = "GENESIS"
    for r in st.session_state.log:
        check = hashlib.sha256(json.dumps({"event": r["event"], "prev_hash": r["prev_hash"]}, sort_keys=True).encode()).hexdigest()
        if r["prev_hash"] != prev or check != r["hash"]:
            return False
        prev = r["hash"]
    return True

t1, t2, t3, t4 = st.tabs(["1️⃣ SEAL & ANALYSE (M1,M3,M4)", "2️⃣ LINK BOARD (M10,M14)", "3️⃣ CITED Q&A & ALIBI (M5,M6,M7)", "4️⃣ AUDIT & EXPORT (M9)"])

with t1:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("M1. Evidence Intake & SHA-256 Vault")
        src = st.selectbox("Acquisition Type:", ["User-supplied file (screenshot/chat)", "Device acquisition", "Provider response (BNSS Sec 94)"])
        by = st.text_input("Submitted By:", "COMPLAINANT-A")
        txt = st.text_area("Paste Synthetic Scam Chat / Log:", height=120, placeholder="CBI Digital Arrest warrant! Turant Rs 50,000 bhejo UPI fraud.desk@ybl par from +919876543210")
        if st.button("🔒 Seal Evidence & Extract"):
            if txt.strip():
                ev_id = f"EV-2026-{len(st.session_state.vault)+1:04d}"
                h = hashlib.sha256(txt.encode()).hexdigest()
                st.session_state.vault.append({"evidence_id": ev_id, "sha256": h, "source": src, "by": by, "time": datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST"), "text": txt})
                log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
                for u in set(re.findall(r'[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}', txt)):
                    st.session_state.entities.append({"type": "UPI ID", "value": u.lower(), "source_id": ev_id, "relation": "Identifier observed in"})
                for p in set(re.findall(r'(?:\+91[\-\s]?)?[6-9]\d{9}', txt)):
                    st.session_state.entities.append({"type": "Phone", "value": p.strip(), "source_id": ev_id, "relation": "Identifier observed in"})
                st.success(f"Sealed **{ev_id}** | SHA-256: `{h}`")
    with c2:
        st.subheader("M3. Hinglish Scam Lexicon Scanner")
        if st.session_state.vault:
            sel = st.selectbox("Select Item:", [e["evidence_id"] for e in st.session_state.vault])
            obj = next(e for e in st.session_state.vault if e["evidence_id"] == sel)
            hits = [w for w in ["digital arrest", "warrant", "cbi", "rbi", "turant", "bhejo", "transfer", "block", "kyc", "police", "customs"] if w in obj["text"].lower()]
            st.info(obj["text"])
            if hits:
                st.warning(f"⚠️ Candidate Scam Spans: `{', '.join(hits)}` (Lead only, not proof of guilt)")
                dec = st.radio("Human Review:", ["Pending", "Accept as Lead", "Reject (Benign)"], key=f"r_{sel}")
                if st.button("Save Decision", key=f"b_{sel}"):
                    st.session_state.reviews[sel] = dec
                    log_custody("OFFICER-01", "HUMAN_REVIEW", sel, dec)
                    st.success("Logged to custody chain.")
    if st.session_state.vault:
        st.dataframe(pd.DataFrame(st.session_state.vault)[["evidence_id", "sha256", "source", "by", "time"]], use_container_width=True)

with t2:
    st.subheader("M14 & M10. Entity Resolution (Identifier Match != Ownership)")
    if st.session_state.entities:
        df_e = pd.DataFrame(st.session_state.entities)
        st.dataframe(df_e, use_container_width=True)
        grp = df_e.groupby(["type", "value"])["source_id"].apply(list).reset_index()
        for _, r in grp[grp["source_id"].apply(lambda x: len(set(x)) > 1)].iterrows():
            st.error(f"🔗 **{r['type']} `{r['value']}`** matched across `{', '.join(set(r['source_id']))}` *(Observation only; verify ownership via KYC)*")
    else:
        st.info("Seal evidence in Tab 1 first.")

with t3:
    q_col, a_col = st.columns(2)
    with q_col:
        st.subheader("M5. Cited Case Q&A (Refuses Without Proof)")
        q = st.text_input("Ask about sealed evidence:")
        if st.button("Ask Cited Q&A") and q.strip() and st.session_state.vault:
            corp = "\n".join([f"[{e['evidence_id']}] {e['text']}" for e in st.session_state.vault])
            res = client.chat.completions.create(model="llama-3.3-70b-versatile", temperature=0, messages=[
                {"role": "system", "content": "Answer ONLY from the CORPUS. Cite exact Evidence IDs like [EV-2026-0001]. Never alter numbers/IDs or claim guilt/ownership. If missing, reply EXACTLY: REFUSAL: Insufficient evidence in sealed case files."},
                {"role": "user", "content": f"CORPUS:\n{corp}\n\nQ: {q}"}
            ])
            ans = res.choices[0].message.content
            st.error(ans) if "REFUSAL:" in ans else st.success(ans)
    with a_col:
        st.subheader("M6. Alibi Haversine Check")
        lat1, lon1 = st.number_input("Claimed Lat:", value=27.2152, format="%.4f"), st.number_input("Claimed Lon:", value=78.0125, format="%.4f")
        lat2, lon2 = st.number_input("Photo EXIF Lat:", value=27.2580, format="%.4f"), st.number_input("Photo EXIF Lon:", value=78.0450, format="%.4f")
        if st.button("Check Distance"):
            d = 6371.0 * 2 * math.asin(math.sqrt(math.sin(math.radians(lat2-lat1)/2)**2 + math.cos(math.radians(lat1))*math.cos(math.radians(lat2))*math.sin(math.radians(lon2-lon1)/2)**2))
            st.warning(f"Candidate Inconsistency: {d:.2f} km apart (Caveat: GPS/clock drift possible)") if d > 2.0 else st.success(f"Consistent: {d:.2f} km")

with t4:
    st.subheader("M9. Documentation Readiness & Tamper-Evident Log")
    st.warning("⚠️ Readiness measures documentation completeness ONLY—NOT court admissibility.")
    ok = verify_chain()
    st.table(pd.DataFrame([
        {"Check": "M1: SHA-256 Hash Recorded on Intake", "Status": "PASS" if st.session_state.vault else "FAIL"},
        {"Check": "Part IV: Hash-Chained Custody Log Valid", "Status": "PASS" if (st.session_state.vault and ok) else "FAIL"},
        {"Check": "Rule 5: Human Review Decision Logged", "Status": "PASS" if st.session_state.reviews else "PENDING"},
        {"Check": "BSA Sec 63 Certificate Verified by Officer", "Status": "MANUAL REVIEW REQUIRED"}
    ]))
    if st.session_state.vault:
        st.json(st.session_state.log)
        st.download_button("📥 Download Case Manifest (JSON)", json.dumps({"vault": st.session_state.vault, "entities": st.session_state.entities, "custody_log": st.session_state.log}, indent=2), "sakshya_manifest.json")
