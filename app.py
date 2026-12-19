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
    "tamper_audit_mode": False,
    "soft_tint": False,
    "test_results": None,
    "two_step_verified": False,
    "verified_officer": "",
    "simulated_frozen_accts": [],
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)


def reset_workspace(keep_tint: bool = False):
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["soft_tint"] = keep_tint


def apply_classic_forensic_theme(warm_parchment: bool = False):
    if warm_parchment:
        canvas_bg = "#F3EFE6"
        grid_line = "rgba(21, 94, 99, 0.06)"
        sidebar_bg = "#E7E1D4"
        surface_bg = "#FCFBF8"
        surface_alt = "#F0EBE0"
        border_col = "#CFC7B6"
        ink_main = "#17191E"
        ink_muted = "#4E5563"
        accent_primary = "#124E54"
        accent_secondary = "#A84619"
        accent_tertiary = "#543263"
        accent_banner = "linear-gradient(125deg, #103338 0%, #1A4950 58%, #36253D 100%)"
        pill_bg = "rgba(94, 58, 110, 0.11)"
        pill_fg = "#4B2B59"
    else:
        canvas_bg = "#F7F6F2"
        grid_line = "rgba(21, 94, 99, 0.05)"
        sidebar_bg = "#ECE9E2"
        surface_bg = "#FFFFFF"
        surface_alt = "#F1EFEA"
        border_col = "#D8D3C8"
        ink_main = "#181A1F"
        ink_muted = "#525866"
        accent_primary = "#155E63"
        accent_secondary = "#B85021"
        accent_tertiary = "#5E3A6E"
        accent_banner = "linear-gradient(125deg, #123C42 0%, #1C5259 58%, #3A2A42 100%)"
        pill_bg = "rgba(21, 94, 99, 0.10)"
        pill_fg = "#114B4F"

    st.markdown(
        f"""<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] {{font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif; color: {ink_main};}}
code, pre, .mono {{font-family: 'JetBrains Mono', monospace !important;}}
.stApp {{background-color: {canvas_bg}; background-image: linear-gradient(to right, {grid_line} 1px, transparent 1px), linear-gradient(to bottom, {grid_line} 1px, transparent 1px); background-size: 32px 32px;}}
section[data-testid="stSidebar"] {{background-color: {sidebar_bg}; border-right: 1px solid {border_col};}}
section[data-testid="stSidebar"] .stMarkdown h3 {{letter-spacing: -0.02em; font-weight: 800; color: {ink_main};}}
.masthead-card {{background: {accent_banner}; color: #F8FAFC; border-radius: 20px; padding: 1.8rem 2.1rem; margin-bottom: 1.15rem; border: 1px solid rgba(232, 197, 130, 0.35); box-shadow: 0 18px 38px -18px rgba(18, 60, 66, 0.42); position: relative; overflow: hidden;}}
.masthead-card::after {{content: "SAKSHYA // VERDIGRIS & TERRACOTTA LEDGER"; position: absolute; right: 24px; bottom: 14px; font-family: 'JetBrains Mono', monospace; font-size: 0.68rem; letter-spacing: 0.14em; color: rgba(248, 250, 252, 0.22); pointer-events: none;}}
.masthead-top {{display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 0.9rem;}}
.docket-tag {{display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; padding: 5px 12px; border-radius: 999px; background: rgba(255, 255, 255, 0.09); color: #F8FAFC; border: 1px solid rgba(232, 197, 130, 0.32);}}
.status-led {{width: 8px; height: 8px; border-radius: 50%; background: #6EE7B7; box-shadow: 0 0 10px #6EE7B7;}}
.brand-lockup {{display: flex; align-items: center; gap: 14px;}}
.sakshya-symbol-box {{width: 54px; height: 54px; border-radius: 15px; background: rgba(232, 197, 130, 0.15); border: 1px solid rgba(232, 197, 130, 0.55); display: flex; align-items: center; justify-content: center; flex-shrink: 0;}}
.masthead-title {{font-size: 2.05rem; font-weight: 800; letter-spacing: -0.03em; line-height: 1.15; margin: 0; color: #FFFFFF;}}
.masthead-title span {{color: #E8C582;}}
.masthead-sub {{font-size: 0.98rem; line-height: 1.55; color: #E2E8F0; max-width: 78ch; margin-top: 0.65rem;}}
.brief-strip {{display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin-top: 1.25rem; padding-top: 1.15rem; border-top: 1px solid rgba(255, 255, 255, 0.14);}}
.brief-cell {{background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 12px; padding: 10px 14px;}}
.brief-label {{font-family: 'JetBrains Mono', monospace; font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.08em; color: #CBD5E1;}}
.brief-val {{font-size: 0.92rem; font-weight: 700; color: #FFFFFF; margin-top: 2px;}}
.ai-signal-bar {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_secondary}; border-radius: 14px; padding: 12px 16px; margin-bottom: 1.1rem; font-size: 0.89rem; color: {ink_main}; box-shadow: 0 6px 16px -12px rgba(24, 26, 31, 0.14);}}
[data-testid="stMetric"] {{background: {surface_bg}; border: 1px solid {border_col}; border-top: 3px solid {accent_primary}; padding: 16px 20px; border-radius: 14px; box-shadow: 0 6px 18px -12px rgba(24, 26, 31, 0.12);}}
[data-testid="stMetricLabel"] {{font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; color: {ink_muted}; font-weight: 700;}}
[data-testid="stMetricValue"] {{font-family: 'JetBrains Mono', monospace; font-size: 1.65rem; font-weight: 700; color: {ink_main};}}
.stTabs [data-baseweb="tab-list"] {{gap: 6px; background: {surface_alt}; padding: 6px; border-radius: 14px; border: 1px solid {border_col};}}
.stTabs [data-baseweb="tab"] {{border-radius: 10px; padding: 9px 15px; font-size: 0.87rem; font-weight: 700; color: {ink_muted}; background: transparent; border: none;}}
.stTabs [aria-selected="true"] {{background: {surface_bg} !important; color: {accent_primary} !important; border: 1px solid {accent_tertiary} !important; box-shadow: 0 3px 10px rgba(24, 26, 31, 0.06);}}
.source-line-box {{background: {surface_bg}; border: 1px solid {border_col}; padding: 16px 18px; border-radius: 14px; font-family: 'JetBrains Mono', monospace; font-size: 0.83rem; line-height: 1.8;}}
.highlight-line {{background: rgba(184, 80, 33, 0.14); border-left: 4px solid {accent_secondary}; padding: 4px 10px; border-radius: 6px; font-weight: 600; color: {ink_main};}}
.bait-card {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_tertiary}; padding: 15px 18px; border-radius: 12px; margin-top: 10px; margin-bottom: 12px; font-size: 0.91rem; line-height: 1.55;}}
.stButton > button[kind="primary"] {{background: {accent_primary}; color: #FFFFFF; border: 1px solid {accent_primary}; border-radius: 10px; font-weight: 700;}}
.stButton > button[kind="primary"]:hover {{background: {accent_secondary}; border-color: {accent_secondary}; color: #FFFFFF;}}
.stButton > button {{border-radius: 10px; font-weight: 600; border: 1px solid {border_col};}}
div[data-testid="stForm"] {{background: {surface_bg}; border: 1px solid {border_col}; border-radius: 16px; padding: 1.35rem;}}
.chip-pill {{display: inline-block; background: {pill_bg}; color: {pill_fg}; font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; font-weight: 600; padding: 3px 9px; border-radius: 6px; margin-right: 6px;}}
</style>""",
        unsafe_allow_html=True,
    )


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
    if st.session_state.get("tamper_audit_mode", False):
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


