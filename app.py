import streamlit as st
import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
import pandas as pd
import plotly.express as px

try:
    from groq import Groq
except ImportError:
    Groq = None

# ---------------------------------------------------------
# 1. PAGE CONFIG & CLEAN AI WORKSPACE THEME ENGINE
# ---------------------------------------------------------
st.set_page_config(
    page_title="SAKSHYA | Cyber Forensics & Digital Evidence AI",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))

DEFAULT_STATE = {
    "vault": [],
    "log": [],
    "entities": [],
    "reviews": {},
    "payments": [],
    "timeline": [],
    "qa_history": [],
    "cert_generated": False,
    "ncrp_generated": False,
    "tamper_demo": False,
    "dark_mode": False,
    "test_results": None,
}
for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = v


def apply_theme(dark: bool):
    if dark:
        # Deep Charcoal (ChatGPT / Claude Dark Mode)
        bg = "#171717"
        sidebar_bg = "#111111"
        card = "#212121"
        text = "#ECECEC"
        subtext = "#9B9B9B"
        border = "#2F2F2F"
        accent = "#D97757"
        pill_bg = "#2A2522"
        highlight_bg = "rgba(217, 119, 87, 0.18)"
    else:
        # Warm Alabaster (Claude Light Mode)
        bg = "#FAF9F5"
        sidebar_bg = "#F3F2EC"
        card = "#FFFFFF"
        text = "#1F1E1D"
        subtext = "#6B6A65"
        border = "#E5E4DF"
        accent = "#C96442"
        pill_bg = "#F5EBE6"
        highlight_bg = "rgba(201, 100, 66, 0.12)"

    st.markdown(
        f"""
        <style>
        @import url('https://googleapis.com');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        .stApp {{
            background-color: {bg};
            color: {text};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            border-right: 1px solid {border};
        }}
        .sakshya-header {{
            background: transparent;
            border-bottom: 1px solid {border};
            padding: 0.5rem 0 1.25rem 0;
            margin-bottom: 1.25rem;
        }}
        .sakshya-title {{
            font-size: 1.55rem;
            font-weight: 600;
            letter-spacing: -0.02em;
            color: {text};
            margin: 0.35rem 0 0 0;
        }}
        .sakshya-sub {{
            font-size: 0.92rem;
            color: {subtext};
            margin-top: 0.25rem;
        }}
        .pill-badge {{
            display: inline-block;
            background: {pill_bg};
            color: {accent};
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }}
        [data-testid="stMetric"] {{
            background-color: {card};
            border: 1px solid {border};
            padding: 14px 18px;
            border-radius: 12px;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
        }}
        [data-testid="stMetricLabel"] {{
            font-size: 0.8rem;
            color: {subtext};
            font-weight: 500;
        }}
        [data-testid="stMetricValue"] {{
            font-size: 1.5rem;
            font-weight: 600;
            color: {text};
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            border-bottom: 1px solid {border};
            padding-bottom: 6px;
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 8px;
            padding: 6px 14px;
            font-size: 0.88rem;
            font-weight: 500;
            color: {subtext};
            background: transparent;
            border: none;
        }}
        .stTabs [aria-selected="true"] {{
            background-color: {card} !important;
            color: {text} !important;
            border: 1px solid {border} !important;
            box-shadow: 0 1px 2px rgba(0,0,0,0.04);
        }}
        .source-line-box {{
            background-color: {card};
            border: 1px solid {border};
            padding: 16px;
            border-radius: 12px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            line-height: 1.7;
        }}
        .highlight-line {{
            background-color: {highlight_bg};
            border-left: 3px solid {accent};
            padding: 3px 8px;
            border-radius: 4px;
            font-weight: 500;
        }}
        .stButton > button {{
            border-radius: 8px;
            font-weight: 500;
            border: 1px solid {border};
            transition: all 0.15s ease;
        }}
        .stButton > button[kind="primary"] {{
            background-color: {accent};
            color: #FFFFFF;
            border: none;
        }}
        div[data-testid="stForm"] {{
            background-color: {card};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 1.25rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------
# 2. CRYPTOGRAPHIC CUSTODY & EXTRACTION HELPERS
# ---------------------------------------------------------
def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def sha256_str(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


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
    rec["hash"] = sha256_str(json.dumps(rec, sort_keys=True))
    st.session_state.log.append(rec)


def verify_chain() -> tuple[bool, str]:
    if st.session_state.tamper_demo:
        return False, "TAMPER DETECTED at Block #2: Hash mismatch (Simulated Audit Check)"
    prev = "GENESIS"
    for idx, r in enumerate(st.session_state.log):
        payload = {"event": r["event"], "prev_hash": r["prev_hash"]}
        check = sha256_str(json.dumps(payload, sort_keys=True))
        if r["prev_hash"] != prev or check != r["hash"]:
            return False, f"TAMPER DETECTED at Block #{idx + 1}"
        prev = r["hash"]
    return True, "All hashes verified & custody chain intact"


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return f"+91-{digits[-10:]}" if len(digits) >= 10 else raw.strip()


def extract_entities_from_text(ev_id: str, text: str):
    lines = text.splitlines()
    for line_no, line in enumerate(lines, start=1):
        # UPI IDs
        for u in set(re.findall(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}", line)):
            st.session_state.entities.append(
                {
                    "type": "UPI ID",
                    "value": u.lower(),
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        # Indian Mobile Numbers
        for p in set(re.findall(r"(?:\+91[\-\s]?)?[6-9]\d{9}", line)):
            st.session_state.entities.append(
                {
                    "type": "Phone",
                    "value": normalize_phone(p),
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        # Impersonated Aliases
        for alias in re.findall(r"(?:Inspector|DCP|Officer|CBI|RBI)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?", line):
            st.session_state.entities.append(
                {
                    "type": "Alias",
                    "value": alias.strip(),
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        # Crypto Wallets (TRC20 / ERC20)
        for wallet in re.findall(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b", line):
            st.session_state.entities.append(
                {
                    "type": "Crypto Wallet",
                    "value": wallet,
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        # Monetary Amounts (INR)
        for amt in re.findall(r"(?:Rs\.?|INR|₹)\s?([\d,]+)", line, flags=re.IGNORECASE):
            clean_amt = int(amt.replace(",", ""))
            st.session_state.payments.append(
                {
                    "evidence_id": ev_id,
                    "amount_inr": clean_amt,
                    "line_no": line_no,
                    "context": line.strip(),
                }
            )


def seal_evidence(source: str, custodian: str, text: str, clock_tz: str = "IST (UTC+05:30)", event_ts: str = ""):
    ev_id = f"EV-{len(st.session_state.vault) + 1:03d}"
    h = sha256_str(text.strip())
    entry = {
        "evidence_id": ev_id,
        "sha256": h,
        "short_hash": f"#{h[:7]}",
        "source": source,
        "by": custodian.strip() or "OFFICER-01",
        "time": now_ist(),
        "clock_tz": clock_tz,
        "event_ts": event_ts or now_ist(),
        "text": text.strip(),
    }
    st.session_state.vault.append(entry)
    log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
    extract_entities_from_text(ev_id, text.strip())
    st.session_state.timeline.append(
        {
            "evidence_id": ev_id,
            "source": source,
            "raw_timestamp": event_ts if event_ts else "MISSING",
            "source_clock": clock_tz,
            "summary": text.strip().splitlines()[0][:70],
        }
    )
    return entry


# ---------------------------------------------------------
# 3. MULTILINGUAL SCAM & AI-FRAUD LEXICON
# ---------------------------------------------------------
SCAM_PATTERNS = {
    "Authority Impersonation": [
        "cbi", "rbi", "trai", "ed", "ncb", "cyber cell", "customs", "police",
        "inspector vikram", "supreme court", "सीबीआई", "पुलिस", "अधिकारी",
    ],
    "Coercion / Digital Arrest": [
        "digital arrest", "warrant", "arrest", "block", "freeze", "suspend",
        "illegal parcel", "fedex", "गिरफ्तारी", "वारंट", "बंद हो जाएगा",
    ],
    "Urgency / Isolation": [
        "turant", "abhi", "immediately", "within 1 hour", "do not tell anyone",
        "video call", "skype", "तुरंत", "अभी", "किसी को मत बताना",
    ],
    "Payment / Crypto / KYC Demand": [
        "bhejo", "transfer", "upi", "pay", "kyc", "electricity bill", "fine",
        "verification fee", "refund", "usdt", "binance", "पैसे", "भेजो", "भुगतान",
    ],
    "AI Deepfake / Voice Clone Indicator": [
        "voice note", "ai voice", "deepfake", "lip sync", "recorded video",
        "cloned", "synthetic", "आवाज बदली",
    ],
}


def analyze_scam_text(text: str) -> list[dict]:
    findings = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        matched_cats = []
        matched_terms = []
        for cat, words in SCAM_PATTERNS.items():
            hits = [w for w in words if w in low]
            if hits:
                matched_cats.append(cat)
                matched_terms.extend(hits)
        if matched_cats:
            score = min(98, 45 + len(matched_terms) * 14)
            findings.append(
                {
                    "line_no": line_no,
                    "line": line.strip(),
                    "categories": ", ".join(matched_cats),
                    "triggers": ", ".join(sorted(set(matched_terms))),
                    "risk_score": score,
                }
            )
    return findings


# ---------------------------------------------------------
# 4. SYNTHETIC DEMO CASE LOADER
# ---------------------------------------------------------
def load_synthetic_demo():
    for k, v in DEFAULT_STATE.items():
        if k != "dark_mode":
            st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)

    samples = [
        (
            "WhatsApp Chat (Complainant 1)",
            "VICTIM-NEHA",
            "10:14 AM - Inspector Vikram Rathore: CBI Digital Arrest warrant issued against your Aadhaar!\n"
            "10:16 AM - Inspector Vikram Rathore: Stay on Skype video call, do not tell anyone.\n"
            "10:19 AM - Inspector Vikram Rathore: Turant Rs 120000 transfer karo UPI kaushal.trades@okaxis par from +919876543210.",
            "IST (UTC+05:30)",
            "2026-12-22 10:14:00",
        ),
        (
            "WhatsApp Chat (Complainant 2)",
            "VICTIM-ROHAN",
            "02:05 PM - DCP Verma: Your FedEx illegal parcel has been seized by Customs.\n"
            "02:08 PM - DCP Verma: Verification fee Rs 85000 abhi pay karo to kaushal.trades@okaxis or account freeze hoga.\n"
            "02:11 PM - DCP Verma: Call +919876543210 immediately for RBI clearance.",
            "IST (UTC+05:30)",
            "2026-12-22 14:05:00",
        ),
        (
            "SMS & Crypto Laundering Log",
            "VICTIM-AMIT",
            "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. Call Officer Sharma +919123456789 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.",
            "IST (UTC+05:30)",
            "2026-12-22 18:30:00",
        ),
    ]

    for source, custodian, text, clock_tz, event_ts in samples:
        seal_evidence(source, custodian, text, clock_tz, event_ts)


# ---------------------------------------------------------
# 5. SIDEBAR & MAIN UI RENDERING
# ---------------------------------------------------------
apply_theme(st.session_state.dark_mode)

with st.sidebar:
    st.markdown("#### ⚖️ SAKSHYA Workspace")
    st.caption("Next-Gen Indian Cyber Forensics AI")

    if st.button("✨ Load Demo Fraud Case", use_container_width=True, type="primary"):
        load_synthetic_demo()
        st.rerun()

    if st.button("Reset Workspace", use_container_width=True):
        for k, v in DEFAULT_STATE.items():
            if k != "dark_mode":
                st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
        st.rerun()

    st.divider()
    st.markdown("##### Appearance & Integrity")
    dark_toggle = st.toggle("Dark Mode", value=st.session_state.dark_mode)
    if dark_toggle != st.session_state.dark_mode:
        st.session_state.dark_mode = dark_toggle
        st.rerun()

    st.session_state.tamper_demo = st.checkbox(
        "Simulate Hash Tampering", value=st.session_state.tamper_demo
    )
    is_valid, status_msg = verify_chain()
    if is_valid:
        st.caption(f"🟢 {status_msg}")
    else:
        st.error(status_msg)

    st.divider()
    groq_api_key = st.text_input("Groq API Key", type="password", placeholder="gsk_...")

# Clean Minimal Header
st.markdown(
    """
    <div class="sakshya-header">
        <span class="pill-badge">BSA SEC. 63 COMPLIANT • 1930 NCRP READY • SHA-256 SEALED</span>
        <div class="sakshya-title">SAKSHYA Cyber Forensics Workbench</div>
        <div class="sakshya-sub">Cryptographic evidence intake, multilingual & AI-scam forensics, cross-case syndicate linking, and automated 1930 freeze notices.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Top KPI Row
total_ev = len(st.session_state.vault)
total_ent = len(st.session_state.entities)
total_amt = sum(p["amount_inr"] for p in st.session_state.payments)
unique_upis = len({e["value"] for e in st.session_state.entities if e["type"] in ("UPI ID", "Crypto Wallet")})

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Artifacts", total_ev)
c2.metric("Extracted Identifiers", total_ent)
c3.metric("Unique Mule Accounts", unique_upis)
c4.metric("Flagged Demand", f"₹{total_amt:,.0f}")

st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

# Clean Pill Tabs
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "✨ AI Investigator",
        "📥 Evidence Vault",
        "🔍 Scam & AI Forensics",
        "🔗 Syndicate Links",
        "📜 Custody, BSA 63 & 1930",
    ]
)

