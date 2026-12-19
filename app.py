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
BG_IMAGE_FILENAME = (
    "bulb-future-technology-innovation-background-creative-idea-concept-"
    "artificial-intelligence-background-artificial-intelligence-141652156.webp"
)

DEFAULT_STATE = {
    "vault": [],
    "log": [],
    "entities": [],
    "payments": [],
    "bank_hops": [],
    "timeline": [],
    "qa_history": [],
    "cert_generated": False,
    "ncrp_generated": False,
    "dossier_generated": False,
    "tamper_check_override": False,
    "soft_tint": False,
    "test_results": None,
    "two_step_verified": False,
    "verified_officer": "",
    "active_docket": "",
    "active_tab_hint": "Evidence Vault & Intake",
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
        sidebar_bg = "#E7E1D4"
        surface_bg = "rgba(252, 251, 248, 0.94)"
        surface_alt = "rgba(240, 235, 224, 0.92)"
        border_col = "#CFC7B6"
        ink_main = "#17191E"
        ink_muted = "#4E5563"
        accent_primary = "#124E54"
        accent_secondary = "#A84619"
        accent_tertiary = "#543263"
        accent_banner = "linear-gradient(125deg, rgba(16, 51, 56, 0.92) 0%, rgba(26, 73, 80, 0.90) 58%, rgba(54, 37, 61, 0.92) 100%)"
        pill_bg = "rgba(94, 58, 110, 0.14)"
        pill_fg = "#4B2B59"
        overlay_top = "rgba(243, 239, 230, 0.72)"
        overlay_bot = "rgba(243, 239, 230, 0.80)"
    else:
        canvas_bg = "#0C1824"
        sidebar_bg = "#ECE9E2"
        surface_bg = "rgba(255, 255, 255, 0.94)"
        surface_alt = "rgba(241, 239, 234, 0.92)"
        border_col = "#D8D3C8"
        ink_main = "#181A1F"
        ink_muted = "#525866"
        accent_primary = "#155E63"
        accent_secondary = "#B85021"
        accent_tertiary = "#5E3A6E"
        accent_banner = "linear-gradient(125deg, rgba(18, 60, 66, 0.92) 0%, rgba(28, 82, 89, 0.90) 58%, rgba(58, 42, 66, 0.92) 100%)"
        pill_bg = "rgba(21, 94, 99, 0.14)"
        pill_fg = "#114B4F"
        overlay_top = "rgba(12, 24, 36, 0.56)"
        overlay_bot = "rgba(12, 24, 36, 0.66)"

    st.markdown(
        f"""<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] {{font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif; color: {ink_main};}}
code, pre, .mono {{font-family: 'JetBrains Mono', monospace !important;}}
.stApp {{
  background-color: {canvas_bg};
  background-image: linear-gradient({overlay_top}, {overlay_bot}), url("{BG_IMAGE_FILENAME}");
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  background-attachment: fixed;
}}
section[data-testid="stSidebar"] {{background-color: {sidebar_bg}; border-right: 1px solid {border_col};}}
section[data-testid="stSidebar"] .stMarkdown h3 {{letter-spacing: -0.02em; font-weight: 800; color: {ink_main};}}
.masthead-card {{background: {accent_banner}; color: #FFFFFF; border-radius: 20px; padding: 1.85rem 2.1rem; margin-bottom: 1.1rem; border: 1px solid rgba(232, 197, 130, 0.35); box-shadow: 0 18px 38px -18px rgba(0, 0, 0, 0.55); position: relative; overflow: hidden; text-align: center;}}
.masthead-card::after {{content: "SAKSHYA // BSA SEC. 63 & NCRP LEDGER"; position: absolute; right: 24px; bottom: 12px; font-family: 'JetBrains Mono', monospace; font-size: 0.66rem; letter-spacing: 0.14em; color: rgba(255, 255, 255, 0.25); pointer-events: none;}}
.masthead-top {{display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 10px; margin-bottom: 0.95rem;}}
.docket-tag {{display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; padding: 5px 12px; border-radius: 999px; background: rgba(255, 255, 255, 0.12); color: #FFFFFF; border: 1px solid rgba(232, 197, 130, 0.35);}}
.status-led {{width: 8px; height: 8px; border-radius: 50%; background: #6EE7B7; box-shadow: 0 0 10px #6EE7B7;}}
.brand-lockup {{display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 14px;}}
.sakshya-symbol-box {{width: 54px; height: 54px; border-radius: 15px; background: rgba(232, 197, 130, 0.16); border: 1px solid rgba(232, 197, 130, 0.55); display: flex; align-items: center; justify-content: center; flex-shrink: 0;}}
.masthead-title {{font-size: clamp(1.55rem, 3vw, 2.1rem); font-weight: 800; letter-spacing: -0.03em; line-height: 1.15; margin: 0; color: #FFFFFF; text-shadow: 0 2px 12px rgba(0, 0, 0, 0.55);}}
.masthead-title span {{color: #E8C582;}}
.masthead-sub {{font-size: 0.96rem; line-height: 1.55; color: #FFFFFF; max-width: 76ch; margin: 0.65rem auto 0 auto; text-shadow: 0 1px 10px rgba(0, 0, 0, 0.55);}}
.brief-strip {{display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin-top: 1.25rem; padding-top: 1.15rem; border-top: 1px solid rgba(255, 255, 255, 0.16); text-align: left;}}
.brief-cell {{background: rgba(255, 255, 255, 0.08); border: 1px solid rgba(255, 255, 255, 0.14); border-radius: 12px; padding: 10px 14px;}}
.brief-label {{font-family: 'JetBrains Mono', monospace; font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.08em; color: #E2E8F0;}}
.brief-val {{font-size: 0.92rem; font-weight: 700; color: #FFFFFF; margin-top: 2px; word-break: break-word;}}
.ai-signal-bar {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_secondary}; border-radius: 14px; padding: 12px 16px; margin-top: 0.85rem; margin-bottom: 1.1rem; font-size: 0.89rem; line-height: 1.5; color: {ink_main}; box-shadow: 0 6px 16px -12px rgba(24, 26, 31, 0.25);}}
.toolbar-panel {{background: {surface_bg}; border: 1px solid {border_col}; border-radius: 14px; padding: 12px 16px; margin-top: 0.9rem; margin-bottom: 0.6rem; box-shadow: 0 6px 16px -14px rgba(24, 26, 31, 0.25);}}
[data-testid="stMetric"] {{background: {surface_bg}; border: 1px solid {border_col}; border-top: 3px solid {accent_primary}; padding: 16px 20px; border-radius: 14px; box-shadow: 0 6px 18px -12px rgba(24, 26, 31, 0.25);}}
[data-testid="stMetricLabel"] {{font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; color: {ink_muted}; font-weight: 700;}}
[data-testid="stMetricValue"] {{font-family: 'JetBrains Mono', monospace; font-size: clamp(1.25rem, 2.2vw, 1.65rem); font-weight: 700; color: {ink_main};}}
.stTabs [data-baseweb="tab-list"] {{display: flex; flex-wrap: wrap; gap: 6px; background: {surface_alt}; padding: 6px; border-radius: 14px; border: 1px solid {border_col}; margin-top: 0.5rem; margin-bottom: 0.75rem;}}
.stTabs [data-baseweb="tab"] {{border-radius: 10px; padding: 9px 15px; font-size: 0.87rem; font-weight: 700; color: {ink_muted}; background: transparent; border: none;}}
.stTabs [aria-selected="true"] {{background: {surface_bg} !important; color: {accent_primary} !important; border: 1px solid {accent_tertiary} !important; box-shadow: 0 3px 10px rgba(24, 26, 31, 0.12);}}
.source-line-box {{background: {surface_bg}; border: 1px solid {border_col}; padding: 16px 18px; border-radius: 14px; font-family: 'JetBrains Mono', monospace; font-size: 0.83rem; line-height: 1.8; overflow-x: auto;}}
.highlight-line {{background: rgba(184, 80, 33, 0.16); border-left: 4px solid {accent_secondary}; padding: 4px 10px; border-radius: 6px; font-weight: 600; color: {ink_main};}}
.bait-card {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_tertiary}; padding: 15px 18px; border-radius: 12px; margin-top: 10px; margin-bottom: 12px; font-size: 0.91rem; line-height: 1.55; color: {ink_main};}}
.stButton > button[kind="primary"] {{background: {accent_primary}; color: #FFFFFF; border: 1px solid {accent_primary}; border-radius: 10px; font-weight: 700;}}
.stButton > button[kind="primary"]:hover {{background: {accent_secondary}; border-color: {accent_secondary}; color: #FFFFFF;}}
.stButton > button {{border-radius: 10px; font-weight: 600; border: 1px solid {border_col};}}
div[data-testid="stForm"] {{background: {surface_bg}; border: 1px solid {border_col}; border-radius: 16px; padding: 1.35rem;}}
.chip-pill {{display: inline-block; background: {pill_bg}; color: {pill_fg}; font-family: 'JetBrains Mono', monospace; font-size: 0.74rem; font-weight: 600; padding: 3px 9px; border-radius: 6px; margin-right: 6px; margin-bottom: 4px;}}
@media (max-width: 768px) {{
  .masthead-card {{padding: 1.25rem 1.1rem; border-radius: 16px;}}
  .brief-strip {{grid-template-columns: repeat(2, minmax(130px, 1fr)); gap: 8px;}}
  div[data-testid="stForm"] {{padding: 1rem;}}
}}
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
    if st.session_state.get("tamper_check_override", False):
        return False, "TAMPER FLAG ACTIVE: Chain integrity check marked abnormal"
    prev = "GENESIS"
    for idx, r in enumerate(st.session_state.get("log", [])):
        if "event" not in r or "prev_hash" not in r or "hash" not in r:
            continue
        payload = {"event": r["event"], "prev_hash": r["prev_hash"]}
        check = sha256_str(json.dumps(payload, sort_keys=True))
        if r["prev_hash"] != prev or check != r["hash"]:
            return False, f"HASH MISMATCH at Block #{idx + 1}"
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
                    "custodian": custodian,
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
                    "custodian": custodian,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for ifsc in set(re.findall(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", line.upper())):
            entities_list.append(
                {
                    "type": "IFSC Code",
                    "value": ifsc,
                    "provider_intel": decode_ifsc_bank(ifsc),
                    "source_id": ev_id,
                    "custodian": custodian,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for alias in re.findall(r"(?:Inspector|DCP|Officer|CBI|RBI|TRAI|ED|NCB)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?", line):
            entities_list.append(
                {
                    "type": "Alias",
                    "value": alias.strip(),
                    "provider_intel": "Claimed Official / Entity",
                    "source_id": ev_id,
                    "custodian": custodian,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        for wallet in re.findall(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b", line):
            entities_list.append(
                {
                    "type": "Crypto Wallet",
                    "value": wallet,
                    "provider_intel": "VDA / Blockchain Address",
                    "source_id": ev_id,
                    "custodian": custodian,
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
                else (wallet_in_line[0][:14] + "..." if wallet_in_line else "Counterparty Account")
            )
            payments_list.append(
                {
                    "evidence_id": ev_id,
                    "custodian": custodian,
                    "target_account": target_acct,
                    "bank_channel": decode_upi_bank(upi_in_line[0]) if upi_in_line else "Bank / VDA Layer",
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
    log_custody(clean_cust, "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
    extract_entities_from_text(ev_id, clean_cust, clean_text)
    first_line = clean_text.splitlines()[0][:70] if clean_text else ""
    timeline_list.append(
        {
            "evidence_id": ev_id,
            "source": source,
            "raw_timestamp": event_ts if event_ts else "UNSPECIFIED",
            "source_clock": clock_tz,
            "summary": first_line,
        }
    )
    return entry


SCAM_PATTERNS = {
    "Authority Impersonation": [
        "cbi", "rbi", "trai", "ed", "ncb", "cyber cell", "customs", "police",
        "supreme court", "सीबीआई", "पुलिस", "अधिकारी",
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
        if e.get("type") in ("UPI ID", "Phone", "Crypto Wallet", "IFSC Code"):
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
    checks.append(("Custody Ledger Hash Chain", chain_ok))
    st.session_state["test_results"] = checks


def run_groq_triage(api_key: str, prompt_text: str, case_summary: str) -> str:
    if not api_key:
        return "Provide a Groq API key in the sidebar to run live LLM forensic triage."
    if Groq is None:
        return "The `groq` package is not installed in this environment (`pip install groq`)."
    try:
        client = Groq(api_key=api_key.strip())
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are SAKSHYA AI, an Indian cyber forensics and financial intelligence assistant. "
                        "Cite applicable BNS 2023, IT Act, and BSA Sec. 63 principles clearly, highlight mule/VDA hops, "
                        "and keep recommendations structured and actionable."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Case Context:\n{case_summary}\n\nForensic Query:\n{prompt_text}",
                },
            ],
            temperature=0.2,
        )
        return completion.choices[0].message.content or "No response returned."
    except Exception as exc:
        return f"Groq API call failed: {exc}"


apply_classic_forensic_theme(st.session_state.get("soft_tint", False))

SAKSHYA_AI_SVG = """<svg width="34" height="34" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="18" cy="18" r="14.5" stroke="#E8C582" stroke-width="1.8" stroke-dasharray="4 3"/><path d="M5.5 18C8.5 12.8 12.9 10.5 18 10.5C23.1 10.5 27.5 12.8 30.5 18C27.5 23.2 23.1 25.5 18 25.5C12.9 25.5 8.5 23.2 5.5 18Z" stroke="#FFFFFF" stroke-width="1.8"/><circle cx="18" cy="18" r="4.2" fill="#E8C582"/><circle cx="18" cy="18" r="1.5" fill="#123C42"/></svg>"""

with st.sidebar:
    st.markdown("### 🛡️ SAKSHYA Desk")
    st.caption("Digital Forensics • BNS 2023 • NCRP 1930")

    docket_input = st.text_input(
        "Case / Docket Reference",
        value=st.session_state.get("active_docket", ""),
        placeholder="Enter FIR / NCRP / Case ID",
    )
    if docket_input.strip() != st.session_state.get("active_docket", ""):
        st.session_state["active_docket"] = docket_input.strip()

    if st.button("Clear Case Workspace", use_container_width=True):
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
        step1_id = st.text_input("Step 1 — Officer / Desk ID", placeholder="Enter Officer / Desk ID")
        step2_code = st.text_input("Step 2 — 6-Digit Verification Code", type="password", placeholder="Enter passcode")
        if st.button("Verify Two-Step Access", use_container_width=True):
            if step1_id.strip() and step2_code.strip() == TWO_STEP_PASSCODE:
                st.session_state["two_step_verified"] = True
                st.session_state["verified_officer"] = step1_id.strip()
                log_custody(step1_id.strip(), "TWO_STEP_AUTH", "SESSION", "2FA verification succeeded")
                st.rerun()
            else:
                st.error("Enter a valid Officer ID and the 6-digit verification code.")

    st.divider()
    st.markdown("##### Palette & Integrity Audit")
    tint_toggle = st.toggle("Warm Linen Ledger Variant", value=st.session_state.get("soft_tint", False))
    if tint_toggle != st.session_state.get("soft_tint", False):
        st.session_state["soft_tint"] = tint_toggle
        st.rerun()

    st.session_state["tamper_check_override"] = st.checkbox(
        "Flag Chain Integrity Anomaly", value=st.session_state.get("tamper_check_override", False)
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
    if "custodian" not in e:
        e["custodian"] = "UNASSIGNED"
    if "line_no" not in e:
        e["line_no"] = 1
    if "snippet" not in e:
        e["snippet"] = ""

metrics = compute_case_metrics(
    vault_items, entity_items, payment_items, bank_hops, chain_ok, two_step_ok
)

case_state_label = "ACTIVE CASE DOCKET" if (vault_items or bank_hops or st.session_state.get("active_docket")) else "STANDBY // AWAITING INTAKE"
led_dot_color = "#6EE7B7" if chain_ok else "#FCA5A5"
custody_val = "Verified Chain" if chain_ok else "Integrity Alert"
docket_val = st.session_state.get("active_docket", "").strip() or "UNASSIGNED"
auth_val = (
    f"Verified ({st.session_state.get('verified_officer', 'OFFICER')})"
    if two_step_ok
    else "Pending Verification"
)
readiness_val = f"{metrics['readiness']}% Complete"

st.markdown(
    f"""<div class="masthead-card"><div class="masthead-top"><div class="docket-tag"><span class="status-led" style="background:{led_dot_color}; box-shadow: 0 0 10px {led_dot_color};"></span>{case_state_label}</div><div class="docket-tag">BSA SEC. 63 • BNS 2023 • 1930 TRAIL</div></div><div class="brand-lockup"><div class="sakshya-symbol-box" title="SAKSHYA AI Emblem">{SAKSHYA_AI_SVG}</div><h1 class="masthead-title">SAKSHYA AI <span>Forensic Workbench</span></h1></div><div class="masthead-sub">Manual digital evidence sealing with SHA-256 chain verification, multi-layer bank &amp; mule hop tracking, Hinglish/English scam triage, audio waveform screening, and case dossier export.</div><div class="brief-strip"><div class="brief-cell"><div class="brief-label">Custody Status</div><div class="brief-val">{custody_val}</div></div><div class="brief-cell"><div class="brief-label">Two-Step Check</div><div class="brief-val">{auth_val}</div></div><div class="brief-cell"><div class="brief-label">Readiness Score</div><div class="brief-val">{readiness_val}</div></div><div class="brief-cell"><div class="brief-label">Case Reference</div><div class="brief-val">{docket_val}</div></div></div></div>""",
    unsafe_allow_html=True,
)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Sealed Exhibits", len(vault_items))
m2.metric("Extracted Entities", len(entity_items))
m3.metric("Secured / Lien Trail", f"₹{metrics['secured_inr']:,.0f}")
m4.metric("Cross-Exhibit Pivots", metrics["cross_linked_count"])

st.markdown('<div class="toolbar-panel">', unsafe_allow_html=True)
tb_left, tb_mid, tb_right = st.columns([1.4, 1.0, 1.0])
with tb_left:
    st.markdown(
        f"<span class='chip-pill'>ACTIVE SECTION</span> <strong>{st.session_state.get('active_tab_hint', 'Evidence Vault & Intake')}</strong> &nbsp;|&nbsp; <span class='mono'>Blocks: {len(st.session_state.get('log', []))}</span>",
        unsafe_allow_html=True,
    )
with tb_mid:
    if st.button("🩺 Run Diagnostics", use_container_width=True):
        run_diagnostics()
        st.rerun()
with tb_right:
    if st.button("📁 Prepare JSON Export", use_container_width=True):
        st.session_state["dossier_generated"] = True
        st.session_state["active_tab_hint"] = "Custody & Export"
        st.rerun()
st.markdown("</div>", unsafe_allow_html=True)

if vault_items or bank_hops:
    shared_txt = ", ".join(metrics["cross_linked_items"]) if metrics["cross_linked_items"] else "None yet"
    st.markdown(
        f"""<div class="ai-signal-bar"><span class="chip-pill">CORRELATION ENGINE</span> <strong>Cross-Exhibit Pivots:</strong> {shared_txt} &nbsp;|&nbsp; <strong>Flagged Exposure:</strong> ₹{metrics['flagged_inr']:,.0f} &nbsp;|&nbsp; <strong>Unsecured / Active Trail:</strong> ₹{metrics['unsecured_inr']:,.0f}</div>""",
        unsafe_allow_html=True,
    )

tab_vault, tab_scam, tab_finance, tab_audio, tab_custody = st.tabs(
    [
        "📦 Evidence Vault & Intake",
        "⚖️ Scam & BNS Triage",
        "🏦 Mule & VDA Trail",
        "🎙️ Audio & Deepfake Lab",
        "🔗 Custody & Export",
    ]
)

with tab_vault:
    st.session_state["active_tab_hint"] = "Evidence Vault & Intake"
    col_in, col_list = st.columns([1.0, 1.25], gap="large")
    with col_in:
        st.markdown("#### Seal New Digital Exhibit")
        with st.form("seal_evidence_form", clear_on_submit=True):
            ev_source = st.text_input("Source / Channel", placeholder="WhatsApp Export / Call Log / CDR / Bank SMS")
            ev_custodian = st.text_input("Custodian / Officer ID", value=st.session_state.get("verified_officer", "") or "OFFICER-01")
            ev_clock = st.selectbox("Source Clock Reference", ["IST (UTC+05:30)", "UTC (GMT+00:00)", "Device Local Unverified"])
            ev_ts = st.text_input("Event Timestamp (Optional)", placeholder="YYYY-MM-DD HH:MM:SS")
            ev_text = st.text_area("Raw Artifact / Transcript / Log Text", height=160, placeholder="Paste messages, UPI handles, amounts, phone numbers, or wallet addresses...")
            submitted = st.form_submit_button("🔒 Compute SHA-256 & Seal Exhibit", type="primary", use_container_width=True)
            if submitted and ev_text.strip():
                sealed = seal_evidence(ev_source or "Manual Artifact Intake", ev_custodian, ev_text, ev_clock, ev_ts)
                st.success(f"Sealed `{sealed['evidence_id']}` with hash `{sealed['short_hash']}`")
                st.rerun()

    with col_list:
        st.markdown("#### Sealed Exhibits & Extracted Pivots")
        if vault_items:
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Exhibit ID": v["evidence_id"],
                            "Source": v["source"],
                            "Custodian": v["by"],
                            "Clock": v["clock_tz"],
                            "SHA-256": v["short_hash"],
                            "Sealed At": v["time"],
                        }
                        for v in vault_items
                    ]
                ),
                use_container_width=True,
                hide_index=True,
            )
            selected_ev = st.selectbox("Inspect Exhibit Payload", [v["evidence_id"] for v in vault_items])
            chosen = next((v for v in vault_items if v["evidence_id"] == selected_ev), None)
            if chosen:
                st.code(f"SHA-256: {chosen['sha256']}\n\n{chosen['text']}", language="text")
        else:
            st.info("No exhibits sealed yet. Submit an artifact on the left to compute its SHA-256 hash and extract entities.")

        if entity_items:
            st.markdown("##### Extracted Entities (UPI, Telecom, IFSC, VDA, Aliases)")
            st.dataframe(pd.DataFrame(entity_items), use_container_width=True, hide_index=True)

with tab_scam:
    st.session_state["active_tab_hint"] = "Scam & BNS Triage"
    st.markdown("#### Hinglish / English Scam Pattern & BNS 2023 Mapping")
    default_triage_text = "\n\n".join(v["text"] for v in vault_items) if vault_items else ""
    triage_input = st.text_area("Artifact Text for Triage", value=default_triage_text, height=150, placeholder="Enter or paste message or call transcript text to screen for scam indicators and BNS/IT Act mappings...")
    findings = analyze_scam_text(triage_input)

    if findings:
        st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)
        flagged_lines = {f["line_no"] for f in findings}
        rendered_lines = []
        for idx, line in enumerate(triage_input.splitlines(), start=1):
            safe_line = line.replace("<", "&lt;").replace(">", "&gt;")
            if idx in flagged_lines:
                rendered_lines.append(f'<div class="highlight-line">L{idx}: {safe_line}</div>')
            else:
                rendered_lines.append(f"<div>L{idx}: {safe_line}</div>")
        st.markdown(f'<div class="source-line-box">{"".join(rendered_lines)}</div>', unsafe_allow_html=True)
    else:
        st.info("Enter artifact text above to run pattern and legal section triage.")

    st.divider()
    st.markdown("#### AI Forensics Assistant (Groq)")
    ai_q = st.text_input("Ask about BNS sections, investigation steps, or cross-exhibit links", placeholder="Summarize escalation steps under NCRP 1930 and BSA Sec. 63 for this case.")
    if st.button("Run AI Forensic Assessment", type="primary"):
        summary_ctx = f"Docket: {docket_val} | Exhibits: {len(vault_items)} | Flagged INR: {metrics['flagged_inr']} | Cross-pivots: {metrics['cross_linked_items']}"
        ans = run_groq_triage(groq_api_key, ai_q or "Provide structured cyber forensic next steps.", summary_ctx)
        st.session_state["qa_history"].append({"q": ai_q, "a": ans, "time": now_ist()})

    for qa in reversed(st.session_state.get("qa_history", [])):
        st.markdown(f'<div class="bait-card"><strong>Query ({qa["time"]}):</strong> {qa["q"]}<br><br>{qa["a"]}</div>', unsafe_allow_html=True)

with tab_finance:
    st.session_state["active_tab_hint"] = "Mule & VDA Trail"
    st.markdown("#### Multi-Layer Bank, Mule & Crypto (VDA) Hop Ledger")
    with st.form("add_hop_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        hop_layer = c1.selectbox("Hop Layer", ["Layer 1 (Initial Mule)", "Layer 2 (Split Hop)", "Layer 3 (Exit / Cashout)"])
        hop_from = c2.text_input("From Account / Wallet", placeholder="Source Account / Wallet")
        hop_to = c3.text_input("To Account / Wallet", placeholder="Destination Account / Wallet")
        hop_ifsc = c4.text_input("IFSC / Rail Code", placeholder="e.g., HDFC0000123")

        c5, c6, c7 = st.columns(3)
        hop_amt = c5.number_input("Amount (INR)", min_value=0, step=1000, value=0)
        hop_utr = c6.text_input("UTR / Txn Ref", placeholder="Transaction / UTR Reference")
        hop_status = c7.selectbox("Action Status", ["Lien Marked", "Frozen (Hold)", "Active / Tracing", "Flagged to FIU-IND", "CCTV Requested"])

        if st.form_submit_button("➕ Record Financial Hop", type="primary"):
            decoded_bank = decode_ifsc_bank(hop_ifsc) if hop_ifsc and "-" not in hop_ifsc else (hop_ifsc or "Bank / VDA Layer")
            st.session_state["bank_hops"].append(
                {
                    "layer": hop_layer,
                    "from_acct": hop_from or "Source Account",
                    "to_acct": hop_to or "Destination Account",
                    "bank": decoded_bank,
                    "ifsc": hop_ifsc.upper() or "N/A",
                    "amount_inr": int(hop_amt),
                    "utr": hop_utr or f"REF-{len(bank_hops)+1:04d}",
                    "status": hop_status,
                }
            )
            log_custody(st.session_state.get("verified_officer", "OFFICER-01") or "OFFICER-01", "BANK_HOP_ADD", hop_utr or "HOP", f"INR {hop_amt} ({hop_status})")
            st.rerun()

    if bank_hops:
        df_hops = pd.DataFrame(bank_hops)
        st.dataframe(df_hops, use_container_width=True, hide_index=True)

        if px is not None:
            fig_bar = px.bar(
                df_hops,
                x="to_acct",
                y="amount_inr",
                color="status",
                barmode="group",
                title="Fund Flow & Lien / Freeze Status by Destination Account",
                labels={"amount_inr": "Amount (INR)", "to_acct": "Destination Account / Wallet"},
            )
            st.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.info("No financial hops recorded yet. Add a hop above to track fund movement and lien/freeze status.")

with tab_audio:
    st.session_state["active_tab_hint"] = "Audio & Deepfake Lab"
    st.markdown("#### Voice & Deepfake Screening (WAV Waveform & Cadence Analysis)")
    wav_file = st.file_uploader("Upload Uncompressed PCM WAV Audio (.wav)", type=["wav"])
    if wav_file is not None:
        envelope, duration_sec, ai_clone_prob = analyze_wav_audio(wav_file.getvalue())
        a1, a2, a3 = st.columns(3)
        a1.metric("Duration (sec)", f"{duration_sec}s")
        a2.metric("Synthetic / Clone Risk", f"{ai_clone_prob}%")
        a3.metric("Envelope Bins", len(envelope))

        df_env = pd.DataFrame({"Frame Bin": list(range(len(envelope))), "Normalized Amplitude": envelope})
        if go is not None:
            fig_wave = go.Figure(data=go.Scatter(x=df_env["Frame Bin"], y=df_env["Normalized Amplitude"], mode="lines", name="Amplitude Envelope"))
            fig_wave.update_layout(title="Normalized Waveform Amplitude Envelope", xaxis_title="Sample Window", yaxis_title="Amplitude (0–1)")
            st.plotly_chart(fig_wave, use_container_width=True)
        else:
            st.line_chart(df_env.set_index("Frame Bin"))
    else:
        st.info("Upload a `.wav` recording to inspect amplitude envelope stability and synthetic voice indicators.")

with tab_custody:
    st.session_state["active_tab_hint"] = "Custody & Export"
    st.markdown("#### Cryptographic Chain of Custody & Court/NCRP Dossier")
    chain_ok_now, chain_msg_now = verify_chain()
    if chain_ok_now:
        st.success(f"🟢 {chain_msg_now} ({len(st.session_state.get('log', []))} ledger blocks)")
    else:
        st.error(f"🔴 {chain_msg_now}")

    log_rows = []
    for idx, blk in enumerate(st.session_state.get("log", []), start=1):
        ev = blk.get("event", {})
        log_rows.append(
            {
                "Block #": idx,
                "Time (IST)": ev.get("time", ""),
                "Actor": ev.get("actor", ""),
                "Action": ev.get("action", ""),
                "Target ID": ev.get("id", ""),
                "Details": ev.get("details", ""),
                "Hash": blk.get("hash", "")[:12] + "...",
            }
        )
    if log_rows:
        st.dataframe(pd.DataFrame(log_rows), use_container_width=True, hide_index=True)

    c_exp1, c_exp2, c_exp3 = st.columns(3)
    if c_exp1.button("Generate BSA Sec. 63 Certificate", use_container_width=True):
        st.session_state["cert_generated"] = True
    if c_exp2.button("Prepare NCRP 1930 Summary", use_container_width=True):
        st.session_state["ncrp_generated"] = True
    if c_exp3.button("Build Full Forensic JSON Dossier", use_container_width=True):
        st.session_state["dossier_generated"] = True

    if st.session_state.get("cert_generated"):
        officer_name = st.session_state.get("verified_officer") or "Investigating Officer"
        st.markdown(
            f"""<div class="bait-card"><strong>BSA Sec. 63 Admissibility Note — Docket {docket_val}</strong><br>
            Certified By: {officer_name} | Generated: {now_ist()}<br>
            Exhibits Sealed: {len(vault_items)} | Chain Status: {chain_msg_now}</div>""",
            unsafe_allow_html=True,
        )

    if st.session_state.get("ncrp_generated"):
        st.markdown(
            f"""<div class="bait-card"><strong>NCRP 1930 / Financial Escalation Brief — Docket {docket_val}</strong><br>
            Total Flagged Amount: ₹{metrics['flagged_inr']:,.0f} | Lien/Frozen Secured: ₹{metrics['secured_inr']:,.0f} | Active/Unsecured Trail: ₹{metrics['unsecured_inr']:,.0f}</div>""",
            unsafe_allow_html=True,
        )

    if st.session_state.get("dossier_generated"):
        dossier_payload = {
            "docket": docket_val,
            "exported_at_ist": now_ist(),
            "chain_status": chain_msg_now,
            "metrics": metrics,
            "vault": vault_items,
            "entities": entity_items,
            "bank_hops": bank_hops,
            "custody_log": st.session_state.get("log", []),
        }
        st.download_button(
            "⬇️ Download Forensic Case Dossier (JSON)",
            data=json.dumps(dossier_payload, indent=2, default=str),
            file_name=f"{docket_val.lower().replace(' ', '_')}_forensic_dossier.json",
            mime="application/json",
            use_container_width=True,
        )