def load_syndicate_case_file():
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
            "10:14 AM - Inspector Vikram Rathore: CBI Digital Arrest warrant issued.\n"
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
    cross_linked_items = [val for (_, val), srcs in repeated_vals.items() if len(srcs) > 1]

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
        "cross_linked_count": len(cross_linked_items),
        "cross_linked_items": cross_linked_items,
        "readiness": readiness,
    }


def compute_syndicate_graph(entity_items, bank_hops):
    """Compute choke-point scores and linked cases for entities and accounts."""
    node_stats = {}

    def touch(node_id: str, node_type: str, source_ref: str, flow_inr: int = 0):
        st_rec = node_stats.setdefault(
            node_id,
            {
                "node": node_id,
                "type": node_type,
                "cases": set(),
                "mentions": 0,
                "flow_inr": 0,
                "choke_score": 0,
            },
        )
        st_rec["cases"].add(source_ref)
        st_rec["mentions"] += 1
        st_rec["flow_inr"] += max(0, int(flow_inr))

    for e in entity_items:
        val = str(e.get("value", "")).strip()
        if val:
            touch(val, e.get("type", "Entity"), e.get("source_id", "EV-000"), 0)

    for h in bank_hops:
        amt = int(h.get("amount_inr", 0))
        layer = h.get("layer", "Hop")
        if h.get("from_acct"):
            touch(h["from_acct"], f"Source ({layer})", layer, amt)
        if h.get("to_acct"):
            touch(h["to_acct"], f"Target ({layer})", layer, amt)

    rows = []
    for rec in node_stats.values():
        case_spread = len(rec["cases"])
        score = min(100, case_spread * 25 + rec["mentions"] * 10 + (rec["flow_inr"] // 25000) * 5)
        rows.append(
            {
                "node": rec["node"],
                "type": rec["type"],
                "linked_sources": ", ".join(sorted(rec["cases"])),
                "source_count": case_spread,
                "flow_inr": rec["flow_inr"],
                "choke_score": score,
            }
        )

    rows.sort(key=lambda x: (-x["choke_score"], -x["flow_inr"], x["node"]))
    return rows


def audit_bsa_sec63(vault_items, chain_ok, two_step_ok):
    """Compute BSA Section 63 admissibility readiness and missing items per vault record."""
    audit_rows = []
    for item in vault_items:
        gaps = []
        if not item.get("sha256") or len(str(item.get("sha256"))) != 64:
            gaps.append("Missing 64-char SHA-256 hash")
        if not item.get("event_ts") or str(item.get("event_ts")).upper() == "MISSING":
            gaps.append("Missing event timestamp")
        if not item.get("clock_tz"):
            gaps.append("Missing clock timezone")
        if not item.get("by"):
            gaps.append("Missing custodian/officer ID")
        if not chain_ok:
            gaps.append("Custody chain hash mismatch")
        if not two_step_ok:
            gaps.append("Officer 2FA verification pending")

        score = max(0, 100 - len(gaps) * 20)
        audit_rows.append(
            {
                "evidence_id": item.get("evidence_id", "EV-???"),
                "source": item.get("source", "Unknown"),
                "hash_prefix": item.get("short_hash", "#-------"),
                "readiness_pct": score,
                "status": "Court-Ready" if not gaps else f"Action Needed ({len(gaps)})",
                "gaps": "; ".join(gaps) if gaps else "Part A hash & metadata intact",
            }
        )
    return audit_rows


def compute_freeze_simulation(bank_hops, frozen_accounts):
    """Compute baseline vs simulated secured/unsecured amounts when extra accounts are frozen."""
    frozen_set = set(frozen_accounts or [])
    total_inr = sum(int(h.get("amount_inr", 0)) for h in bank_hops)
    baseline_secured = 0
    simulated_secured = 0

    for h in bank_hops:
        amt = int(h.get("amount_inr", 0))
        already_secured = any(tag in str(h.get("status", "")).lower() for tag in ("lien", "frozen", "hold"))
        if already_secured:
            baseline_secured += amt
            simulated_secured += amt
        elif h.get("from_acct") in frozen_set or h.get("to_acct") in frozen_set:
            simulated_secured += amt

    incremental_saved = max(0, simulated_secured - baseline_secured)
    remaining_unsecured = max(0, total_inr - simulated_secured)
    return {
        "total_inr": total_inr,
        "baseline_secured": baseline_secured,
        "simulated_secured": simulated_secured,
        "incremental_saved": incremental_saved,
        "remaining_unsecured": remaining_unsecured,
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


apply_classic_forensic_theme(st.session_state.get("soft_tint", False))

SAKSHYA_AI_SVG = """<svg width="34" height="34" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="18" cy="18" r="14.5" stroke="#E8C582" stroke-width="1.8" stroke-dasharray="4 3"/><path d="M5.5 18C8.5 12.8 12.9 10.5 18 10.5C23.1 10.5 27.5 12.8 30.5 18C27.5 23.2 23.1 25.5 18 25.5C12.9 25.5 8.5 23.2 5.5 18Z" stroke="#FFFFFF" stroke-width="1.8"/><circle cx="18" cy="18" r="4.2" fill="#E8C582"/><circle cx="18" cy="18" r="1.5" fill="#123C42"/></svg>"""

with st.sidebar:
    st.markdown("### 🛡️ SAKSHYA Desk")
    st.caption("Digital Forensics • BNS 2023 • NCRP 1930")

    if st.button("✨ Load Syndicate Case File", use_container_width=True, type="primary"):
        load_syndicate_case_file()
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
    tint_toggle = st.toggle("Warm Linen Ledger Variant", value=st.session_state.get("soft_tint", False))
    if tint_toggle != st.session_state.get("soft_tint", False):
        st.session_state["soft_tint"] = tint_toggle
        st.rerun()

    st.session_state["tamper_audit_mode"] = st.checkbox(
        "Simulate Hash Tampering", value=st.session_state.get("tamper_audit_mode", False)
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

for e in entity_items:
    if "provider_intel" not in e:
        e["provider_intel"] = decode_upi_bank(e.get("value", "")) if e.get("type") == "UPI ID" else "Identified Entity"
    if "victim" not in e:
        e["victim"] = e.get("source_id", "UNKNOWN")
    if "line_no" not in e:
        e["line_no"] = 1

metrics = compute_case_metrics(
    vault_items, entity_items, payment_items, bank_hops, chain_ok, two_step_ok
)
syndicate_rows = compute_syndicate_graph(entity_items, bank_hops)
bsa_audit_rows = audit_bsa_sec63(vault_items, chain_ok, two_step_ok)
total_amt = metrics["flagged_inr"]

case_state_label = "ACTIVE SYNDICATE DOCKET" if vault_items else "STANDBY // AWAITING INTAKE"
led_dot_color = "#6EE7B7" if chain_ok else "#FCA5A5"
custody_val = "Verified Chain" if chain_ok else "Tamper Alert"
docket_val = "CYB-NCRP-2026-084" if vault_items else "UNASSIGNED"
auth_val = (
    f"Verified ({st.session_state.get('verified_officer', 'OFFICER')})"
    if two_step_ok
    else f"Pending (Code: {TWO_STEP_PASSCODE})"
)
readiness_val = f"{metrics['readiness']}% Complete"

st.markdown(
    f"""<div class="masthead-card"><div class="masthead-top"><div class="docket-tag"><span class="status-led" style="background:{led_dot_color}; box-shadow: 0 0 10px {led_dot_color};"></span>{case_state_label}</div><div class="docket-tag">BSA SEC. 63 • BNS 2023 • 1930 TRAIL</div></div><div class="brand-lockup"><div class="sakshya-symbol-box" title="SAKSHYA AI Emblem">{SAKSHYA_AI_SVG}</div><h1 class="masthead-title">SAKSHYA AI <span>Forensic Workbench</span></h1></div><div class="masthead-sub">Structured digital evidence sealing with SHA-256 chain verification, multi-layer bank &amp; mule hop tracking, Hinglish/English scam triage, and court-ready dossier export.</div><div class="brief-strip"><div class="brief-cell"><div class="brief-label">Custody Status</div><div class="brief-val">{custody_val}</div></div><div class="brief-cell"><div class="brief-label">Two-Step Check</div><div class="brief-val">{auth_val}</div></div><div class="brief-cell"><div class="brief-label">Readiness Score</div><div class="brief-val">{readiness_val}</div></div><div class="brief-cell"><div class="brief-label">Case Reference</div><div class="brief-val">{docket_val}</div></div></div></div>""",
    unsafe_allow_html=True,
)

top_choke = syndicate_rows[0]["node"] if syndicate_rows else "None yet"
if vault_items or bank_hops:
    shared_txt = ", ".join(metrics["cross_linked_items"]) if metrics["cross_linked_items"] else "None yet"
    st.markdown(
        f"""<div class="ai-signal-bar"><span class="chip-pill">AI CORRELATION ENGINE</span> <strong>Cross-Case Pivots:</strong> {shared_txt} &nbsp;|&nbsp; <strong>Top Choke Point:</strong> {top_choke} &nbsp;|&nbsp; <strong>Unsecured / Active Trail:</strong> ₹{metrics['unsecured_inr']:,.0f}</div>""",
        unsafe_allow_html=True,
    )

m1, m2, m3, m4 = st.columns(4)
m1.metric("Flagged Trail (INR)", f"₹{total_amt:,.0f}")
m2.metric("Secured / Liened", f"₹{metrics['secured_inr']:,.0f}")
m3.metric("Cross-Case Pivots", str(metrics["cross_linked_count"]))
m4.metric("Sealed Evidence", str(len(vault_items)))

if syndicate_rows:
    st.subheader("Syndicate Choke-Point & Cross-Case Links")
    st.dataframe(pd.DataFrame(syndicate_rows), use_container_width=True, hide_index=True)

if bsa_audit_rows:
    st.subheader("BSA Section 63 Admissibility Audit")
    st.dataframe(pd.DataFrame(bsa_audit_rows), use_container_width=True, hide_index=True)

if bank_hops:
    st.subheader("Counterfactual Freeze Simulator")
    candidate_accts = sorted(
        {
            str(h.get("from_acct"))
            for h in bank_hops
            if not any(tag in str(h.get("status", "")).lower() for tag in ("lien", "frozen", "hold")) and h.get("from_acct")
        }
        | {
            str(h.get("to_acct"))
            for h in bank_hops
            if not any(tag in str(h.get("status", "")).lower() for tag in ("lien", "frozen", "hold")) and h.get("to_acct")
        }
    )
    selected_freeze = st.multiselect(
        "Select active/unsecured accounts to freeze earlier:",
        options=candidate_accts,
        default=st.session_state.get("simulated_frozen_accts", []),
    )
    st.session_state["simulated_frozen_accts"] = selected_freeze
    sim = compute_freeze_simulation(bank_hops, selected_freeze)
    s1, s2, s3 = st.columns(3)
    s1.metric("Baseline Secured", f"₹{sim['baseline_secured']:,.0f}")
    s2.metric("Simulated Additional Saved", f"+₹{sim['incremental_saved']:,.0f}")
    s3.metric("Remaining Unsecured", f"₹{sim['remaining_unsecured']:,.0f}")