# --- TAB 1: CHATGPT / CLAUDE STYLE INVESTIGATOR ---
with tab1:
    if not st.session_state.vault:
        st.info("Your vault is empty. Click **✨ Load Demo Fraud Case** in the sidebar or add evidence in **Evidence Vault** to start chatting with your case files.")
    else:
        for item in st.session_state.qa_history:
            with st.chat_message("user"):
                st.write(item["q"])
            with st.chat_message("assistant"):
                st.markdown(item["a"])

        prompt = st.chat_input("Ask anything about the sealed evidence (e.g., 'Which UPI ID links Complainant 1 and Complainant 2?')...")
        if prompt:
            with st.chat_message("user"):
                st.write(prompt)

            context_blob = "\n\n".join(
                [f"[{v['evidence_id']} - {v['source']}]\n{v['text']}" for v in st.session_state.vault]
            )
            if groq_api_key and Groq is not None:
                try:
                    client = Groq(api_key=groq_api_key)
                    resp = client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        messages=[
                            {
                                "role": "system",
                                "content": "You are a concise, precise cyber forensics AI assistant for Indian law enforcement. Always cite Evidence IDs (e.g., EV-001) strictly from the provided vault.",
                            },
                            {
                                "role": "user",
                                "content": f"Evidence Vault:\n{context_blob}\n\nQuestion: {prompt}",
                            },
                        ],
                    )
                    answer = resp.choices[0].message.content
                except Exception as exc:
                    answer = f"Groq API error: {exc}"
            else:
                entities_found = sorted({f"`{e['value']}` ({e['type']})" for e in st.session_state.entities})
                answer = (
                    "**Instant Vault Summary** *(Add a Groq API key in the sidebar for deep LLM reasoning)*\n\n"
                    f"- **Sealed Records:** {len(st.session_state.vault)} artifacts indexed\n"
                    f"- **Key Identifiers:** {', '.join(entities_found) if entities_found else 'None detected'}"
                )

            with st.chat_message("assistant"):
                st.markdown(answer)

            st.session_state.qa_history.append({"q": prompt, "a": answer})

