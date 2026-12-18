import hashlib
import io
import json
import math
import re
import struct
import wave
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
except ImportError:
    go = None
    px = None

try:
    from groq import Groq
except ImportError:
    Groq = None

# ---------------------------------------------------------
# 1. PAGE CONFIG & EDITORIAL COMMAND THEME ENGINE
# ---------------------------------------------------------
st.set_page_config(
    page_title="SAKSHYA | Cyber Forensics & Intelligence Desk",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))
TWO_STEP_PASSCODE = "202608"

DEFAULT_STATE = {
    "vault": [],
    "log": [],
    "entities": [],
    "reviews": {},
    "payments": [],
    "bank_hops": [],
    "timeline": [],
    "qa_history": [],
    "cert_generated": False,
    "ncrp_generated": False,
    "dossier_generated": False,
    "tamper_demo": False,
    "soft_tint": False,
    "test_results": None,
    "two_step_verified": False,
    "verified_officer": "",
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)


def reset_workspace(keep_tint: bool = False):
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["soft_tint"] = keep_tint


def apply_creative_theme(warm_tint: bool):
    if warm_tint:
        canvas_bg = "#FAF6F0"
        grid_line = "rgba(180, 120, 60, 0.07)"
        sidebar_bg = "#F3ECE1"
        surface_bg = "#FFFDF9"
        surface_alt = "#F7F1E7"
        border_col = "#E2D6C5"
        ink_main = "#1C1917"
        ink_muted = "#57534E"
        accent_primary = "#B45309"
        accent_secondary = "#0F766E"
        accent_banner = "linear-gradient(120deg, #1E1B18 0%, #2C2219 55%, #3B2616 100%)"
        pill_bg = "rgba(180, 83, 9, 0.12)"
        pill_fg = "#92400E"
    else:
        canvas_bg = "#F4F6F9"
        grid_line = "rgba(30, 58, 138, 0.05)"
        sidebar_bg = "#EBF0F5"
        surface_bg = "#FFFFFF"
        surface_alt = "#F8FAFC"
        border_col = "#DCE3EC"
        ink_main = "#0F172A"
        ink_muted = "#475569"
        accent_primary = "#1D4ED8"
        accent_secondary = "#0F766E"
        accent_banner = "linear-gradient(120deg, #0B132B 0%, #132247 58%, #0E3A4A 100%)"
        pill_bg = "rgba(29, 78, 216, 0.10)"
        pill_fg = "#1E40AF"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {ink_main};
        }}

        code, pre, .mono {{
            font-family: 'JetBrains Mono', monospace !important;
        }}

        .stApp {{
            background-color: {canvas_bg};
            background-image:
                linear-gradient(to right, {grid_line} 1px, transparent 1px),
                linear-gradient(to bottom, {grid_line} 1px, transparent 1px);
            background-size: 28px 28px;
        }}

        section[data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            border-right: 1px solid {border_col};
        }}

        section[data-testid="stSidebar"] .stMarkdown h3 {{
            letter-spacing: -0.02em;
            font-weight: 800;
        }}

        .top-right-ashoka {{
            position: fixed;
            top: 52px;
            right: 22px;
            z-index: 999;
            display: flex;
            align-items: center;
            gap: 10px;
            background: rgba(11, 19, 43, 0.92);
            color: #F8FAFC;
            border: 1px solid rgba(251, 191, 36, 0.45);
            border-radius: 14px;
            padding: 7px 12px;
            box-shadow: 0 10px 24px -8px rgba(15, 23, 42, 0.45);
            backdrop-filter: blur(8px);
        }}

        .ashoka-label-group {{
            display: flex;
            flex-direction: column;
            line-height: 1.15;
        }}

        .ashoka-title {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #FBBF24;
            text-transform: uppercase;
        }}

        .ashoka-sub {{
            font-size: 0.65rem;
            color: #CBD5E1;
            margin-top: 2px;
        }}

        .masthead-card {{
            background: {accent_banner};
            color: #F8FAFC;
            border-radius: 20px;
            padding: 1.75rem 2rem;
            padding-right: 11.5rem;
            margin-bottom: 1.25rem;
            border: 1px solid rgba(255, 255, 255, 0.10);
            box-shadow: 0 18px 40px -16px rgba(15, 23, 42, 0.45);
            position: relative;
            overflow: hidden;
        }}

        @media (max-width: 900px) {{
            .masthead-card {{
                padding-right: 1.5rem;
            }}
            .top-right-ashoka {{
                top: auto;
                bottom: 16px;
                right: 16px;
            }}
        }}

        .masthead-card::after {{
            content: "SAKSHYA // FORENSIC LEDGER";
            position: absolute;
            right: 24px;
            bottom: 14px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            letter-spacing: 0.14em;
            color: rgba(248, 250, 252, 0.22);
            pointer-events: none;
        }}

        .masthead-top {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin-bottom: 0.85rem;
        }}

        .docket-tag {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 5px 12px;
            border-radius: 999px;
            background: rgba(255, 255, 255, 0.10);
            color: #E2E8F0;
            border: 1px solid rgba(255, 255, 255, 0.14);
        }}

        .status-led {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #34D399;
            box-shadow: 0 0 10px #34D399;
        }}

        .brand-lockup {{
            display: flex;
            align-items: center;
            gap: 14px;
        }}

        .sakshya-symbol-box {{
            width: 54px;
            height: 54px;
            border-radius: 15px;
            background: rgba(94, 234, 212, 0.12);
            border: 1px solid rgba(94, 234, 212, 0.45);
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            box-shadow: 0 0 24px rgba(45, 212, 191, 0.18);
        }}

        .masthead-title {{
            font-size: 2.0rem;
            font-weight: 800;
            letter-spacing: -0.035em;
            line-height: 1.15;
            margin: 0;
            color: #FFFFFF;
        }}

        .masthead-title span {{
            color: #5EEAD4;
        }}

        .masthead-sub {{
            font-size: 0.98rem;
            line-height: 1.55;
            color: #CBD5E1;
            max-width: 78ch;
            margin-top: 0.65rem;
        }}

        .brief-strip {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 12px;
            margin-top: 1.25rem;
            padding-top: 1.15rem;
            border-top: 1px solid rgba(255, 255, 255, 0.12);
        }}

        .brief-cell {{
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 12px;
            padding: 10px 14px;
        }}

        .brief-label {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.68rem;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #94A3B8;
        }}

        .brief-val {{
            font-size: 0.92rem;
            font-weight: 700;
            color: #F8FAFC;
            margin-top: 2px;
        }}

        [data-testid="stMetric"] {{
            background: {surface_bg};
            border: 1px solid {border_col};
            border-top: 3px solid {accent_primary};
            padding: 16px 20px;
            border-radius: 14px;
            box-shadow: 0 6px 18px -10px rgba(15, 23, 42, 0.12);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }}

        [data-testid="stMetric"]:hover {{
            transform: translateY(-2px);
            box-shadow: 0 12px 24px -12px rgba(15, 23, 42, 0.18);
        }}

        [data-testid="stMetricLabel"] {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {ink_muted};
            font-weight: 700;
        }}

        [data-testid="stMetricValue"] {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.65rem;
            font-weight: 700;
            color: {ink_main};
        }}

        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            background: {surface_alt};
            padding: 6px;
            border-radius: 14px;
            border: 1px solid {border_col};
        }}

        .stTabs [data-baseweb="tab"] {{
            border-radius: 10px;
            padding: 9px 15px;
            font-size: 0.87rem;
            font-weight: 700;
            color: {ink_muted};
            background: transparent;
            border: none;
        }}

        .stTabs [aria-selected="true"] {{
            background: {surface_bg} !important;
            color: {accent_primary} !important;
            border: 1px solid {border_col} !important;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.06);
        }}

        .source-line-box {{
            background: {surface_bg};
            border: 1px solid {border_col};
            padding: 16px 18px;
            border-radius: 14px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.83rem;
            line-height: 1.8;
            box-shadow: inset 0 1px 2px rgba(15, 23, 42, 0.03);
        }}

        .highlight-line {{
            background: rgba(245, 158, 11, 0.16);
            border-left: 4px solid #D97706;
            padding: 4px 10px;
            border-radius: 6px;
            font-weight: 600;
            color: {ink_main};
        }}

        .bait-card {{
            background: {surface_bg};
            border: 1px solid {border_col};
            border-left: 4px solid {accent_secondary};
            padding: 15px 18px;
            border-radius: 12px;
            margin-top: 10px;
            margin-bottom: 12px;
            font-size: 0.91rem;
            line-height: 1.55;
            box-shadow: 0 4px 14px -8px rgba(15, 23, 42, 0.12);
        }}

        .stButton > button[kind="primary"] {{
            background: {accent_primary};
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            font-weight: 700;
            letter-spacing: 0.01em;
            box-shadow: 0 6px 16px -6px rgba(15, 23, 42, 0.30);
        }}

        .stButton > button[kind="primary"]:hover {{
            background: {accent_secondary};
            color: #FFFFFF;
        }}

        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid {border_col};
        }}

        div[data-testid="stForm"] {{
            background: {surface_bg};
            border: 1px solid {border_col};
            border-radius: 16px;
            padding: 1.35rem;
            box-shadow: 0 6px 20px -12px rgba(15, 23, 42, 0.12);
        }}

        .chip-pill {{
            display: inline-block;
            background: {pill_bg};
            color: {pill_fg};
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 3px 9px;
            border-radius: 6px;
            margin-right: 6px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------
# 2. INDIAN BANKING, IFSC DECODER & GEO-INTELLIGENCE
# ---------------------------------------------------------
UPI_PSP_BANKS = {
    "okaxis": ("Axis Bank (GPay)", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "okicici": ("ICICI Bank (GPay)", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "oksbi": ("State Bank of India", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "okhdfcbank": ("HDFC Bank (GPay)", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "ybl": ("YES Bank (PhonePe)", "Bengaluru PSP Hub", 12.9716, 77.5946),
    "ibl": ("ICICI Bank (PhonePe)", "Bengaluru PSP Hub", 12.9716, 77.5946),
    "axl": ("Axis Bank (PhonePe)", "Bengaluru PSP Hub", 12.9716, 77.5946),
    "paytm": ("Paytm / Partner Bank", "Noida PSP Hub", 28.5355, 77.3910),
    "upi": ("NPCI BHIM Generic", "Mumbai NPCI Hub", 19.0760, 72.8777),
}

IFSC_BANK_PREFIX = {
    "UTIB": "Axis Bank",
    "HDFC": "HDFC Bank",
    "ICIC": "ICICI Bank",
    "SBIN": "State Bank of India (SBI)",
    "YESB": "YES Bank",
    "PUNB": "Punjab National Bank (PNB)",
    "BARB": "Bank of Baroda",
    "KKBK": "Kotak Mahindra Bank",
    "IDFB": "IDFC First Bank",
    "INDB": "IndusInd Bank",
}

BNS_LEGAL_MAP = {
    "Authority Impersonation": "Sec. 319(2) BNS + Sec. 66D IT Act",
    "Coercion / Digital Arrest": "Sec. 308 BNS + Sec. 351 BNS",
    "Urgency / Isolation": "Sec. 318(4) BNS",
    "Payment / Crypto / KYC Demand": "Sec. 318(4) BNS + Sec. 66C IT Act",
    "AI Deepfake / Voice Clone Indicator": "Sec. 66D IT Act + Sec. 336 BNS",
}


def decode_ifsc_bank(ifsc: str) -> str:
    code = ifsc.strip().upper()[:4]
    return IFSC_BANK_PREFIX.get(code, f"Bank ({code})" if code else "Unknown Bank")


def decode_upi_bank(upi_id: str) -> str:
    if "@" not in upi_id:
        return "Unknown PSP"
    handle = upi_id.split("@")[-1].lower().strip()
    return UPI_PSP_BANKS[handle][0] if handle in UPI_PSP_BANKS else f"PSP Handle (@{handle})"


def decode_upi_geo(upi_id: str):
    if "@" not in upi_id:
        return ("Mumbai Nodal Hub", 19.0760, 72.8777)
    handle = upi_id.split("@")[-1].lower().strip()
    if handle in UPI_PSP_BANKS:
        return UPI_PSP_BANKS[handle][1:]
    return ("Mumbai NPCI Hub", 19.0760, 72.8777)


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
                    "victim": custodian,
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
                    "victim": custodian,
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
                    "victim": custodian,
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
                    "victim": custodian,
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
    clean_text = text.strip()
    ev_id = f"EV-{len(vault_list) + 1:03d}"
    h = sha256_str(clean_text)
    entry = {
        "evidence_id": ev_id,
        "sha256": h,
        "short_hash": f"#{h[:7]}",
        "source": source,
        "by": clean_cust,
        "time": now_ist(),
        "clock_tz": clock_tz,
        "event_ts": event_ts or now_ist(),
        "text": clean_text,
    }
    vault_list.append(entry)
    log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
    extract_entities_from_text(ev_id, clean_cust, clean_text)
    first_line = clean_text.splitlines()[0][:70] if clean_text else ""
    timeline_list.append(
        {
            "evidence_id": ev_id,
            "source": source,
            "raw_timestamp": event_ts if event_ts else "MISSING",
            "source_clock": clock_tz,
            "summary": first_line,
        }
    )
    return entry


# ---------------------------------------------------------
# 4. MULTILINGUAL SCAM & PURE-PYTHON AUDIO FORENSICS ENGINE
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


def analyze_wav_audio(wav_bytes: bytes):
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_frames = wf.getnframes()
            framerate = max(1, wf.getframerate())
            sampwidth = wf.getsampwidth()
            n_channels = max(1, wf.getnchannels())
            raw = wf.readframes(n_frames)
            duration_sec = round(n_frames / framerate, 2)

            if sampwidth == 2 and len(raw) >= 2:
                total_shorts = len(raw) // 2
                samples = struct.unpack(f"<{total_shorts}h", raw[: total_shorts * 2])[::n_channels]
            else:
                samples = [b - 128 for b in raw[::n_channels]]

            if not samples:
                return [0.2, 0.5, 0.3], duration_sec, 62

            step = max(1, len(samples) // 200)
            abs_vals = [abs(samples[i]) for i in range(0, len(samples), step)]
            max_v = max(abs_vals) or 1
            envelope = [v / max_v for v in abs_vals]

            mean_v = sum(envelope) / len(envelope)
            variance = sum((x - mean_v) ** 2 for x in envelope) / len(envelope)
            std_dev = math.sqrt(variance)
            ai_clone_prob = int(min(94, max(30, (0.35 - min(0.32, std_dev)) * 250)))
            return envelope, duration_sec, ai_clone_prob
    except Exception:
        t = [i / 25.0 for i in range(200)]
        fallback_env = [abs(math.sin(2 * math.pi * 1.8 * x) * 0.75 + 0.2 * math.cos(7 * x)) for x in t]
        return fallback_env, 4.5, 76


# ---------------------------------------------------------
# 5. SYNTHETIC DEMO CASE & COMPUTED ANALYTICS
# ---------------------------------------------------------
def load_synthetic_demo():
    keep_tint = st.session_state.get("soft_tint", False)
    keep_2fa = st.session_state.get("two_step_verified", False)
    keep_officer = st.session_state.get("verified_officer", "")
    reset_workspace(keep_tint=keep_tint)
    st.session_state["two_step_verified"] = keep_2fa
    st.session_state["verified_officer"] = keep_officer

    samples = [
        (
            "WhatsApp Chat (Complainant 1 - Agra)",
            "VICTIM-NEHA (Agra)",
            "10:14 AM - Inspector Vikram Rathore: CBI Digital Arrest warrant issued against your Aadhaar!\n"
            "10:16 AM - Inspector Vikram Rathore: Stay on Skype video call, do not tell anyone or family will be arrested.\n"
            "10:19 AM - Inspector Vikram Rathore: Turant Rs 120000 transfer karo UPI kaushal.trades@okaxis par from +919876543210.",
            "IST (UTC+05:30)",
            "2026-12-17 22:45:00",
        ),
        (
            "WhatsApp Chat (Complainant 2 - Noida)",
            "VICTIM-ROHAN (Noida)",
            "02:05 PM - DCP Verma: Your FedEx illegal parcel has been seized by Customs.\n"
            "02:08 PM - DCP Verma: Verification fee Rs 85000 abhi pay karo to kaushal.trades@okaxis or account freeze hoga.\n"
            "02:11 PM - DCP Verma: Call +919876543210 immediately for RBI clearance.",
            "IST (UTC+05:30)",
            "2026-12-17 23:00:00",
        ),
        (
            "SMS & Crypto Laundering Log",
            "VICTIM-AMIT (Agra)",
            "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. Call Officer Sharma +919123456789 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.",
            "IST (UTC+05:30)",
            "2026-12-17 23:10:00",
        ),
    ]

    for source, custodian, text, clock_tz, event_ts in samples:
        seal_evidence(source, custodian, text, clock_tz, event_ts)

    st.session_state["bank_hops"] = [
        {"layer": "Layer 1 (Initial Mule)", "from_acct": "VICTIM-NEHA (SBI)", "to_acct": "Axis Mule #9182 (UTIB000124)", "bank": "Axis Bank", "ifsc": "UTIB000124", "amount_inr": 120000, "utr": "UTR43521988101", "status": "Lien Marked"},
        {"layer": "Layer 1 (Initial Mule)", "from_acct": "VICTIM-ROHAN (HDFC)", "to_acct": "Axis Mule #9182 (UTIB000124)", "bank": "Axis Bank", "ifsc": "UTIB000124", "amount_inr": 85000, "utr": "UTR43521999412", "status": "Lien Marked"},
        {"layer": "Layer 1 (Initial Mule)", "from_acct": "VICTIM-AMIT (PNB)", "to_acct": "ICICI Mule #4410 (ICIC000089)", "bank": "ICICI Bank", "ifsc": "ICIC000089", "amount_inr": 15000, "utr": "UTR43522011054", "status": "Lien Marked"},
        {"layer": "Layer 2 (Split Hop)", "from_acct": "Axis Mule #9182 (UTIB000124)", "to_acct": "HDFC Shell #7731 (HDFC000412)", "bank": "HDFC Bank", "ifsc": "HDFC000412", "amount_inr": 95000, "utr": "UTR43522045881", "status": "Frozen (Hold)"},
        {"layer": "Layer 2 (Split Hop)", "from_acct": "Axis Mule #9182 (UTIB000124)", "to_acct": "SBI Current #3019 (SBIN000811)", "bank": "State Bank of India (SBI)", "ifsc": "SBIN000811", "amount_inr": 65000, "utr": "UTR43522049102", "status": "Frozen (Hold)"},
        {"layer": "Layer 2 (Split Hop)", "from_acct": "Axis Mule #9182 (UTIB000124)", "to_acct": "YES Bank Mule #1104 (YESB000022)", "bank": "YES Bank", "ifsc": "YESB000022", "amount_inr": 45000, "utr": "UTR43522051290", "status": "Active / Tracing"},
        {"layer": "Layer 3 (Exit / Cashout)", "from_acct": "HDFC Shell #7731 (HDFC000412)", "to_acct": "Binance P2P / USDT Wallet", "bank": "Offshore Crypto Exit", "ifsc": "CRYPTO-TRC20", "amount_inr": 50000, "utr": "TXN998120441", "status": "Flagged to FIU-IND"},
        {"layer": "Layer 3 (Exit / Cashout)", "from_acct": "SBI Current #3019 (SBIN000811)", "to_acct": "ATM Cash Withdrawal (Kolkata)", "bank": "ATM Cash-Out", "ifsc": "SBIN000811", "amount_inr": 30000, "utr": "ATM77129011", "status": "CCTV Requested"},
    ]


def compute_case_metrics(vault_items, entity_items, payment_items, bank_hops, chain_ok, two_step_ok):
    extracted_inr = sum(int(p.get("amount_inr", 0)) for p in payment_items)
    hop_inr = sum(int(h.get("amount_inr", 0)) for h in bank_hops)
    flagged_inr = max(extracted_inr, hop_inr)

    secured_inr = sum(
        int(h.get("amount_inr", 0))
        for h in bank_hops
        if any(tag in str(h.get("status", "")).lower() for tag in ("lien", "frozen", "hold"))
    )
    unsecured_inr = max(0, hop_inr - secured_inr)

    repeated_vals = {}
    for e in entity_items:
        if e.get("type") in ("UPI ID", "Phone", "Crypto Wallet"):
            key = (e.get("type"), e.get("value"))
            repeated_vals.setdefault(key, set()).add(e.get("source_id", ""))
    cross_linked_count = sum(1 for srcs in repeated_vals.values() if len(srcs) > 1)

    readiness = 0
    if vault_items:
        readiness += 35
    if chain_ok:
        readiness += 35
    if bank_hops:
        readiness += 15
    if two_step_ok:
        readiness += 15

    return {
        "flagged_inr": flagged_inr,
        "hop_inr": hop_inr,
        "secured_inr": secured_inr,
        "unsecured_inr": unsecured_inr,
        "cross_linked_count": cross_linked_count,
        "readiness": readiness,
    }


def run_diagnostics():
    checks = []
    h1 = sha256_str("SAKSHYA-TEST")
    h2 = sha256_str("SAKSHYA-TEST")
    checks.append(("SHA-256 Determinism", h1 == h2 and len(h1) == 64))
    checks.append(("Indian Phone Normalization (+91)", normalize_phone("9876543210") == "+91-9876543210"))
    checks.append(("IFSC & UPI Bank Decoder", "Axis Bank" in decode_ifsc_bank("UTIB000124")))
    scam_hit = analyze_scam_text("CBI Digital Arrest turant transfer karo")
    checks.append(("Hinglish Scam & BNS Mapper", len(scam_hit) > 0 and "BNS" in scam_hit[0]["applicable_law"]))
    chain_ok, _ = verify_chain()
    checks.append(("Tamper-Evident Custody Ledger", chain_ok))
    st.session_state["test_results"] = checks


# ---------------------------------------------------------
# 6. SIDEBAR, TWO-STEP VERIFICATION & EMBLEM MASTHEAD
# ---------------------------------------------------------
apply_creative_theme(st.session_state.get("soft_tint", False))

SAKSHYA_AI_SVG = """
<svg width="34" height="34" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">
  <circle cx="18" cy="18" r="15" stroke="#5EEAD4" stroke-width="1.8" stroke-dasharray="4 3"/>
  <path d="M5.5 18C8.5 12.8 12.9 10.5 18 10.5C23.1 10.5 27.5 12.8 30.5 18C27.5 23.2 23.1 25.5 18 25.5C12.9 25.5 8.5 23.2 5.5 18Z" stroke="#FFFFFF" stroke-width="1.8"/>
  <circle cx="18" cy="18" r="4.3" fill="#5EEAD4"/>
  <circle cx="18" cy="18" r="1.6" fill="#0B132B"/>
</svg>
"""

ASHOKA_PILLAR_SVG = """
<svg width="26" height="36" viewBox="0 0 28 40" fill="none" xmlns="http://www.w3.org/2000/svg">
  <circle cx="14" cy="7" r="4.2" stroke="#FBBF24" stroke-width="1.8"/>
  <circle cx="8.2" cy="9.2" r="2.6" stroke="#FBBF24" stroke-width="1.5"/>
  <circle cx="19.8" cy="9.2" r="2.6" stroke="#FBBF24" stroke-width="1.5"/>
  <rect x="6" y="13.5" width="16" height="6.5" rx="1.8" stroke="#FDE68A" stroke-width="1.6"/>
  <circle cx="14" cy="16.75" r="2.1" stroke="#FBBF24" stroke-width="1.3"/>
  <path d="M9 20.5C9 25.5 7.5 29 6 31.5H22C20.5 29 19 25.5 19 20.5" stroke="#FDE68A" stroke-width="1.6" stroke-linecap="round"/>
  <rect x="4.5" y="32" width="19" height="4.2" rx="1.2" stroke="#FBBF24" stroke-width="1.6"/>
</svg>
"""

with st.sidebar:
    st.markdown("### 🛡️ SAKSHYA Desk")
    st.caption("Digital Forensics • BNS 2023 • NCRP 1930")

    if st.button("✨ Load Syndicate Case File", use_container_width=True, type="primary"):
        load_synthetic_demo()
        st.rerun()

    if st.button("Reset Case Workspace", use_container_width=True):
        reset_workspace(keep_tint=st.session_state.get("soft_tint", False))
        st.rerun()

    st.divider()
    st.markdown("##### Two-Step Verification")
    if st.session_state.get("two_step_verified", False):
        st.success(f"🔓 Verified: {st.session_state.get('verified_officer', 'OFFICER-01')}")
        if st.button("Lock Two-Step Session", use_container_width=True):
            st.session_state["two_step_verified"] = False
            st.session_state["verified_officer"] = ""
            st.rerun()
    else:
        st.caption(f"Step 1: Enter Officer ID • Step 2: Code `{TWO_STEP_PASSCODE}`")
        step1_id = st.text_input("Step 1 — Officer / Desk ID", placeholder="e.g., SI-AGRA-04")
        step2_code = st.text_input("Step 2 — 6-Digit Verification Code", type="password", placeholder="202608")
        if st.button("Verify Two-Step Access", use_container_width=True):
            if step1_id.strip() and step2_code.strip() == TWO_STEP_PASSCODE:
                st.session_state["two_step_verified"] = True
                st.session_state["verified_officer"] = step1_id.strip()
                log_custody(step1_id.strip(), "TWO_STEP_AUTH", "SESSION", "2FA verification succeeded")
                st.rerun()
            else:
                st.error("Enter a valid Officer ID and the 6-digit code (`202608`).")

    st.divider()
    st.markdown("##### Palette & Integrity Audit")
    tint_toggle = st.toggle("Warm Amber Ledger Theme", value=st.session_state.get("soft_tint", False))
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

    if st.button("Run Integrity Diagnostics", use_container_width=True):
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

vault_items = st.session_state.get("vault", [])
entity_items = st.session_state.get("entities", [])
payment_items = st.session_state.get("payments", [])
bank_hops = st.session_state.get("bank_hops", [])
chain_ok, chain_msg = verify_chain()
two_step_ok = st.session_state.get("two_step_verified", False)

metrics = compute_case_metrics(
    vault_items, entity_items, payment_items, bank_hops, chain_ok, two_step_ok
)
total_amt = metrics["flagged_inr"]

case_state_label = "ACTIVE SYNDICATE DOCKET" if vault_items else "STANDBY // AWAITING INTAKE"
led_dot_color = "#34D399" if chain_ok else "#F87171"
custody_val = "Verified Chain" if chain_ok else "Tamper Alert"
docket_val = "CYB-NCRP-2026-084" if vault_items else "UNASSIGNED"
auth_val = (
    f"Verified ({st.session_state.get('verified_officer', 'OFFICER')})"
    if two_step_ok
    else f"Pending (Code: {TWO_STEP_PASSCODE})"
)
readiness_val = f"{metrics['readiness']}% Complete"

st.markdown(
    f"""
    <div class="top-right-ashoka" title="Ashoka Pillar Emblem">
        {ASHOKA_PILLAR_SVG}
        <div class="ashoka-label-group">
            <span class="ashoka-title">Ashoka Pillar</span>
            <span class="ashoka-sub">National Emblem Desk</span>
        </div>
    </div>

    <div class="masthead-card">
        <div class="masthead-top">
            <div class="docket-tag">
                <span class="status-led" style="background:{led_dot_color}; box-shadow: 0 0 10px {led_dot_color};"></span>
                {case_state_label}
            </div>
            <div class="docket-tag">BSA SEC. 63 • BNS 2023 • 1930 TRAIL</div>
        </div>
        <div class="brand-lockup">
            <div class="sakshya-symbol-box" title="SAKSHYA AI Emblem">
                {SAKSHYA_AI_SVG}
            </div>
            <h1 class="masthead-title">SAKSHYA AI <span>Forensic Workbench</span></h1>
        </div>
        <div class="masthead-sub">
            Structured digital evidence sealing with SHA-256 chain verification, multi-layer bank &amp; mule hop tracking,
            Hinglish/English scam triage, and court-ready dossier export.
        </div>
        <div class="brief-strip">
            <div class="brief-cell">
                <div class="brief-label">Custody Status</div>
                <div class="brief-val">{custody_val}</div>
            </div>
            <div class="brief-cell">
                <div class="brief-label">Two-Step Check</div>
                <div class="brief-val">{auth_val}</div>
            </div>
            <div class="brief-cell">
                <div class="brief-label">Readiness Score</div>
                <div class="brief-val">{readiness_val}</div>
            </div>
            <div class="brief-cell">
                <div class="brief-label">Case Reference</div>
                <div class="brief-val">{docket_val}</div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

for e in entity_items:
    if "provider_intel" not in e:
        e["provider_intel"] = decode_upi_bank(e.get("value", "")) if e.get("type") == "UPI ID" else "Identified Entity"
    if "victim" not in e:
        e["victim"] = e.get("source_id", "Complainant")

total_ev = len(vault_items)
total_ent = len(entity_items)
unique_banks = len({h.get("bank", "") for h in bank_hops if h.get("bank")}) or len(
    {e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")}
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Evidence", total_ev)
c2.metric("Extracted Entities", total_ent, delta=f"{metrics['cross_linked_count']} cross-linked")
c3.metric("Downstream Banks / Nodes", unique_banks)
c4.metric(
    "Flagged Fraud Value",
    f"₹{total_amt:,.0f}",
    delta=f"₹{metrics['secured_inr']:,.0f} lien/hold" if metrics["hop_inr"] else None,
)

st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "🧭 Case Co-Pilot & Stall Scripts",
        "📥 Evidence Vault & Inspector",
        "🎙️ Scam Triage & Audio Lab",
        "💸 Multi-Bank Dispersion & Map",
        "📦 Chain of Custody & Dossier",
    ]
)

# --- TAB 1: CASE CO-PILOT & COUNTER-SCAM STALL SCRIPTS ---
with tab1:
    col_chat, col_tactical = st.columns([1.45, 1])
    with col_chat:
        st.markdown("#### Case Co-Pilot & Fund Trail Queries")
        if not vault_items:
            st.info("Load **✨ Load Syndicate Case File** in the sidebar or seal new evidence in **Evidence Vault & Inspector**.")
        else:
            q_cols = st.columns(3)
            quick_q = None
            if q_cols[0].button("🏦 Money Split Summary", use_container_width=True):
                quick_q = "Summarize how the stolen funds were distributed across different banks (Layer 1, Layer 2, and Layer 3) and which accounts are frozen vs active."
            if q_cols[1].button("🔗 Cross-Case Links", use_container_width=True):
                quick_q = "Which UPI ID, bank handle, and phone number link multiple complaints together?"
            if q_cols[2].button("⚖️ Defense & BSA Sec. 63", use_container_width=True):
                quick_q = "List the top 4 defense challenges against our digital evidence and provide SHA-256 / BSA Section 63 responses."

            for item in st.session_state.get("qa_history", []):
                with st.chat_message("user"):
                    st.write(item.get("q", ""))
                with st.chat_message("assistant"):
                    st.markdown(item.get("a", ""))

            typed_prompt = st.chat_input("Ask about evidence IDs, UTRs, IFSC codes, or linked accounts...")
            prompt = quick_q or typed_prompt

            if prompt:
                with st.chat_message("user"):
                    st.write(prompt)

                context_blob = "\n\n".join(
                    [f"[{v.get('evidence_id', '')} - {v.get('source', '')} | Victim: {v.get('by', '')}]\n{v.get('text', '')}" for v in vault_items]
                )
                hops_blob = "\n".join(
                    [f"- {h.get('layer')}: {h.get('from_acct')} -> {h.get('to_acct')} ({h.get('bank')}, IFSC: {h.get('ifsc')}) | ₹{h.get('amount_inr'):,} | Status: {h.get('status')}" for h in bank_hops]
                )
                if groq_api_key and Groq is not None:
                    try:
                        client = Groq(api_key=groq_api_key)
                        resp = client.chat.completions.create(
                            model="llama-3.3-70b-versatile",
                            messages=[
                                {
                                    "role": "system",
                                    "content": "You are a cyber forensics analyst assistant. Cite Evidence IDs (e.g., EV-001), bank IFSC codes, and UTR numbers accurately.",
                                },
                                {
                                    "role": "user",
                                    "content": f"Evidence Vault:\n{context_blob}\n\nMulti-Bank Dispersion Trail:\n{hops_blob}\n\nQuestion: {prompt}",
                                },
                            ],
                        )
                        answer = resp.choices[0].message.content
                    except Exception as exc:
                        answer = f"Groq API error: {exc}"
                else:
                    bank_summary = (
                        ", ".join(sorted({f"{h.get('bank')} (₹{h.get('amount_inr'):,})" for h in bank_hops}))
                        if bank_hops
                        else "No bank trail loaded"
                    )
                    answer = (
                        "**Case & Multi-Bank Trail Brief** *(Add a Groq API key in the sidebar for LLM responses)*\n\n"
                        f"- **Sealed Records:** {len(vault_items)} items hashed with SHA-256\n"
                        f"- **Flagged Amount:** ₹{total_amt:,.2f} (Lien/Hold: ₹{metrics['secured_inr']:,.2f})\n"
                        f"- **Bank / Exit Breakdown:** {bank_summary}"
                    )

                with st.chat_message("assistant"):
                    st.markdown(answer)

                st.session_state.setdefault("qa_history", []).append({"q": prompt, "a": answer})

    with col_tactical:
        st.markdown("#### Counter-Scam Stall & Honeypot Drafts")
        scam_scenario = st.selectbox(
            "Scam Script Type",
            [
                "Digital Arrest / CBI Warrant",
                "FedEx / Customs Illegal Parcel",
                "Electricity Bill / KYC Disconnection",
            ],
        )
        stall_goal = st.selectbox(
            "Response Goal",
            ["Request Alternate UPI / Bank IFSC", "Keep Line Open for Trace", "Ask for Case Reference"],
        )
        if st.button("Draft Stall Response", use_container_width=True):
            if stall_goal == "Request Alternate UPI / Bank IFSC":
                draft = (
                    "Sir, my primary UPI app is showing a daily beneficiary limit error for this amount. "
                    "Can you share an alternate UPI ID or a bank account number with IFSC code so I can split the transfer immediately?"
                )
            elif stall_goal == "Keep Line Open for Trace":
                draft = (
                    "Ji sir, I am inside my room and not telling anyone. The network is fluctuating—please stay connected on this line "
                    "while I verify the reference number on my secondary screen."
                )
            else:
                draft = (
                    "Sir, before I initiate payment, please read out the official case docket number and the supervising officer's "
                    "badge ID so I can note it accurately for the compliance log."
                )
            st.markdown(
                f'<div class="bait-card"><span class="chip-pill">{scam_scenario}</span><br><br>{draft}</div>',
                unsafe_allow_html=True,
            )

        st.markdown("#### IFSC Prefix Decoder")
        ifsc_query = st.text_input("Enter IFSC Code", placeholder="e.g., UTIB000124")
        if ifsc_query:
            st.info(f"Matched Institution: **{decode_ifsc_bank(ifsc_query)}**")

# --- TAB 2: EVIDENCE VAULT & INSPECTOR ---
with tab2:
    col_in, col_view = st.columns([1.05, 1.35])
    with col_in:
        st.markdown("#### Seal New Digital Evidence")
        uploaded_file = st.file_uploader("Upload Chat / Log File (.txt, .csv, .json)", type=["txt", "csv", "json"])
        pre_text = ""
        if uploaded_file is not None:
            try:
                pre_text = uploaded_file.getvalue().decode("utf-8", errors="replace")
            except Exception:
                pre_text = ""

        with st.form("seal_evidence_form", clear_on_submit=True):
            source_name = st.text_input("Evidence Source / Channel", placeholder="e.g., WhatsApp Chat Export / Call Log")
            custodian_name = st.text_input("Complainant / Investigating Officer", placeholder="e.g., VICTIM-ARJUN / SI-MEENA")
            clock_tz = st.selectbox("Source Clock Zone", ["IST (UTC+05:30)", "UTC", "Local Device Clock"])
            event_ts = st.text_input("Observed Event Timestamp (Optional)", placeholder="e.g., 2026-12-18 14:20:00")
            raw_evidence = st.text_area(
                "Raw Evidence Content",
                value=pre_text,
                height=180,
                placeholder="Paste chat messages, SMS logs, UPI handles, or wallet addresses...",
            )
            submitted = st.form_submit_button("🔒 Compute SHA-256 & Seal", type="primary", use_container_width=True)

        if submitted:
            if not raw_evidence.strip():
                st.warning("Please enter or upload evidence text before sealing.")
            else:
                sealed = seal_evidence(
                    source=source_name.strip() or (uploaded_file.name if uploaded_file else "Manual Intake"),
                    custodian=custodian_name,
                    text=raw_evidence,
                    clock_tz=clock_tz,
                    event_ts=event_ts.strip(),
                )
                st.success(f"Sealed **{sealed['evidence_id']}** (`{sealed['short_hash']}`) and extracted entities.")
                st.rerun()

    with col_view:
        st.markdown("#### Sealed Evidence Vault & Line Inspector")
        if not vault_items:
            st.info("No evidence sealed yet.")
        else:
            ev_ids = [v["evidence_id"] for v in vault_items]
            selected_ev_id = st.selectbox("Select Sealed Artifact", ev_ids)
            selected_ev = next((v for v in vault_items if v["evidence_id"] == selected_ev_id), None)

            if selected_ev:
                st.caption(
                    f"**Source:** {selected_ev['source']} • **Custodian:** {selected_ev['by']} • "
                    f"**Sealed:** {selected_ev['time']} • **SHA-256:** `{selected_ev['sha256']}`"
                )
                lines = selected_ev["text"].splitlines() or [""]
                flagged_line = st.slider("Highlight Line Number", min_value=1, max_value=len(lines), value=1)
                rendered_lines = []
                for idx, ln in enumerate(lines, start=1):
                    safe_ln = ln.replace("<", "&lt;").replace(">", "&gt;")
                    if idx == flagged_line:
                        rendered_lines.append(f'<div class="highlight-line">L{idx:02d}: {safe_ln}</div>')
                    else:
                        rendered_lines.append(f"<div>L{idx:02d}: {safe_ln}</div>")
                st.markdown(f'<div class="source-line-box">{"".join(rendered_lines)}</div>', unsafe_allow_html=True)

                note_key = f"{selected_ev_id}_L{flagged_line}"
                existing_note = st.session_state.get("reviews", {}).get(note_key, "")
                analyst_note = st.text_input(f"Investigator Note for Line {flagged_line}", value=existing_note)
                if st.button("Save Line Annotation"):
                    st.session_state.setdefault("reviews", {})[note_key] = analyst_note
                    log_custody("OFFICER", "ANNOTATE_LINE", selected_ev_id, f"Line {flagged_line}: {analyst_note[:40]}")
                    st.success("Annotation saved to custody log.")

            st.markdown("##### Extracted Entities")
            if entity_items:
                st.dataframe(pd.DataFrame(entity_items), use_container_width=True, hide_index=True)

# --- TAB 3: SCAM TRIAGE & AUDIO LAB ---
with tab3:
    col_txt, col_aud = st.columns([1.2, 1])
    with col_txt:
        st.markdown("#### Multilingual Scam & BNS / IT Act Triage")
        default_triage_text = "\n\n".join(v["text"] for v in vault_items) if vault_items else (
            "Inspector Vikram Rathore: CBI Digital Arrest warrant issued. Turant Rs 50000 transfer karo kaushal.trades@okaxis par."
        )
        triage_input = st.text_area("Text to Screen (English / Hinglish / Hindi)", value=default_triage_text, height=180)
        if st.button("Run Scam & Legal Mapping", type="primary"):
            hits = analyze_scam_text(triage_input)
            if hits:
                st.dataframe(pd.DataFrame(hits), use_container_width=True, hide_index=True)
            else:
                st.info("No high-risk scam keywords matched in the provided text.")

    with col_aud:
        st.markdown("#### Voice Call / Voicemail Waveform Lab")
        wav_file = st.file_uploader("Upload WAV Audio Clip (.wav)", type=["wav"])
        if wav_file is not None:
            env, dur, ai_prob = analyze_wav_audio(wav_file.getvalue())
            m1, m2 = st.columns(2)
            m1.metric("Clip Duration", f"{dur}s")
            m2.metric("Synthetic / Clone Indicator", f"{ai_prob}%")
            if go is not None:
                fig = go.Figure()
                fig.add_trace(go.Scatter(y=env, mode="lines", name="Amplitude Envelope"))
                fig.update_layout(height=240, margin=dict(l=10, r=10, t=20, b=10))
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.line_chart(env)
        else:
            st.info("Upload a `.wav` recording to inspect amplitude dynamics and synthetic voice heuristics.")

# --- TAB 4: MULTI-BANK DISPERSION & MAP ---
with tab4:
    st.markdown("#### Multi-Bank Fund Dispersion (Layer 1 → Layer 3)")
    with st.expander("➕ Record New Bank / Mule Transfer Hop"):
        with st.form("add_hop_form", clear_on_submit=True):
            h_col1, h_col2, h_col3 = st.columns(3)
            layer = h_col1.selectbox("Laundering Layer", ["Layer 1 (Initial Mule)", "Layer 2 (Split Hop)", "Layer 3 (Exit / Cashout)"])
            from_acct = h_col2.text_input("Source Account / Entity", placeholder="e.g., Axis Mule #9182")
            to_acct = h_col3.text_input("Destination Account / Wallet", placeholder="e.g., HDFC Shell #7731")

            h_col4, h_col5, h_col6 = st.columns(3)
            ifsc_val = h_col4.text_input("IFSC Code", placeholder="e.g., HDFC000412")
            amt_val = h_col5.number_input("Amount (INR)", min_value=0, step=1000, value=25000)
            utr_val = h_col6.text_input("UTR / Transaction Ref", placeholder="e.g., UTR43522099110")

            status_val = st.selectbox("Action Status", ["Lien Marked", "Frozen (Hold)", "Active / Tracing", "Flagged to FIU-IND", "CCTV Requested"])
            if st.form_submit_button("Add Dispersion Hop", type="primary"):
                bank_name = decode_ifsc_bank(ifsc_val)
                st.session_state.setdefault("bank_hops", []).append(
                    {
                        "layer": layer,
                        "from_acct": from_acct.strip() or "Unknown Source",
                        "to_acct": to_acct.strip() or "Unknown Destination",
                        "bank": bank_name,
                        "ifsc": ifsc_val.strip().upper() or "N/A",
                        "amount_inr": int(amt_val),
                        "utr": utr_val.strip() or "PENDING",
                        "status": status_val,
                    }
                )
                log_custody("OFFICER", "ADD_BANK_HOP", utr_val.strip() or "HOP", f"{bank_name} ₹{int(amt_val):,}")
                st.rerun()

    if bank_hops:
        df_hops = pd.DataFrame(bank_hops)
        st.dataframe(df_hops, use_container_width=True, hide_index=True)

        if px is not None:
            g_col1, g_col2 = st.columns(2)
            with g_col1:
                fig_bar = px.bar(
                    df_hops,
                    x="bank",
                    y="amount_inr",
                    color="layer",
                    title="Amount Traced by Bank / Exit Channel (INR)",
                )
                st.plotly_chart(fig_bar, use_container_width=True)

            with g_col2:
                geo_rows = []
                for e in entity_items:
                    if e.get("type") == "UPI ID":
                        hub_name, lat, lon = decode_upi_geo(e.get("value", ""))
                        geo_rows.append({"hub": hub_name, "upi": e.get("value"), "lat": lat, "lon": lon})
                if geo_rows:
                    df_geo = pd.DataFrame(geo_rows)
                    if hasattr(px, "scatter_map"):
                        fig_map = px.scatter_map(
                            df_geo,
                            lat="lat",
                            lon="lon",
                            hover_name="hub",
                            hover_data=["upi"],
                            zoom=4,
                            height=380,
                            title="UPI PSP Nodal Hub Geolocation",
                        )
                        fig_map.update_layout(map_style="open-street-map", margin=dict(l=0, r=0, t=35, b=0))
                        st.plotly_chart(fig_map, use_container_width=True)
                    elif hasattr(px, "scatter_mapbox"):
                        fig_map = px.scatter_mapbox(
                            df_geo,
                            lat="lat",
                            lon="lon",
                            hover_name="hub",
                            hover_data=["upi"],
                            zoom=4,
                            height=380,
                            title="UPI PSP Nodal Hub Geolocation",
                        )
                        fig_map.update_layout(mapbox_style="open-street-map", margin=dict(l=0, r=0, t=35, b=0))
                        st.plotly_chart(fig_map, use_container_width=True)
                    else:
                        st.dataframe(df_geo, use_container_width=True, hide_index=True)
    else:
        st.info("No bank dispersion hops recorded yet. Load the syndicate case file or add a transfer hop above.")

# --- TAB 5: CHAIN OF CUSTODY & DOSSIER ---
with tab5:
    st.markdown("#### Cryptographic Chain of Custody & Case Export")
    ok_chain, chain_detail = verify_chain()
    if ok_chain:
        st.success(f"🟢 {chain_detail}")
    else:
        st.error(f"🔴 {chain_detail}")

    if st.session_state.get("log"):
        flat_log = [
            {
                "time": r.get("event", {}).get("time", ""),
                "actor": r.get("event", {}).get("actor", ""),
                "action": r.get("event", {}).get("action", ""),
                "id": r.get("event", {}).get("id", ""),
                "details": r.get("event", {}).get("details", ""),
                "hash_prefix": r.get("hash", "")[:16],
            }
            for r in st.session_state["log"]
            if "event" in r
        ]
        st.dataframe(pd.DataFrame(flat_log), use_container_width=True, hide_index=True)

    dossier_payload = {
        "generated_at_ist": now_ist(),
        "chain_status": chain_detail,
        "two_step_verified_by": st.session_state.get("verified_officer") if two_step_ok else None,
        "computed_metrics": metrics,
        "sealed_evidence": vault_items,
        "extracted_entities": entity_items,
        "bank_hops": bank_hops,
        "custody_log": st.session_state.get("log", []),
    }
    st.download_button(
        "⬇️ Download Forensic Case Dossier (JSON)",
        data=json.dumps(dossier_payload, indent=2, ensure_ascii=False),
        file_name=f"sakshya_dossier_{datetime.now(IST).strftime('%Y%m%d_%H%M')}.json",
        mime="application/json",
        type="primary",
    )
