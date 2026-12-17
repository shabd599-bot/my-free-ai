import streamlit as st
import hashlib
import json
import re
from datetime import datetime, timezone, timedelta
import pandas as pd

try:
    import plotly.graph_objects as go
    import plotly.express as px
except ImportError:
    go = None
    px = None

try:
    from groq import Groq
except ImportError:
    Groq = None

# ---------------------------------------------------------
# 1. PAGE CONFIG & LUMINOUS GLASSMORPHISM THEME ENGINE
# ---------------------------------------------------------
st.set_page_config(
    page_title="SAKSHYA | Next-Gen Cyber Forensics AI",
    page_icon="🛡️",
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
    "refund_generated": False,
    "fir_generated": False,
    "tamper_demo": False,
    "soft_tint": False,
    "test_results": None,
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)

def apply_creative_theme(warm_tint: bool):
    if warm_tint:
        bg_grad = "linear-gradient(135deg, #FFFBF5 0%, #FFF3E8 50%, #F5F7FF 100%)"
        sidebar_bg = "rgba(255, 250, 243, 0.88)"
        accent_grad = "linear-gradient(90deg, #F97316 0%, #EC4899 100%)"
        accent_solid = "#EA580C"
        pill_bg = "rgba(249, 115, 22, 0.12)"
    else:
        bg_grad = "linear-gradient(135deg, #F4F7FC 0%, #EAF2FF 48%, #F3EFFF 100%)"
        sidebar_bg = "rgba(248, 250, 255, 0.88)"
        accent_grad = "linear-gradient(90deg, #4F46E5 0%, #06B6D4 100%)"
        accent_solid = "#4F46E5"
        pill_bg = "rgba(79, 70, 229, 0.10)"

    st.markdown(
        f"""
        <style>
        html, body, [class*="css"] {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            color: #0F172A;
        }}
        .stApp {{
            background: {bg_grad};
        }}
        section[data-testid="stSidebar"] {{
            background: {sidebar_bg};
            backdrop-filter: blur(14px);
            border-right: 1px solid rgba(148, 163, 184, 0.25);
        }}
        @keyframes shimmer {{
            0% {{ background-position: 0% 50%; }}
            50% {{ background-position: 100% 50%; }}
            100% {{ background-position: 0% 50%; }}
        }}
        .hero-glass {{
            background: rgba(255, 255, 255, 0.85);
            backdrop-filter: blur(16px);
            border: 1px solid rgba(255, 255, 255, 0.95);
            box-shadow: 0 10px 30px -10px rgba(79, 70, 229, 0.12);
            border-radius: 18px;
            padding: 1.4rem 1.8rem;
            margin-bottom: 1.25rem;
            position: relative;
            overflow: hidden;
        }}
        .hero-glass::before {{
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 4px;
            background: {accent_grad};
            background-size: 200% 200%;
            animation: shimmer 5s ease infinite;
        }}
        .hero-title {{
            font-size: 1.75rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            background: {accent_grad};
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0.3rem 0 0 0;
        }}
        .hero-sub {{
            font-size: 0.94rem;
            color: #475569;
            margin-top: 0.25rem;
        }}
        .live-badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: {pill_bg};
            color: {accent_solid};
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.03em;
        }}
        .pulse-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10B981;
            box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.25);
        }}
        [data-testid="stMetric"] {{
            background: rgba(255, 255, 255, 0.88);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(226, 232, 240, 0.9);
            padding: 16px 20px;
            border-radius: 16px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }}
        [data-testid="stMetric"]:hover {{
            transform: translateY(-3px);
            box-shadow: 0 12px 24px -8px rgba(79, 70, 229, 0.16);
        }}
        [data-testid="stMetricLabel"] {{
            font-size: 0.82rem;
            color: #64748B;
            font-weight: 600;
        }}
        [data-testid="stMetricValue"] {{
            font-size: 1.65rem;
            font-weight: 800;
            color: #0F172A;
        }}
        .stTabs [data-baseweb="tab-list"] {{
            gap: 8px;
            background: rgba(255, 255, 255, 0.65);
            padding: 6px;
            border-radius: 14px;
            border: 1px solid rgba(226, 232, 240, 0.8);
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 10px;
            padding: 8px 16px;
            font-size: 0.88rem;
            font-weight: 600;
            color: #475569;
            background: transparent;
            border: none;
            transition: all 0.2s ease;
        }}
        .stTabs [aria-selected="true"] {{
            background: #FFFFFF !important;
            color: {accent_solid} !important;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
        }}
        .source-line-box {{
            background: rgba(255, 255, 255, 0.92);
            border: 1px solid #E2E8F0;
            padding: 18px;
            border-radius: 14px;
            font-family: monospace;
            font-size: 0.86rem;
            line-height: 1.75;
        }}
        .highlight-line {{
            background: linear-gradient(90deg, rgba(254, 243, 199, 0.85), rgba(253, 230, 138, 0.45));
            border-left: 4px solid #F59E0B;
            padding: 4px 10px;
            border-radius: 6px;
            font-weight: 600;
            color: #78350F;
        }}
        .stButton > button[kind="primary"] {{
            background: {accent_grad};
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            font-weight: 600;
            box-shadow: 0 4px 14px rgba(79, 70, 229, 0.25);
        }}
        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
        }}
        div[data-testid="stForm"] {{
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 1.4rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------
# 2. INDIAN BANKING, TELECOM & LEGAL INTELLIGENCE TABLES
# ---------------------------------------------------------
UPI_PSP_BANKS = {
    "okaxis": "Axis Bank (Google Pay)",
    "okicici": "ICICI Bank (Google Pay)",
    "oksbi": "State Bank of India (Google Pay)",
    "okhdfcbank": "HDFC Bank (Google Pay)",
    "ybl": "YES Bank (PhonePe)",
    "ibl": "ICICI Bank (PhonePe)",
    "axl": "Axis Bank (PhonePe)",
    "paytm": "Paytm Payments / Partner Bank",
    "upi": "NPCI BHIM / Generic PSP",
    "apl": "Amazon Pay (Axis Bank)",
}

BNS_LEGAL_MAP = {
    "Authority Impersonation": "Sec. 319(2) BNS (Cheating by Personation) + Sec. 66D IT Act",
    "Coercion / Digital Arrest": "Sec. 308 BNS (Extortion) + Sec. 351 BNS (Criminal Intimidation)",
    "Urgency / Isolation": "Sec. 318(4) BNS (Dishonest Inducement to Deliver Property)",
    "Payment / Crypto / KYC Demand": "Sec. 318(4) BNS + Sec. 66C IT Act (Identity Theft)",
    "AI Deepfake / Voice Clone Indicator": "Sec. 66D IT Act + Sec. 336 BNS (Electronic Forgery)",
}

def decode_upi_bank(upi_id: str) -> str:
    if "@" not in upi_id:
        return "Unknown PSP"
    handle = upi_id.split("@")[-1].lower().strip()
    return UPI_PSP_BANKS.get(handle, f"PSP Handle (@{handle})")

# ---------------------------------------------------------
# 3. CRYPTOGRAPHIC CUSTODY & EXTRACTION HELPERS
# ---------------------------------------------------------
def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")

def sha256_str(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()

def log_custody(actor: str, action: str, obj_id: str, details: str):
    log_list = st.session_state.setdefault("log", [])
    prev = log_list[-1].get("hash", "GENESIS") if log_list else "GENESIS"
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
    log_list.append(rec)

def verify_chain():
    if st.session_state.get("tamper_demo", False):
        return False, "TAMPER DETECTED at Block #2: Hash mismatch (Simulated Audit)"
    prev = "GENESIS"
    for idx, r in enumerate(st.session_state.get("log", [])):
        if "event" not in r or "prev_hash" not in r or "hash" not in r:
            continue
        payload = {"event": r["event"], "prev_hash": r["prev_hash"]}
        check = sha256_str(json.dumps(payload, sort_keys=True))
        if r["prev_hash"] != prev or check != r["hash"]:
            return False, f"TAMPER DETECTED at Block #{idx + 1}"
        prev = r["hash"]
    return True, "Cryptographic Chain Verified"

def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return f"+91-{digits[-10:]}" if len(digits) >= 10 else raw.strip()

def extract_entities_from_text(ev_id: str, custodian: str, text: str):
    entities_list = st.session_state.setdefault("entities", [])
    payments_list = st.session_state.setdefault("payments", [])
    lines = text.splitlines()
    for line_no, line in enumerate(lines, start=1):
        for u in set(re.findall(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}", line)):
            upi_val = u.lower()
            entities_list.append(
                {
                    "type": "UPI ID",
                    "value": upi_val,
                    "provider_intel": decode_upi_bank(upi_val),
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for p in set(re.findall(r"(?:\+91[\-\s]?)?[6-9]\d{9}", line)):
            entities_list.append(
                {
                    "type": "Phone",
                    "value": normalize_phone(p),
                    "provider_intel": "Indian Mobile (+91 Telecom)",
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for alias in re.findall(r"(?:Inspector|DCP|Officer|CBI|RBI)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?", line):
            entities_list.append(
                {
                    "type": "Alias",
                    "value": alias.strip(),
                    "provider_intel": "Impersonated Official",
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for wallet in re.findall(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b", line):
            entities_list.append(
                {
                    "type": "Crypto Wallet",
                    "value": wallet,
                    "provider_intel": "Offshore Blockchain / USDT",
                    "source_id": ev_id,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for amt in re.findall(r"(?:Rs\.?|INR|₹)\s?([\d,]+)", line, flags=re.IGNORECASE):
            clean_amt = int(amt.replace(",", ""))
            upi_in_line = re.findall(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}", line)
            wallet_in_line = re.findall(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b", line)
            target_acct = (
                upi_in_line[0].lower()
                if upi_in_line
                else (wallet_in_line[0][:14] + "..." if wallet_in_line else "Suspect Mule Account")
            )
            payments_list.append(
                {
                    "evidence_id": ev_id,
                    "victim": custodian,
                    "target_account": target_acct,
                    "bank_channel": decode_upi_bank(upi_in_line[0]) if upi_in_line else "Crypto / IMPS Layer",
                    "amount_inr": clean_amt,
                    "line_no": line_no,
                    "context": line.strip(),
                }
            )

def seal_evidence(source: str, custodian: str, text: str, clock_tz: str = "IST (UTC+05:30)", event_ts: str = ""):
    vault_list = st.session_state.setdefault("vault", [])
    timeline_list = st.session_state.setdefault("timeline", [])
    clean_cust = custodian.strip() or "OFFICER-01"
    ev_id = f"EV-{len(vault_list) + 1:03d}"
    h = sha256_str(text.strip())
    entry = {
        "evidence_id": ev_id,
        "sha256": h,
        "short_hash": f"#{h[:7]}",
        "source": source,
        "by": clean_cust,
        "time": now_ist(),
        "clock_tz": clock_tz,
        "event_ts": event_ts or now_ist(),
        "text": text.strip(),
    }
    vault_list.append(entry)
    log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
    extract_entities_from_text(ev_id, clean_cust, text.strip())
    timeline_list.append(
        {
            "evidence_id": ev_id,
            "source": source,
            "raw_timestamp": event_ts if event_ts else "MISSING",
            "source_clock": clock_tz,
            "summary": text.strip().splitlines()[0][:70] if text.strip() else "",
        }
    )
    return entry

# ---------------------------------------------------------
# 4. MULTILINGUAL SCAM & AI-FRAUD LEXICON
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

def analyze_scam_text(text: str):
    findings = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        matched_cats = []
        matched_terms = []
        legal_sections = []
        for cat, words in SCAM_PATTERNS.items():
            hits = [w for w in words if w in low]
            if hits:
                matched_cats.append(cat)
                matched_terms.extend(hits)
                if cat in BNS_LEGAL_MAP:
                    legal_sections.append(BNS_LEGAL_MAP[cat])
        if matched_cats:
            score = min(98, 45 + len(matched_terms) * 14)
            findings.append(
                {
                    "line_no": line_no,
                    "line": line.strip(),
                    "categories": ", ".join(matched_cats),
                    "applicable_law": " | ".join(sorted(set(legal_sections))),
                    "triggers": ", ".join(sorted(set(matched_terms))),
                    "risk_score": score,
                }
            )
    return findings

# ---------------------------------------------------------
# 5. SYNTHETIC DEMO CASE & SELF-TEST SUITE
# ---------------------------------------------------------
def load_synthetic_demo():
    for k, v in DEFAULT_STATE.items():
        if k != "soft_tint":
            st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)

    samples = [
        (
            "WhatsApp Chat (Complainant 1 - Agra)",
            "VICTIM-NEHA",
            "10:14 AM - Inspector Vikram Rathore: CBI Digital Arrest warrant issued against your Aadhaar!\n"
            "10:16 AM - Inspector Vikram Rathore: Stay on Skype video call, do not tell anyone.\n"
            "10:19 AM - Inspector Vikram Rathore: Turant Rs 120000 transfer karo UPI kaushal.trades@okaxis par from +919876543210.",
            "IST (UTC+05:30)",
            "2026-12-17 22:45:00",
        ),
        (
            "WhatsApp Chat (Complainant 2 - Noida)",
            "VICTIM-ROHAN",
            "02:05 PM - DCP Verma: Your FedEx illegal parcel has been seized by Customs.\n"
            "02:08 PM - DCP Verma: Verification fee Rs 85000 abhi pay karo to kaushal.trades@okaxis or account freeze hoga.\n"
            "02:11 PM - DCP Verma: Call +919876543210 immediately for RBI clearance.",
            "IST (UTC+05:30)",
            "2026-12-17 23:00:00",
        ),
        (
            "SMS & Crypto Laundering Log",
            "VICTIM-AMIT",
            "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. Call Officer Sharma +919123456789 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.",
            "IST (UTC+05:30)",
            "2026-12-17 23:10:00",
        ),
    ]

    for source, custodian, text, clock_tz, event_ts in samples:
        seal_evidence(source, custodian, text, clock_tz, event_ts)

def run_diagnostics():
    checks = []
    h1 = sha256_str("SAKSHYA-TEST")
    h2 = sha256_str("SAKSHYA-TEST")
    checks.append(("SHA-256 Determinism", h1 == h2 and len(h1) == 64))
    checks.append(("Indian Phone Normalization (+91)", normalize_phone("9876543210") == "+91-9876543210"))
    checks.append(("UPI PSP Nodal Bank Decoder", "Axis Bank" in decode_upi_bank("test@okaxis")))
    scam_hit = analyze_scam_text("CBI Digital Arrest turant transfer karo")
    checks.append(("Hinglish Scam & BNS Mapper", len(scam_hit) > 0 and "BNS" in scam_hit[0]["applicable_law"]))
    chain_ok, _ = verify_chain()
    checks.append(("Tamper-Evident Custody Ledger", chain_ok))
    st.session_state["test_results"] = checks

# ---------------------------------------------------------
# 6. SIDEBAR & LUMINOUS HEADER
# ---------------------------------------------------------
apply_creative_theme(st.session_state.get("soft_tint", False))

with st.sidebar:
    st.markdown("### 🛡️ SAKSHYA Studio")
    st.caption("Cyber Forensics • BNS 2023 • 1930 NCRP")

    if st.button("✨ Load Live Syndicate Demo", use_container_width=True, type="primary"):
        load_synthetic_demo()
        st.rerun()

    if st.button("Reset Workspace", use_container_width=True):
        for k, v in DEFAULT_STATE.items():
            if k != "soft_tint":
                st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
        st.rerun()

    st.divider()
    st.markdown("##### Palette & System Audit")
    tint_toggle = st.toggle("Warm Daylight Accent", value=st.session_state.get("soft_tint", False))
    if tint_toggle != st.session_state.get("soft_tint", False):
        st.session_state["soft_tint"] = tint_toggle
        st.rerun()

    st.session_state["tamper_demo"] = st.checkbox(
        "Simulate Hash Tampering", value=st.session_state.get("tamper_demo", False)
    )
    is_valid, status_msg = verify_chain()
    if is_valid:
        st.success(f"🟢 {status_msg}")
    else:
        st.error(status_msg)

    if st.button("Run System Diagnostics", use_container_width=True):
        run_diagnostics()

    if st.session_state.get("test_results"):
        for label, passed in st.session_state["test_results"]:
            st.caption(f"{'✅' if passed else '❌'} {label}")

    st.divider()
    try:
        default_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        default_key = ""

    groq_api_key = st.text_input(
        "Groq API Key",
        value=default_key,
        type="password",
        placeholder="gsk_...",
    )

st.markdown(
    """
    <div class="hero-glass">
        <div class="live-badge"><span class="pulse-dot"></span> LIVE FORENSIC ENGINE • BSA SEC. 63 & BNS 2023 READY</div>
        <div class="hero-title">SAKSHYA Cyber Forensics & Intelligence Workbench</div>
        <div class="hero-sub">Cryptographic SHA-256 evidence sealing, automated BNS/IT Act charge mapping, Sankey money-trail visualization, and instant 1930 / court filings.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

vault_items = st.session_state.get("vault", [])
entity_items = st.session_state.get("entities", [])
payment_items = st.session_state.get("payments", [])

total_ev = len(vault_items)
total_ent = len(entity_items)
total_amt = sum(p.get("amount_inr", 0) for p in payment_items)
unique_upis = len({e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")})

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Evidence", total_ev)
c2.metric("Extracted Entities", total_ent)
c3.metric("Mule UPIs / Wallets", unique_upis)
c4.metric("Flagged Fraud Value", f"₹{total_amt:,.0f}")

st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "✨ AI Investigator",
        "📥 Evidence Vault & Upload",
        "🔍 Scam & BNS Law Mapper",
        "💸 Money Trail & Syndicate",
        "⚖️ Court, BSA 63 & 1930 Filings",
    ]
)

# --- TAB 1: AI INVESTIGATOR ---
with tab1:
    if not vault_items:
        st.info("Click **✨ Load Live Syndicate Demo** in the sidebar or upload a WhatsApp `.txt` export in **Evidence Vault** to begin.")
    else:
        st.caption("Quick Investigative Prompts:")
        q_cols = st.columns(3)
        quick_q = None
        if q_cols[0].button("🔗 Find common syndicate UPI & phone links", use_container_width=True):
            quick_q = "Which UPI ID, bank handle, and phone number link multiple complaints together?"
        if q_cols[1].button("⚖️ Summarize BNS 2023 & IT Act sections", use_container_width=True):
            quick_q = "List all applicable BNS 2023 and IT Act sections based on the sealed evidence."
        if q_cols[2].button("💰 Trace total money demanded per victim", use_container_width=True):
            quick_q = "Break down the exact INR amounts demanded from each victim and the destination accounts."

        for item in st.session_state.get("qa_history", []):
            with st.chat_message("user"):
                st.write(item.get("q", ""))
            with st.chat_message("assistant"):
                st.markdown(item.get("a", ""))

        typed_prompt = st.chat_input("Ask SAKSHYA AI anything about the sealed evidence...")
        prompt = quick_q or typed_prompt

        if prompt:
            with st.chat_message("user"):
                st.write(prompt)

            context_blob = "\n\n".join(
                [f"[{v.get('evidence_id', '')} - {v.get('source', '')} | Victim: {v.get('by', '')}]\n{v.get('text', '')}" for v in vault_items]
            )
            if groq_api_key and Groq is not None:
                try:
                    client = Groq(api_key=groq_api_key)
                    resp = client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        messages=[
                            {
                                "role": "system",
                                "content": "You are SAKSHYA AI, a cyber forensics analyst assisting Indian police. Always cite Evidence IDs (e.g., EV-001) and applicable BNS 2023 / IT Act sections strictly from the vault.",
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
                entities_found = sorted({f"`{e.get('value', '')}` ({e.get('provider_intel', 'Identified')})" for e in entity_items})
                answer = (
                    "**Automated Forensic Intelligence Summary** *(Add a Groq API key in the sidebar for full conversational reasoning)*\n\n"
                    f"- **Sealed Records:** {len(vault_items)} artifacts indexed\n"
                    f"- **Total Fraud Exposure:** ₹{total_amt:,.2f}\n"
                    f"- **Identified Accounts & Numbers:** {', '.join(entities_found) if entities_found else 'None detected'}"
                )

            with st.chat_message("assistant"):
                st.markdown(answer)

            st.session_state.setdefault("qa_history", []).append({"q": prompt, "a": answer})

# --- TAB 2: INTAKE, FILE UPLOAD & VAULT ---
with tab2:
    col_left, col_right = st.columns([1.3, 1])
    with col_left:
        with st.form("intake_form", clear_on_submit=True):
            st.markdown("#### Seal Text Artifact")
            c_a, c_b, c_c = st.columns(3)
            src = c_a.text_input("Source / Platform", placeholder="WhatsApp Chat, SMS")
            cust = c_b.text_input("Complainant / Officer ID", value="VICTIM-01")
            ev_time = c_c.text_input("Event Timestamp", value=now_ist())
            raw_text = st.text_area(
                "Raw Transcript or Log",
                height=120,
                placeholder="Paste raw chat messages, SMS alerts, or bank logs...",
            )
            submitted = st.form_submit_button("Seal with SHA-256", type="primary")
            if submitted and raw_text.strip():
                entry = seal_evidence(src or "Manual Upload", cust, raw_text, event_ts=ev_time)
                st.success(f"Sealed **{entry['evidence_id']}** • `{entry['sha256']}`")

    with col_right:
        st.markdown("#### Drag & Drop WhatsApp `.txt` Export")
        uploaded_file = st.file_uploader("Upload exported chat or log (.txt, .csv)", type=["txt", "csv"])
        file_custodian = st.text_input("Complainant Name / Case Ref", value="COMPLAINANT-UPLOAD")
        if uploaded_file is not None and st.button("Ingest & Hash Uploaded File", type="primary", use_container_width=True):
            file_content = uploaded_file.read().decode("utf-8", errors="ignore")
            if file_content.strip():
                seal_evidence(f"File: {uploaded_file.name}", file_custodian, file_content)
                st.rerun()

    if vault_items:
        st.markdown("#### Cryptographic Evidence Vault")
        vault_df = pd.DataFrame(vault_items)
        display_cols = [c for c in ["evidence_id", "source", "by", "event_ts", "short_hash", "sha256"] if c in vault_df.columns]
        st.dataframe(vault_df[display_cols], use_container_width=True, hide_index=True)

# --- TAB 3: SCAM, BNS LAW MAPPER & INVESTIGATOR REVIEW ---
with tab3:
    if not vault_items:
        st.info("No evidence in vault yet.")
    else:
        ev_ids = [v.get("evidence_id", f"EV-{i+1}") for i, v in enumerate(vault_items)]
        selected_ev_id = st.selectbox("Inspect Sealed Artifact", ev_ids)
        ev_obj = next((v for v in vault_items if v.get("evidence_id") == selected_ev_id), vault_items[0])
        findings = analyze_scam_text(ev_obj.get("text", ""))
        flagged_lines = {f["line_no"] for f in findings}

        html_lines = ['<div class="source-line-box">']
        for idx, line in enumerate(ev_obj.get("text", "").splitlines(), start=1):
            cls = ' class="highlight-line"' if idx in flagged_lines else ""
            html_lines.append(f"<div{cls}><b>{idx:02d}</b> &nbsp; {line}</div>")
        html_lines.append("</div>")
        st.markdown("\n".join(html_lines), unsafe_allow_html=True)

        if findings:
            st.markdown("#### Detected Fraud Signals & BNS 2023 / IT Act Sections")
            st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)

        if entity_items:
            st.markdown("#### Extracted Identifiers & Investigator Verification")
            ent_df = pd.DataFrame(entity_items)
            st.dataframe(ent_df, use_container_width=True, hide_index=True)

            r_col1, r_col2, r_col3 = st.columns([2, 1.5, 1])
            unique_vals = sorted({e.get("value", "") for e in entity_items})
            target_ent = r_col1.selectbox("Verify Identifier for Freeze/FIR", unique_vals)
            review_status = r_col2.selectbox("Officer Decision", ["✅ Verified Suspect", "🚨 Priority I4C Escalation", "⚪ False Positive"])
            if r_col3.button("Log Decision", use_container_width=True):
                st.session_state.setdefault("reviews", {})[target_ent] = review_status
                log_custody("OFFICER-01", "ENTITY_REVIEW", target_ent, review_status)
                st.success(f"Logged {review_status} for {target_ent}")

            if st.session_state.get("reviews"):
                st.caption("Verified Officer Decisions: " + " | ".join([f"**{k}**: {v}" for k, v in st.session_state["reviews"].items()]))

# --- TAB 4: SANKEY MONEY TRAIL, GOLDEN-HOUR GAUGE & SYNDICATE ---
with tab4:
    if not entity_items:
        st.info("Ingest evidence to visualize money flows and syndicate links.")
    else:
        col_g1, col_g2 = st.columns([1.4, 1])
        with col_g1:
            st.markdown("#### Multi-Layer Money Trail (Sankey Flow)")
            if go is not None and payment_items:
                labels = []
                sources = []
                targets = []
                values = []

                def get_node_idx(name):
                    if name not in labels:
                        labels.append(name)
                    return labels.index(name)

                for p in payment_items:
                    v_node = get_node_idx(p.get("victim", "Victim"))
                    acct_node = get_node_idx(p.get("target_account", "Mule UPI"))
                    bank_node = get_node_idx(p.get("bank_channel", "Nodal Bank"))
                    amt = max(1, int(p.get("amount_inr", 1000)))

                    sources.append(v_node)
                    targets.append(acct_node)
                    values.append(amt)

                    sources.append(acct_node)
                    targets.append(bank_node)
                    values.append(amt)

                palette = ["#4F46E5", "#06B6D4", "#F59E0B", "#10B981", "#EC4899", "#8B5CF6"]
                node_colors = [palette[i % len(palette)] for i in range(len(labels))]

                sankey_fig = go.Figure(
                    data=[
                        go.Sankey(
                            node=dict(
                                pad=18,
                                thickness=22,
                                line=dict(color="white", width=1),
                                label=labels,
                                color=node_colors,
                            ),
                            link=dict(
                                source=sources,
                                target=targets,
                                value=values,
                                color="rgba(79, 70, 229, 0.22)",
                            ),
                        )
                    ]
                )
                sankey_fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(sankey_fig, use_container_width=True)
            else:
                st.info("Add monetary amounts (e.g., Rs 50000) in evidence to render the Sankey flow.")

        with col_g2:
            st.markdown("#### 1930 Golden-Hour Freeze Window")
            if go is not None:
                gauge_fig = go.Figure(
                    go.Indicator(
                        mode="gauge+number",
                        value=88 if total_amt > 0 else 0,
                        number={"suffix": "%"},
                        title={"text": "Lien Freeze Priority Score", "font": {"size": 15}},
                        gauge={
                            "axis": {"range": [0, 100]},
                            "bar": {"color": "#4F46E5"},
                            "steps": [
                                {"range": [0, 40], "color": "#FEE2E2"},
                                {"range": [40, 75], "color": "#FEF3C7"},
                                {"range": [75, 100], "color": "#D1FAE5"},
                            ],
                        },
                    )
                )
                gauge_fig.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=10), paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(gauge_fig, use_container_width=True)

        ent_df = pd.DataFrame(entity_items)
        if "provider_intel" not in ent_df.columns:
            ent_df["provider_intel"] = "Identified Entity"

        if {"type", "value", "source_id"}.issubset(ent_df.columns):
            grouped = (
                ent_df.groupby(["type", "value", "provider_intel"])
                .agg(
                    appearances=("source_id", "count"),
                    linked_evidence=("source_id", lambda x: ", ".join(sorted(set(x)))),
                )
                .reset_index()
                .sort_values(by="appearances", ascending=False)
            )
            st.markdown("#### Cross-Case Syndicate Correlation Table")
            st.dataframe(grouped, use_container_width=True, hide_index=True)

# --- TAB 5: CUSTODY, BSA 63, 1930 FREEZE, SEC 497 REFUND & BILINGUAL FIR ---
with tab5:
    log_items = st.session_state.get("log", [])
    if not log_items:
        st.info("Custody ledger is empty.")
    else:
        st.markdown("#### Tamper-Evident SHA-256 Chain of Custody")
        flat_logs = [
            {
                "Block": i + 1,
                "Timestamp": r.get("event", {}).get("time", ""),
                "Actor": r.get("event", {}).get("actor", ""),
                "Action": r.get("event", {}).get("action", ""),
                "Object ID": r.get("event", {}).get("id", ""),
                "Details": r.get("event", {}).get("details", ""),
                "Prev Hash": r.get("prev_hash", "")[:12] + "...",
                "Block Hash": r.get("hash", "")[:12] + "...",
            }
            for i, r in enumerate(log_items)
        ]
        st.dataframe(pd.DataFrame(flat_logs), use_container_width=True, hide_index=True)

        st.markdown("#### Automated Indian Legal & Cyber Cell Filings")
        b1, b2, b3, b4 = st.columns(4)
        if b1.button("📜 BSA Sec. 63(4) Cert", type="primary", use_container_width=True):
            st.session_state["cert_generated"] = True
        if b2.button("🚨 Sec. 94 BNSS Bank Freeze", use_container_width=True):
            st.session_state["ncrp_generated"] = True
        if b3.button("💰 Sec. 497 BNSS Refund Petition", use_container_width=True):
            st.session_state["refund_generated"] = True
        if b4.button("📝 Hindi/English FIR Draft", use_container_width=True):
            st.session_state["fir_generated"] = True

        mule_upis = sorted({e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")})
        suspect_phones = sorted({e.get("value", "") for e in entity_items if e.get("type") == "Phone"})
        ev_id_list = ", ".join([v.get("evidence_id", "") for v in vault_items])

        if st.session_state.get("cert_generated", False) and vault_items:
            cert_lines = [
                "CERTIFICATE UNDER SECTION 63(4) OF THE BHARATIYA SAKSHYA ADHINIYAM, 2023",
                f"Generated On: {now_ist()}",
                f"Chain Integrity Status: {verify_chain()[1]}",
                "-" * 65,
            ]
            for v in vault_items:
                cert_lines.append(
                    f"ID: {v.get('evidence_id', '')} | Source: {v.get('source', '')} | Custodian: {v.get('by', '')}\n"
                    f"SHA-256 Digest: {v.get('sha256', '')}\n"
                )
            cert_text = "\n".join(cert_lines)
            st.code(cert_text, language="text")
            st.download_button("Download BSA Sec. 63 Certificate", cert_text, "BSA_Section_63_Certificate.txt")

        if st.session_state.get("ncrp_generated", False) and vault_items:
            freeze_text = "\n".join([
                "URGENT NOTICE UNDER SECTION 94 BNSS / I4C 1930 GOLDEN-HOUR FREEZE PROTOCOL",
                f"Date/Time: {now_ist()} | Flagged Amount: INR {total_amt:,.2f}",
                "-" * 65,
                "To: Nodal Officer (NPCI / Concerned Bank / Telecom TSP)",
                f"1. Suspected Mule UPI / Wallets: {', '.join(mule_upis) if mule_upis else 'None'}",
                f"2. Suspected Numbers: {', '.join(suspect_phones) if suspect_phones else 'None'}",
                f"3. Sealed Evidence IDs: {ev_id_list}",
                "Action Requested: Immediate debit freeze & KYC/IP log preservation.",
            ])
            st.code(freeze_text, language="text")
            st.download_button("Download Sec. 94 BNSS Freeze Notice", freeze_text, "Sec94_BNSS_Freeze_Notice.txt")

        if st.session_state.get("refund_generated", False) and vault_items:
            refund_text = "\n".join([
                "IN THE COURT OF THE HON'BLE CHIEF JUDICIAL MAGISTRATE (CJM)",
                "APPLICATION UNDER SECTION 497 BNSS FOR RELEASE OF LIEN-FROZEN CYBER FRAUD FUNDS",
                f"Date: {now_ist()} | Claimed Restitution Amount: INR {total_amt:,.2f}",
                "-" * 65,
                f"1. That the applicant was defrauded via Digital Arrest / Cyber Coercion (Evidence IDs: {ev_id_list}).",
                f"2. That funds were traced to suspected mule accounts: {', '.join(mule_upis) if mule_upis else 'N/A'} and frozen via 1930 NCRP.",
                "3. Prayer: Direct the Nodal Bank Officer to defreeze and remit INR "
                f"{total_amt:,.2f} back to the complainant's verified bank account upon indemnity bond.",
            ])
            st.code(refund_text, language="text")
            st.download_button("Download Sec. 497 BNSS Refund Application", refund_text, "Sec497_BNSS_Refund_Petition.txt")

        if st.session_state.get("fir_generated", False) and vault_items:
            fir_text = "\n".join([
                "सेवा में, प्रभारी निरीक्षक, साइबर क्राइम पुलिस थाना (CYBER CRIME POLICE STATION)",
                f"दिनांक / Date: {now_ist()}",
                "विषय: साइबर धोखाधड़ी / डिजिटल अरेस्ट (Digital Arrest & UPI Fraud) के संबंध में प्रथम सूचना रिपोर्ट (FIR) दर्ज करने हेतु।",
                "-" * 65,
                f"महोदय, प्रार्थी के साथ अज्ञात साइबर अपराधियों (मोबाइल: {', '.join(suspect_phones) if suspect_phones else 'अज्ञात'}) द्वारा CBI/पुलिस अधिकारी बनकर डिजिटल अरेस्ट का भय दिखाकर कुल ₹{total_amt:,.2f} की ठगी की गई है।",
                f"संदिग्ध बैंक/UPI खाते: {', '.join(mule_upis) if mule_upis else 'संलग्न साक्ष्य अनुसार'}",
                f"डिजिटल साक्ष्य (SHA-256 Sealed IDs): {ev_id_list}",
                "अतः श्रीमान जी से निवेदन है कि BNS की धारा 319(2), 318(4), 308 एवं IT Act की धारा 66D के अंतर्गत मुकदमा दर्ज कर विधिक कार्यवाही करने की कृपा करें।",
            ])
            st.code(fir_text, language="text")
            st.download_button("Download Bilingual Tehrir / FIR Draft", fir_text, "Cyber_Crime_Tehrir_Draft.txt")