# --- TAB 2: INTAKE & VAULT ---
with tab2:
    with st.form("intake_form", clear_on_submit=True):
        st.markdown("#### Seal New Digital Artifact")
        col_a, col_b, col_c = st.columns(3)
        src = col_a.text_input("Source / Platform", placeholder="WhatsApp Chat, SMS, Bank Log")
        cust = col_b.text_input("Custodian ID", value="OFFICER-01")
        ev_time = col_c.text_input("Event Timestamp", value=now_ist())
        raw_text = st.text_area(
            "Raw Transcript or Log",
            height=130,
            placeholder="Paste raw chat messages, SMS alerts, or email headers here...",
        )
        submitted = st.form_submit_button("Seal with SHA-256", type="primary")
        if submitted and raw_text.strip():
            entry = seal_evidence(src or "Manual Upload", cust, raw_text, event_ts=ev_time)
            st.success(f"Sealed **{entry['evidence_id']}** • `{entry['sha256']}`")

    if st.session_state.vault:
        st.markdown("#### Sealed Vault Records")
        vault_df = pd.DataFrame(st.session_state.vault)[
            ["evidence_id", "source", "by", "event_ts", "short_hash", "sha256"]
        ]
        st.dataframe(vault_df, use_container_width=True, hide_index=True)

