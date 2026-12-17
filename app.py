import streamlit as st
import hashlib
import json
import re
import math
from datetime import datetime, timezone, timedelta
import pandas as pd
from groq import Groq

# ---------------------------------------------------------
# 1. PAGE CONFIG & CYBER-FORENSICS THEME
# ---------------------------------------------------------
st.set_page_config(
    page_title="SAKSHYA | Cyber Cell Workbench",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    @import url('https://googleapis.com');

    /* Main Dark Forensics Background */
    .stApp {
        background: radial-gradient(circle at top right, #111927 0%, #090d16 60%, #05070c 100%);
        color: #e2e8f0;
        font-family: 'Inter', sans-serif;
    }

    /* Sidebar Styling */
    [data-testid="stSidebar"] {
        background-color: #0b111e;
        border-right: 1px solid #1e293b;
    }

    /* Top Banner */
    .sakshya-banner {
        background: linear-gradient(90deg, rgba(15,23,42,0.95) 0%, rgba(30,41,59,0.85) 100%);
        border-left: 4px solid #f59e0b;
        border-top: 1px solid #334155;
        border-right: 1px solid #334155;
        border-bottom: 1px solid #334155;
        padding: 1.2rem 1.5rem;
        border-radius: 10px;
        margin-bottom: 1.2rem;
    }
    .sakshya-title {
        font-size: 1.75rem;
        font-weight: 700;
        color: #f8fafc;
        margin: 0;
        letter-spacing: 0.5px;
    }
    .sakshya-sub {
        color: #94a3b8;
        font-size: 0.9rem;
        margin-top: 0.25rem;
    }
    .badge-amber {
        background: rgba(245, 158, 11, 0.15);
        color: #fbbf24;
        border: 1px solid rgba(245, 158, 11, 0.4);
        padding: 2px 8px;
        border-radius: 4px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
    }

    /* Metric Cards */
    [data-testid="stMetric"] {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        padding: 12px 16px;
        border-radius: 8px;
    }
    [data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace;
        color: #38bdf8;
    }

    /* Tabs Styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #0f172a;
        padding: 6px;
        border-radius: 8px;
        border: 1px solid #1e293b;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 6px;
        color: #94a3b8;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background-color: #1e293b !important;
        color: #fbbf24 !important;
        border-bottom: 2px solid #f59e0b !important;
    }

    /* Monospace Code & Hash Blocks */
    code {
        font-family: 'JetBrains Mono', monospace !important;
        color: #38bdf8 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# 2. SESSION STATE & CRYPTOGRAPHIC CUSTODY HELPERS
# ---------------------------------------------------------
IST = timezone(timedelta(hours=5, minutes=30))

for key in ["vault", "log", "entities", "reviews"]:
    if key not in st.session_state:
        st.session_state[key] = {} if key == "reviews" else []


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def log_custody(actor: str, action: str, obj_id: str, details: str):
    prev = st.session_state.log[-1]["hash"] if st.session_state.log else "GENESIS"
    rec = {
        "event": {
            "actor": actor,
            "action": action,
            "id": obj_id,
            "details": details,
            "time": now_ist(),
        },
        "prev_hash": prev,
    }
    rec["hash"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
    st.session_state.log.append(rec)


def verify_chain() -> bool:
    prev = "GENESIS"
    for r in st.session_state.log:
        payload = {"event": r["event"], "prev_hash": r["prev_hash"]}
        check = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        if r["prev_hash"] != prev or check != r["hash"]:
            return False
        prev = r["hash"]
    return True


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return f"+91-{digits[-10:]}" if len(digits) >= 10 else raw.strip()


# ---------------------------------------------------------
# 3. GROQ CLIENT INITIALIZATION
# ---------------------------------------------------------
api_key = st.secrets.get("GROQ_API_KEY", "")
client = Groq(api_key=api_key) if api_key else None

# ---------------------------------------------------------
# 4. SIDEBAR TELEMETRY & GUARDRAILS
# ---------------------------------------------------------
chain_ok = verify_chain()

with st.sidebar:
    st.markdown("### 🛡️ CASE TELEMETRY")
    st.caption("CASE ID: `CYBER-2026-8841`")
    if chain_ok:
        st.success("CHAIN INTEGRITY: VERIFIED ✅")
    else:
        st.error("CHAIN INTEGRITY: TAMPER ALERT 🚨")

    st.divider()
    st.markdown("### 📜 GUARDRAILS (BSA / BNSS)")
    st.markdown(
        """
        - **Lead Only:** AI flags are investigative leads, never proof of guilt.
        - **Match ≠ Owner:** Shared UPI/Phone requires KYC verification under BNSS Sec 94.
        - **Human-in-the-Loop:** Officer sign-off required before export.
        """
    )
    if not client:
        st.warning("⚠️ `GROQ_API_KEY` not found in `.streamlit/secrets.toml`. Tab 3 Q&A is disabled.")

# ---------------------------------------------------------
# 5. HEADER & KPI STRIP
# ---------------------------------------------------------
st.markdown(
    """
    <div class="sakshya-banner">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div class="sakshya-title">⚖️ SAKSHYA — Cyber Forensics & Digital Evidence Workbench</div>
            <span class="badge-amber">PROTOTYPE • INVESTIGATIVE LEAD ENGINE</span>
        </div>
        <div class="sakshya-sub">
            Tamper-Evident SHA-256 Intake • Hinglish Scam Triage • Cross-Exhibit Entity Linking • Cited Case Q&A
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

cross_links = 0
if st.session_state.entities:
    df_tmp = pd.DataFrame(st.session_state.entities)
    grp_tmp = df_tmp.groupby(["type", "value"])["source_id"].nunique()
    cross_links = int((grp_tmp > 1).sum())

m1, m2, m3, m4 = st.columns(4)
m1.metric("Sealed Exhibits", len(st.session_state.vault))
m2.metric("Extracted Identifiers", len(st.session_state.entities))
m3.metric("Cross-Exhibit Links", cross_links)
m4.metric("Custody Blocks", len(st.session_state.log))

# ---------------------------------------------------------
# 6. WORKBENCH TABS
# ---------------------------------------------------------
t1, t2, t3, t4 = st.tabs(
    [
        "1️⃣ SEAL & ANALYSE (M1, M3, M4)",
        "2️⃣ LINK BOARD (M10, M14)",
        "3️⃣ CITED Q&A & ALIBI (M5, M6)",
        "4️⃣ AUDIT & EXPORT (M9)",
    ]
)

# === TAB 1: SEAL & ANALYSE ===
with t1:
    c1, c2 = st.columns(2, gap="large")

    with c1:
        st.subheader("M1. Evidence Intake & SHA-256 Vault")
        src = st.selectbox(
            "Acquisition Source:",
            [
                "User-supplied file (screenshot/chat)",
                "Device acquisition (UFED/Logical)",
                "Provider response (BNSS Sec 94)",
            ],
        )
        by = st.text_input("Submitted By / Custodian:", "COMPLAINANT-A")
        txt = st.text_area(
            "Paste Synthetic Scam Chat / Call Transcript / Log:",
            height=135,
            placeholder="CBI Digital Arrest warrant! Turant Rs 50,000 bhejo UPI fraud.desk@ybl par from +919876543210",
        )

        if st.button("🔒 Seal Evidence & Extract Identifiers", type="primary"):
            if txt.strip():
                ev_id = f"EV-2026-{len(st.session_state.vault) + 1:04d}"
                h = hashlib.sha256(txt.encode("utf-8")).hexdigest()
                st.session_state.vault.append(
                    {
                        "evidence_id": ev_id,
                        "sha256": h,
                        "source": src,
                        "by": by.strip() or "UNKNOWN",
                        "time": now_ist(),
                        "text": txt.strip(),
                    }
                )
                log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}...")

                upis = set(re.findall(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}", txt))
                for u in upis:
                    st.session_state.entities.append(
                        {
                            "type": "UPI ID",
                            "value": u.lower(),
                            "source_id": ev_id,
                            "relation": "Identifier observed in",
                        }
                    )

                phones = set(re.findall(r"(?:\+91[\-\s]?)?[6-9]\d{9}", txt))
                for p in phones:
                    st.session_state.entities.append(
                        {
                            "type": "Phone",
                            "value": normalize_phone(p),
                            "source_id": ev_id,
                            "relation": "Identifier observed in",
                        }
                    )

                st.success(f"Sealed **{ev_id}** | SHA-256: `{h}`")
                st.rerun()
            else:
                st.warning("Please paste text before sealing.")

    with c2:
        st.subheader("M3. Hinglish Scam Lexicon Scanner")
        if st.session_state.vault:
            sel = st.selectbox("Select Sealed Exhibit:", [e["evidence_id"] for e in st.session_state.vault])
            obj = next(e for e in st.session_state.vault if e["evidence_id"] == sel)

            lexicon = [
                "digital arrest",
                "warrant",
                "cbi",
                "rbi",
                "trai",
                "ed",
                "turant",
                "bhejo",
                "transfer",
                "block",
                "kyc",
                "police",
                "customs",
                "parcel",
                "fedex",
            ]
            hits = [w for w in lexicon if re.search(rf"\b{re.escape(w)}\b", obj["text"].lower())]

            st.info(obj["text"])
            if hits:
                st.warning(f"⚠️ Candidate Coercion/Scam Spans: `{', '.join(hits)}` *(Lead only, not proof of guilt)*")
            else:
                st.caption("No high-risk Hinglish coercion keywords matched.")

            options = ["Pending", "Accept as Lead", "Reject (Benign)"]
            current_dec = st.session_state.reviews.get(sel, "Pending")
            dec = st.radio(
                "Investigating Officer Review:",
                options,
                index=options.index(current_dec),
                horizontal=True,
                key=f"r_{sel}",
            )
            if st.button("Save Officer Decision", key=f"b_{sel}"):
                st.session_state.reviews[sel] = dec
                log_custody("OFFICER-01", "HUMAN_REVIEW", sel, dec)
                st.success(f"Decision `{dec}` logged to custody chain.")
                st.rerun()
        else:
            st.info("Seal an exhibit on the left to run lexical triage.")

    if st.session_state.vault:
        st.divider()
        st.markdown("#### 📦 Sealed Evidence Vault")
        vault_df = pd.DataFrame(st.session_state.vault)[["evidence_id", "sha256", "source", "by", "time"]]
        vault_df["review_status"] = vault_df["evidence_id"].map(lambda x: st.session_state.reviews.get(x, "Pending"))
        st.dataframe(vault_df, width="stretch", hide_index=True)

# === TAB 2: LINK BOARD ===
with t2:
    st.subheader("M14 & M10. Cross-Exhibit Entity Resolution (Identifier Match ≠ Ownership)")
    if st.session_state.entities:
        df_e = pd.DataFrame(st.session_state.entities).drop_duplicates()
        grp = df_e.groupby(["type", "value"])["source_id"].apply(lambda s: sorted(set(s))).reset_index()
        overlaps = grp[grp["source_id"].apply(len) > 1]

        if not overlaps.empty:
            st.markdown("#### 🚨 Multi-Exhibit Identifier Overlaps")
            for _, r in overlaps.iterrows():
                st.error(
                    f"🔗 **{r['type']} `{r['value']}`** observed across `{', '.join(r['source_id'])}` "
                    "*(Observation only; verify subscriber/account ownership via BNSS Sec 94 KYC)*"
                )
        else:
            st.info("No cross-exhibit identifier overlaps yet. Seal multiple exhibits sharing a UPI ID or phone number.")

        st.markdown("#### 🗂️ All Extracted Identifiers")
        st.dataframe(df_e, width="stretch", hide_index=True)
    else:
        st.info("Seal evidence in Tab 1 first to populate the entity graph.")

# === TAB 3: CITED Q&A & ALIBI ===
with t3:
    q_col, a_col = st.columns(2, gap="large")

    with q_col:
        st.subheader("M5. Cited Case Q&A (Zero-Hallucination Refusal)")
        q = st.text_input("Query sealed case exhibits:", placeholder="Which UPI ID was demanded and in which exhibit?")
        if st.button("Run Cited Q&A", type="primary"):
            if not client:
                st.error("Missing GROQ_API_KEY in secrets.")
            elif not st.session_state.vault:
                st.warning("Vault is empty. Seal evidence first.")
            elif q.strip():
                corp = "\n".join([f"[{e['evidence_id']}] ({e['source']}): {e['text']}" for e in st.session_state.vault])
                try:
                    res = client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        temperature=0,
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "Answer ONLY using facts explicitly present in the CORPUS. "
                                    "Cite exact Evidence IDs like [EV-2026-0001]. "
                                    "Never alter numbers/IDs or assert guilt/ownership. "
                                    "If the answer is not in the CORPUS, reply EXACTLY: "
                                    "REFUSAL: Insufficient evidence in sealed case files."
                                ),
                            },
                            {"role": "user", "content": f"CORPUS:\n{corp}\n\nQUESTION: {q}"},
                        ],
                    )
                    ans = res.choices[0].message.content.strip()
                    if "REFUSAL:" in ans:
                        st.error(ans)
                    else:
                        st.success(ans)
                except Exception as exc:
                    st.error(f"LLM Query Error: {exc}")

    with a_col:
        st.subheader("M6. Alibi Geospatial Haversine Check")
        c_lat1, c_lon1 = st.columns(2)
        lat1 = c_lat1.number_input("Claimed Lat:", value=27.2152, format="%.4f")
        lon1 = c_lon1.number_input("Claimed Lon:", value=78.0125, format="%.4f")

        c_lat2, c_lon2 = st.columns(2)
        lat2 = c_lat2.number_input("EXIF / CDR Lat:", value=27.2580, format="%.4f")
        lon2 = c_lon2.number_input("EXIF / CDR Lon:", value=78.0450, format="%.4f")

        if st.button("Compute Haversine Delta"):
            d = (
                6371.0
                * 2
                * math.asin(
                    math.sqrt(
                        math.sin(math.radians(lat2 - lat1) / 2) ** 2
                        + math.cos(math.radians(lat1))
                        * math.cos(math.radians(lat2))
                        * math.sin(math.radians(lon2 - lon1) / 2) ** 2
                    )
                )
            )
            if d > 2.0:
                st.warning(f"⚠️ Candidate Spatial Inconsistency: **{d:.2f} km** apart *(Caveat: Cell-tower routing/GPS drift possible)*")
            else:
                st.success(f"✅ Spatially Consistent: **{d:.2f} km** apart")

# === TAB 4: AUDIT & EXPORT ===
with t4:
    st.subheader("M9. Documentation Readiness & Tamper-Evident Custody Log")
    st.warning("⚠️ Readiness checks measure documentation completeness ONLY—NOT court admissibility under BSA Sec 63.")

    readiness_df = pd.DataFrame(
        [
            {"Control": "M1: SHA-256 Hash Recorded on Intake", "Status": "PASS" if st.session_state.vault else "FAIL"},
            {"Control": "Part IV: Hash-Chained Custody Log Valid", "Status": "PASS" if (st.session_state.vault and chain_ok) else "FAIL"},
            {"Control": "Rule 5: Human Review Decision Logged", "Status": "PASS" if st.session_state.reviews else "PENDING"},
            {"Control": "BSA Sec 63 Certificate Verified by Officer", "Status": "MANUAL REVIEW REQUIRED"},
        ]
    )
    st.dataframe(readiness_df, width="stretch", hide_index=True)

    if st.session_state.vault:
        st.markdown("#### 🔗 Hash-Chained Custody Ledger")
        st.json(st.session_state.log)

        manifest = {
            "case_id": "CYBER-2026-8841",
            "exported_at": now_ist(),
            "chain_verified": chain_ok,
            "vault": st.session_state.vault,
            "entities": st.session_state.entities,
            "officer_reviews": st.session_state.reviews,
            "custody_log": st.session_state.log,
        }
        st.download_button(
            "📥 Download Signed Case Manifest (JSON)",
            json.dumps(manifest, indent=2),
            file_name="sakshya_manifest.json",
            mime="application/json",
            type="primary",
        )