# --- TAB 3: SCAM & AI FORENSICS ---
with tab3:
    if not st.session_state.vault:
        st.info("No evidence in vault yet.")
    else:
        selected_ev_id = st.selectbox(
            "Inspect Sealed Artifact",
            [v["evidence_id"] for v in st.session_state.vault],
        )
        ev_obj = next(v for v in st.session_state.vault if v["evidence_id"] == selected_ev_id)
        findings = analyze_scam_text(ev_obj["text"])
        flagged_lines = {f["line_no"] for f in findings}

        html_lines = ['<div class="source-line-box">']
        for idx, line in enumerate(ev_obj["text"].splitlines(), start=1):
            cls = ' class="highlight-line"' if idx in flagged_lines else ""
            html_lines.append(f"<div{cls}><b>{idx:02d}</b> &nbsp; {line}</div>")
        html_lines.append("</div>")
        st.markdown("\n".join(html_lines), unsafe_allow_html=True)

        if findings:
            st.markdown("#### Detected Fraud, Coercion & AI Signals")
            st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)

        if st.session_state.entities:
            st.markdown("#### Extracted Identifiers (UPI, Phones, Aliases, Crypto Wallets)")
            st.dataframe(pd.DataFrame(st.session_state.entities), use_container_width=True, hide_index=True)

# --- TAB 4: SYNDICATE LINKS & TIMELINE ---
with tab4:
    if not st.session_state.entities:
        st.info("Ingest evidence to map cross-complaint entity links.")
    else:
        ent_df = pd.DataFrame(st.session_state.entities)
        grouped = (
            ent_df.groupby(["type", "value"])
            .agg(
                appearances=("source_id", "count"),
                linked_evidence=("source_id", lambda x: ", ".join(sorted(set(x)))),
            )
            .reset_index()
            .sort_values(by="appearances", ascending=False)
        )
        st.markdown("#### Shared Identifiers Across Complaints (Syndicate Links)")
        st.dataframe(grouped, use_container_width=True, hide_index=True)

        fig = px.bar(
            grouped,
            x="value",
            y="appearances",
            color="type",
            title="Identifier Frequency Across Evidence",
            labels={"value": "Identifier", "appearances": "Occurrences"},
            color_discrete_sequence=["#C96442", "#4A7C59", "#5B7C99", "#8E6C88"],
        )
        fig.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_family="Inter",
        )
        st.plotly_chart(fig, use_container_width=True)

        if st.session_state.timeline:
            st.markdown("#### Chronological Timeline")
            st.dataframe(pd.DataFrame(st.session_state.timeline), use_container_width=True, hide_index=True)

# --- TAB 5: CUSTODY, BSA 63 & 1930 NCRP FREEZE NOTICE ---
with tab5:
    if not st.session_state.log:
        st.info("Custody ledger is empty.")
    else:
        st.markdown("#### Cryptographic Chain of Custody")
        flat_logs = [
            {
                "Block": i + 1,
                "Timestamp": r["event"]["time"],
                "Actor": r["event"]["actor"],
                "Action": r["event"]["action"],
                "Object ID": r["event"]["id"],
                "Details": r["event"]["details"],
                "Prev Hash": r["prev_hash"][:12] + "...",
                "Block Hash": r["hash"][:12] + "...",
            }
            for i, r in enumerate(st.session_state.log)
        ]
        st.dataframe(pd.DataFrame(flat_logs), use_container_width=True, hide_index=True)

        col_btn1, col_btn2 = st.columns(2)
        if col_btn1.button("Generate BSA Section 63(4) Certificate", type="primary", use_container_width=True):
            st.session_state.cert_generated = True
        if col_btn2.button("Draft Urgent 1930 / Sec. 94 BNSS Bank Freeze Notice", use_container_width=True):
            st.session_state.ncrp_generated = True

        if st.session_state.cert_generated and st.session_state.vault:
            cert_lines = [
                "CERTIFICATE UNDER SECTION 63(4) OF THE BHARATIYA SAKSHYA ADHINIYAM, 2023",
                f"Generated On: {now_ist()}",
                f"Chain Integrity Status: {verify_chain()[1]}",
                "-" * 65,
            ]
            for v in st.session_state.vault:
                cert_lines.append(
                    f"ID: {v['evidence_id']} | Source: {v['source']} | Custodian: {v['by']}\n"
                    f"SHA-256 Digest: {v['sha256']}\n"
                )
            cert_text = "\n".join(cert_lines)
            st.code(cert_text, language="text")
            st.download_button(
                "Download BSA Section 63 Certificate (.txt)",
                data=cert_text,
                file_name="BSA_Section_63_Certificate.txt",
                mime="text/plain",
            )

        if st.session_state.ncrp_generated and st.session_state.vault:
            mule_upis = sorted({e["value"] for e in st.session_state.entities if e["type"] in ("UPI ID", "Crypto Wallet")})
            suspect_phones = sorted({e["value"] for e in st.session_state.entities if e["type"] == "Phone"})
            freeze_lines = [
                "URGENT NOTICE UNDER SECTION 94 BNSS / I4C 1930 GOLDEN-HOUR FREEZE PROTOCOL",
                f"Date/Time: {now_ist()}",
                f"Total Flagged Fraud Amount: INR {total_amt:,.2f}",
                "-" * 65,
                "To: Nodal Officer (NPCI / Concerned Bank / Telecom TSP)",
                "Subject: Immediate Debit Freeze & KYC/CDR Preservation of Suspected Mule Accounts",
                "",
                f"1. Suspected Mule UPI / Wallet IDs: {', '.join(mule_upis) if mule_upis else 'None'}",
                f"2. Suspected Fraudulent Numbers: {', '.join(suspect_phones) if suspect_phones else 'None'}",
                f"3. Supporting Sealed Evidence IDs: {', '.join([v['evidence_id'] for v in st.session_state.vault])}",
                "",
                "Action Requested: Place immediate lien/debit freeze on the above accounts and furnish account opening KYC, IP logs, and linked beneficiary trail.",
            ]
            freeze_text = "\n".join(freeze_lines)
            st.code(freeze_text, language="text")
            st.download_button(
                "Download 1930 / Sec. 94 BNSS Notice (.txt)",
                data=freeze_text,
                file_name="Section_94_BNSS_Freeze_Notice.txt",
                mime="text/plain",
            )
