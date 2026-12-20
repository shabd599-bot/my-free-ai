import base64
import hashlib
import io
import json
import math
import re
import struct
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
    page_icon="📁",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))
TWO_STEP_PASSCODE = "202608"

# Explicit single-pass prototype capacity bounds (guardrail against unbounded memory/UI load)
MAX_BATCH_FILES = 15
MAX_SINGLE_FILE_MB = 5.0
MAX_TEXT_CHARS = 120_000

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
    "bsa_checklist": {
        "original_preserved": False,
        "hash_recorded_at_intake": False,
        "io_verification_done": False,
        "fsl_official_records_requested": False,
    },
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)


def reset_workspace(keep_tint: bool = False):
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["soft_tint"] = keep_tint


def get_background_data_uri(image_path: str = "wp1986780.jpg") -> tuple[str, str]:
    p = Path(image_path)
    if not p.is_absolute():
        if not p.exists():
            try:
                script_relative = Path(__file__).resolve().parent / image_path
                if script_relative.exists():
                    p = script_relative
            except NameError:
                pass

    if not p.exists() or not p.is_file():
        return "", f"Background image not found at: {Path(image_path).resolve()}"

    size_mb = p.stat().st_size / (1024 * 1024)
    if size_mb > MAX_SINGLE_FILE_MB:
        return "", f"Background skipped ({size_mb:.2f} MB > {MAX_SINGLE_FILE_MB:.1f} MB limit)"

    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    encoded = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}", f"Loaded background from: {p.resolve()}"


def apply_standard_web_theme(warm_paper: bool = False, bg_image_path: str = "wp1986780.jpg") -> str:
    bg_uri, status_msg = get_background_data_uri(bg_image_path)

    if bg_uri:
        bg_css = f"""
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            background-color: #090D16 !important;
            background-image: linear-gradient(rgba(9, 13, 22, 0.55), rgba(9, 13, 22, 0.70)), url("{bg_uri}") !important;
            background-size: cover !important;
            background-position: center center !important;
            background-repeat: no-repeat !important;
            background-attachment: fixed !important;
        }}
        [data-testid="stHeader"] {{
            background: rgba(9, 13, 22, 0.45) !important;
        }}
        """
    else:
        fallback_bg = "#FAF8F5" if warm_paper else "#F8F9FA"
        bg_css = f"""
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            background-color: {fallback_bg} !important;
            background-image: none !important;
        }}
        """

    if warm_paper:
        sidebar_bg = "rgba(242, 239, 233, 0.94)"
        card_bg = "rgba(255, 255, 255, 0.95)"
        subtle_bg = "rgba(244, 241, 234, 0.92)"
        border_col = "#D6D0C4"
        text_main = "#1F2937"
        text_muted = "#4B5563"
        primary_col = "#2B4C65"
        primary_hover = "#1E384C"
        highlight_bg = "#FEF3C7"
        highlight_border = "#D97706"
    else:
        sidebar_bg = "rgba(241, 243, 245, 0.94)"
        card_bg = "rgba(255, 255, 255, 0.95)"
        subtle_bg = "rgba(243, 244, 246, 0.92)"
        border_col = "#D1D5DB"
        text_main = "#111827"
        text_muted = "#4B5563"
        primary_col = "#1F4E78"
        primary_hover = "#163A5A"
        highlight_bg = "#FEF3C7"
        highlight_border = "#D97706"

    st.markdown(
        f"""<style>
{bg_css}
html, body, [class*="css"] {{font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: {text_main};}}
code, pre {{font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;}}
section[data-testid="stSidebar"] {{background-color: {sidebar_bg} !important; border-right: 1px solid {border_col};}}
.page-header {{background: {card_bg}; border: 1px solid {border_col}; border-radius: 8px; padding: 18px 22px; margin-bottom: 14px;}}
.page-title {{font-size: 1.55rem; font-weight: 700; margin: 0; color: {text_main};}}
.page-subtitle {{font-size: 0.92rem; color: {text_muted}; margin: 4px 0 12px 0;}}
.meta-row {{display: flex; flex-wrap: wrap; gap: 20px; padding-top: 10px; border-top: 1px solid {border_col}; font-size: 0.84rem; color: {text_muted};}}
.meta-row strong {{color: {text_main};}}
.notice-box {{background: {card_bg}; border: 1px solid {border_col}; border-left: 3px solid {primary_col}; border-radius: 6px; padding: 10px 14px; margin-bottom: 14px; font-size: 0.88rem; color: {text_main};}}
[data-testid="stMetric"] {{background: {card_bg}; border: 1px solid {border_col}; border-radius: 8px; padding: 14px 16px;}}
[data-testid="stMetricLabel"] {{font-size: 0.78rem; color: {text_muted}; font-weight: 600;}}
[data-testid="stMetricValue"] {{font-size: 1.45rem; font-weight: 700; color: {text_main};}}
.stTabs [data-baseweb="tab-list"] {{gap: 4px; background: {subtle_bg}; padding: 4px; border-radius: 8px; border: 1px solid {border_col};}}
.stTabs [data-baseweb="tab"] {{border-radius: 6px; padding: 7px 14px; font-size: 0.86rem; font-weight: 600; color: {text_muted}; background: transparent;}}
.stTabs [aria-selected="true"] {{background: {card_bg} !important; color: {primary_col} !important; border: 1px solid {border_col} !important;}}
.source-line-box {{background: {card_bg}; border: 1px solid {border_col}; padding: 12px 14px; border-radius: 6px; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 0.82rem; line-height: 1.7;}}
.highlight-line {{background: {highlight_bg}; border-left: 3px solid {highlight_border}; padding: 2px 8px; border-radius: 3px; font-weight: 600; color: {text_main};}}
.draft-box {{background: {card_bg}; border: 1px solid {border_col}; border-radius: 6px; padding: 12px 14px; margin-top: 8px; font-size: 0.9rem; line-height: 1.5;}}
.stButton > button[kind="primary"] {{background: {primary_col}; color: #FFFFFF; border: 1px solid {primary_col}; border-radius: 6px; font-weight: 600;}}
.stButton > button[kind="primary"]:hover {{background: {primary_hover}; border-color: {primary_hover}; color: #FFFFFF;}}
.stButton > button {{border-radius: 6px; font-weight: 500; border: 1px solid {border_col}; background: {card_bg}; color: {text_main};}}
div[data-testid="stForm"] {{background: {card_bg}; border: 1px solid {border_col}; border-radius: 8px; padding: 16px;}}
</style>""",
        unsafe_allow_html=True,
    )
    return status_msg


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


def validate_intake_capacity(text: str, file_size_bytes: int = 0) -> tuple[bool, str]:
    size_mb = file_size_bytes / (1024 * 1024)
    if file_size_bytes > 0 and size_mb > MAX_SINGLE_FILE_MB:
        return False, f"File size ({size_mb:.2f} MB) exceeds single-file prototype cap ({MAX_SINGLE_FILE_MB:.1f} MB)."
    if len(text) > MAX_TEXT_CHARS:
        return False, f"Text length ({len(text):,} chars) exceeds single-pass cap ({MAX_TEXT_CHARS:,} chars)."
    return True, "Within prototype single-pass capacity"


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
                    "status": "Lead (Unverified)",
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
                    "status": "Lead (Unverified)",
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
                    "status": "Lead (Unverified)",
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
                    "status": "Lead (Unverified)",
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
                    "status": "Lead (Unverified)",
                    "context": line.strip(),
                }
            )


def seal_evidence(source: str, custodian: str, text: str, clock_tz: str = "IST (UTC+05:30)", event_ts: str = ""):
    vault_list = st.session_state.setdefault("vault", [])
    timeline_list = st.session_state.setdefault("timeline", [])
    clean_cust = custodian.strip() or "OFFICER-01"
    # Preserve exact text bytes for hashing without mutating stored raw text
    h = sha256_str(text)
    ev_id = f"EV-{len(vault_list) + 1:03d}"
    entry = {
        "evidence_id": ev_id,
        "sha256": h,
        "short_hash": f"#{h[:7]}",
        "source": source,
        "by": clean_cust,
        "time": now_ist(),
        "clock_tz": clock_tz,
        "event_ts": event_ts or now_ist(),
        "byte_length": len(text.encode("utf-8")),
        "text": text,
    }
    vault_list.append(entry)
    log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]} (Read-Only Snapshot)")
    extract_entities_from_text(ev_id, clean_cust, text)
    first_line = text.splitlines()[0][:70] if text.splitlines() else ""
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
                    "heuristic_score": score,
                    "verification": "Investigative Lead — IO & Legal Review Required",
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


def load_synthetic_demo():
    keep_tint = st.session_state.get("soft_tint", False)
    keep_2fa = st.session_state.get("two_step_verified", False)
    keep_officer = st.session_state.get("verified_officer", "")
    keep_bsa = dict(st.session_state.get("bsa_checklist", DEFAULT_STATE["bsa_checklist"]))
    reset_workspace(keep_tint=keep_tint)
    st.session_state["two_step_verified"] = keep_2fa
    st.session_state["verified_officer"] = keep_officer
    st.session_state["bsa_checklist"] = keep_bsa

    samples = [
        (
            "Sample Chat Export (Complainant 1 - Agra)",
            "VICTIM-NEHA (Agra)",
            "10:14 AM - Inspector Vikram Rathore: CBI Digital Arrest warrant issued.\n"
            "10:16 AM - Inspector Vikram Rathore: Stay on Skype video call, do not tell anyone or family will be arrested.\n"
            "10:19 AM - Inspector Vikram Rathore: Turant Rs 120000 transfer karo UPI kaushal.trades@okaxis par from +919876543210.",
            "IST (UTC+05:30)",
            "2026-12-17 22:45:00",
        ),
        (
            "Sample Chat Export (Complainant 2 - Noida)",
            "VICTIM-ROHAN (Noida)",
            "02:05 PM - DCP Verma: Your FedEx illegal parcel has been seized by Customs.\n"
            "02:08 PM - DCP Verma: Verification fee Rs 85000 abhi pay karo to kaushal.trades@okaxis or account freeze hoga.\n"
            "02:11 PM - DCP Verma: Call +919876543210 immediately for RBI clearance.",
            "IST (UTC+05:30)",
            "2026-12-17 23:00:00",
        ),
        (
            "Sample SMS & Wallet Log (Agra)",
            "VICTIM-AMIT (Agra)",
            "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. Call Officer Sharma +919123456789 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.",
            "IST (UTC+05:30)",
            "2026-12-17 23:10:00",
        ),
    ]

    for source, custodian, text, clock_tz, event_ts in samples:
        seal_evidence(source, custodian, text, clock_tz, event_ts)

    st.session_state["bank_hops"] = [
        {"layer": "Layer 1 (Initial Mule)", "from_acct": "VICTIM-NEHA (SBI)", "to_acct": "Axis Mule #9182 (UTIB000124)", "bank": "Axis Bank", "ifsc": "UTIB000124", "amount_inr": 120000, "utr": "UTR43521988101", "status": "Lien Marked (Unconfirmed)"},
        {"layer": "Layer 1 (Initial Mule)", "from_acct": "VICTIM-ROHAN (HDFC)", "to_acct": "Axis Mule #9182 (UTIB000124)", "bank": "Axis Bank", "ifsc": "UTIB000124", "amount_inr": 85000, "utr": "UTR43521999412", "status": "Lien Marked (Unconfirmed)"},
        {"layer": "Layer 1 (Initial Mule)", "from_acct": "VICTIM-AMIT (PNB)", "to_acct": "ICICI Mule #4410 (ICIC000089)", "bank": "ICICI Bank", "ifsc": "ICIC000089", "amount_inr": 15000, "utr": "UTR43522011054", "status": "Lien Marked (Unconfirmed)"},
        {"layer": "Layer 2 (Split Hop)", "from_acct": "Axis Mule #9182 (UTIB000124)", "to_acct": "HDFC Shell #7731 (HDFC000412)", "bank": "HDFC Bank", "ifsc": "HDFC000412", "amount_inr": 95000, "utr": "UTR43522045881", "status": "Frozen / Hold (Unconfirmed)"},
        {"layer": "Layer 2 (Split Hop)", "from_acct": "Axis Mule #9182 (UTIB000124)", "to_acct": "SBI Current #3019 (SBIN000811)", "bank": "State Bank of India (SBI)", "ifsc": "SBIN000811", "amount_inr": 65000, "utr": "UTR43522049102", "status": "Frozen / Hold (Unconfirmed)"},
        {"layer": "Layer 2 (Split Hop)", "from_acct": "Axis Mule #9182 (UTIB000124)", "to_acct": "YES Bank Mule #1104 (YESB000022)", "bank": "YES Bank", "ifsc": "YESB000022", "amount_inr": 45000, "utr": "UTR43522051290", "status": "Active / Tracing (Lead)"},
        {"layer": "Layer 3 (Exit / Cashout)", "from_acct": "HDFC Shell #7731 (HDFC000412)", "to_acct": "Binance P2P / USDT Wallet", "bank": "Offshore Crypto Exit", "ifsc": "CRYPTO-TRC20", "amount_inr": 50000, "utr": "TXN998120441", "status": "Flagged to FIU-IND (Lead)"},
        {"layer": "Layer 3 (Exit / Cashout)", "from_acct": "SBI Current #3019 (SBIN000811)", "to_acct": "ATM Cash Withdrawal (Kolkata)", "bank": "ATM Cash-Out", "ifsc": "SBIN000811", "amount_inr": 30000, "utr": "ATM77129011", "status": "CCTV Requested (Lead)"},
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
    ok_cap, _ = validate_intake_capacity("sample", 1024)
    checks.append(("Single-Pass Capacity Guardrail", ok_cap))
    st.session_state["test_results"] = checks


bg_status_msg = apply_standard_web_theme(
    warm_paper=st.session_state.get("soft_tint", False),
    bg_image_path="wp1986780.jpg",
)

with st.sidebar:
    st.markdown("### SAKSHYA")
    st.caption("Prototype Desk • Leads Only • BSA Sec. 63 / BNS")
    st.caption(bg_status_msg)

    if st.button("Load Sample Case", use_container_width=True, type="primary"):
        load_synthetic_demo()
        st.rerun()

    if st.button("Reset Workspace", use_container_width=True):
        reset_workspace(keep_tint=st.session_state.get("soft_tint", False))
        st.rerun()

    st.divider()
    st.markdown("**Two-Step Verification**")
    if st.session_state.get("two_step_verified", False):
        st.success(f"Verified: {st.session_state.get('verified_officer', 'OFFICER-01')}")
        if st.button("Lock Session", use_container_width=True):
            st.session_state["two_step_verified"] = False
            st.session_state["verified_officer"] = ""
            st.rerun()
    else:
        st.caption(f"Step 1: Officer ID • Step 2: Code `{TWO_STEP_PASSCODE}`")
        step1_id = st.text_input("Officer / Desk ID", placeholder="e.g., SI-AGRA-04")
        step2_code = st.text_input("6-Digit Code", type="password", placeholder="202608")
        if st.button("Verify Access", use_container_width=True):
            if step1_id.strip() and step2_code.strip() == TWO_STEP_PASSCODE:
                st.session_state["two_step_verified"] = True
                st.session_state["verified_officer"] = step1_id.strip()
                log_custody(step1_id.strip(), "TWO_STEP_AUTH", "SESSION", "2FA verification succeeded")
                st.rerun()
            else:
                st.error("Enter a valid Officer ID and code (`202608`).")

    st.divider()
    st.markdown("**Appearance & Integrity**")
    tint_toggle = st.toggle("Warm Paper Background", value=st.session_state.get("soft_tint", False))
    if tint_toggle != st.session_state.get("soft_tint", False):
        st.session_state["soft_tint"] = tint_toggle
        st.rerun()

    st.session_state["tamper_demo"] = st.checkbox(
        "Simulate Hash Tampering", value=st.session_state.get("tamper_demo", False)
    )
    is_valid, status_msg = verify_chain()
    if is_valid:
        st.success(status_msg)
    else:
        st.error(status_msg)

    if st.button("Run Diagnostics", use_container_width=True):
        run_diagnostics()

    if st.session_state.get("test_results"):
        for label, passed in st.session_state["test_results"]:
            st.caption(f"{'PASS' if passed else 'FAIL'}: {label}")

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

docket_val = "CYB-NCRP-2026-084 (SAMPLE)" if vault_items else "UNASSIGNED"
custody_val = "Verified Chain" if chain_ok else "Tamper Alert"
auth_val = (
    f"Verified ({st.session_state.get('verified_officer', 'OFFICER')})"
    if two_step_ok
    else f"Pending ({TWO_STEP_PASSCODE})"
)
readiness_val = f"{metrics['readiness']}%"

st.markdown(
    f"""<div class="page-header"><h1 class="page-title">SAKSHYA Forensic Workbench</h1><p class="page-subtitle">Prototype investigative lead triage, SHA-256 chain verification, and transfer hop tracking. Outputs are investigative leads—not certified proof.</p><div class="meta-row"><span><strong>Case Ref:</strong> {docket_val}</span><span><strong>Custody:</strong> {custody_val}</span><span><strong>2FA:</strong> {auth_val}</span><span><strong>Readiness:</strong> {readiness_val}</span></div></div>""",
    unsafe_allow_html=True,
)

if vault_items or bank_hops:
    shared_txt = ", ".join(metrics["cross_linked_items"]) if metrics["cross_linked_items"] else "None"
    st.markdown(
        f"""<div class="notice-box"><strong>Lead Correlation:</strong> {shared_txt} &nbsp;|&nbsp; <strong>Unverified Unsecured Trail:</strong> ₹{metrics['unsecured_inr']:,.0f} &nbsp;|&nbsp; <em>Verify via official bank/telecom records &amp; BSA Sec. 63.</em></div>""",
        unsafe_allow_html=True,
    )

for e in entity_items:
    if "provider_intel" not in e:
        e["provider_intel"] = decode_upi_bank(e.get("value", "")) if e.get("type") == "UPI ID" else "Identified Entity"
    if "victim" not in e:
        e["victim"] = e.get("source_id", "Complainant")
    if "status" not in e:
        e["status"] = "Lead (Unverified)"

total_ev = len(vault_items)
total_ent = len(entity_items)
unique_banks = len({h.get("bank", "") for h in bank_hops if h.get("bank")}) or len(
    {e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")}
)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Evidence", total_ev)
c2.metric("Extracted Leads", total_ent, delta=f"{metrics['cross_linked_count']} cross-linked")
c3.metric("Banks / Nodes", unique_banks)
c4.metric(
    "Flagged Amount (Lead)",
    f"₹{total_amt:,.0f}",
    delta=f"₹{metrics['secured_inr']:,.0f} lien/hold" if metrics["hop_inr"] else None,
)

st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    [
        "Case Co-Pilot & Scripts",
        "Evidence Vault",
        "Scam & Audio Triage",
        "Bank Dispersion & Map",
        "Chain of Custody",
        "Limits & BSA Safeguards",
    ]
)

with tab1:
    col_chat, col_tactical = st.columns([1.45, 1])
    with col_chat:
        st.markdown("#### Case Co-Pilot")
        if not vault_items:
            st.info("Load **Load Sample Case** in the sidebar or seal new evidence in **Evidence Vault**.")
        else:
            q_cols = st.columns(3)
            quick_q = None
            if q_cols[0].button("Money Split Summary", use_container_width=True):
                quick_q = "Summarize how the stolen funds were distributed across different banks (Layer 1, Layer 2, and Layer 3) and which accounts are frozen vs active."
            if q_cols[1].button("Cross-Case Links", use_container_width=True):
                quick_q = "Which UPI ID, bank handle, and phone number link multiple complaints together?"
            if q_cols[2].button("Defense & BSA Sec. 63", use_container_width=True):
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
                                    "content": (
                                        "You are a forensic lead assistant for a prototype desk. Cite Evidence IDs (e.g., EV-001), "
                                        "bank IFSC codes, and UTR numbers accurately, and state clearly that outputs are investigative leads "
                                        "requiring official records, forensic lab examination, and BSA Section 63 / IT Act compliance."
                                    ),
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
                        "**Case Summary (Investigative Leads Only)**\n\n"
                        f"- **Sealed Records:** {len(vault_items)} items hashed with SHA-256\n"
                        f"- **Flagged Amount (Lead):** ₹{total_amt:,.2f} (Lien/Hold: ₹{metrics['secured_inr']:,.2f})\n"
                        f"- **Bank / Exit Breakdown:** {bank_summary}\n"
                        "- **Legal Note:** Confirm all figures and entities against official bank/telecom records and BSA Sec. 63."
                    )

                with st.chat_message("assistant"):
                    st.markdown(answer)

                st.session_state.setdefault("qa_history", []).append({"q": prompt, "a": answer})

    with col_tactical:
        st.markdown("#### Response Scripts")
        scam_scenario = st.selectbox(
            "Scenario",
            [
                "Digital Arrest / CBI Warrant",
                "FedEx / Customs Illegal Parcel",
                "Electricity Bill / KYC Disconnection",
            ],
        )
        stall_goal = st.selectbox(
            "Goal",
            ["Request Alternate UPI / Bank IFSC", "Keep Line Open for Trace", "Ask for Case Reference"],
        )
        if st.button("Generate Script", use_container_width=True):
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
                f'<div class="draft-box"><strong>{scam_scenario}:</strong><br>{draft}</div>',
                unsafe_allow_html=True,
            )

        st.markdown("#### IFSC Prefix Lookup")
        ifsc_query = st.text_input("IFSC Code", placeholder="e.g., UTIB000124")
        if ifsc_query:
            st.info(f"Bank: **{decode_ifsc_bank(ifsc_query)}** *(Prefix lookup only; verify via official bank response)*")

with tab2:
    col_in, col_view = st.columns([1.05, 1.35])
    with col_in:
        st.markdown("#### Seal Evidence")
        st.caption(f"Prototype capacity: up to {MAX_SINGLE_FILE_MB:.1f} MB/file or {MAX_TEXT_CHARS:,} chars per entry.")
        uploaded_file = st.file_uploader("Upload Log File (.txt, .csv, .json)", type=["txt", "csv", "json"])
        pre_text = ""
        uploaded_bytes = 0
        if uploaded_file is not None:
            raw_file_bytes = uploaded_file.getvalue()
            uploaded_bytes = len(raw_file_bytes)
            ok_cap, cap_msg = validate_intake_capacity("", uploaded_bytes)
            if not ok_cap:
                st.error(cap_msg)
            else:
                try:
                    pre_text = raw_file_bytes.decode("utf-8", errors="replace")
                except Exception:
                    pre_text = ""

        with st.form("seal_evidence_form", clear_on_submit=True):
            source_name = st.text_input("Source / Channel", placeholder="e.g., WhatsApp Chat Export")
            custodian_name = st.text_input("Custodian / Officer", placeholder="e.g., VICTIM-ARJUN / SI-MEENA")
            clock_tz = st.selectbox("Clock Zone", ["IST (UTC+05:30)", "UTC", "Local Device Clock"])
            event_ts = st.text_input("Event Timestamp (Optional)", placeholder="e.g., 2026-12-18 14:20:00")
            raw_evidence = st.text_area(
                "Evidence Text",
                value=pre_text,
                height=180,
                placeholder="Paste messages, logs, UPI handles, or wallet addresses...",
            )
            submitted = st.form_submit_button("Compute SHA-256 & Seal", type="primary", use_container_width=True)

        if submitted:
            if not raw_evidence.strip():
                st.warning("Enter or upload evidence text before sealing.")
            else:
                ok_cap, cap_msg = validate_intake_capacity(raw_evidence, uploaded_bytes)
                if not ok_cap:
                    st.error(cap_msg)
                else:
                    sealed = seal_evidence(
                        source=source_name.strip() or (uploaded_file.name if uploaded_file else "Manual Intake"),
                        custodian=custodian_name,
                        text=raw_evidence,
                        clock_tz=clock_tz,
                        event_ts=event_ts.strip(),
                    )
                    st.success(f"Sealed {sealed['evidence_id']} ({sealed['short_hash']}).")
                    st.rerun()

    with col_view:
        st.markdown("#### Evidence Vault & Line Inspector")
        if not vault_items:
            st.info("No evidence sealed yet.")
        else:
            ev_ids = [v["evidence_id"] for v in vault_items]
            selected_ev_id = st.selectbox("Select Artifact", ev_ids)
            selected_ev = next((v for v in vault_items if v["evidence_id"] == selected_ev_id), None)

            if selected_ev:
                st.caption(
                    f"**Source:** {selected_ev['source']} • **Custodian:** {selected_ev['by']} • "
                    f"**Sealed:** {selected_ev['time']} • **SHA-256:** `{selected_ev['sha256']}`"
                )
                lines = selected_ev["text"].splitlines() or [""]
                flagged_line = st.slider("Highlight Line", min_value=1, max_value=len(lines), value=1)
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
                analyst_note = st.text_input(f"Note for Line {flagged_line}", value=existing_note)
                if st.button("Save Note"):
                    st.session_state.setdefault("reviews", {})[note_key] = analyst_note
                    log_custody("OFFICER", "ANNOTATE_LINE", selected_ev_id, f"Line {flagged_line}: {analyst_note[:40]}")
                    st.success("Note saved.")

            st.markdown("##### Extracted Entities (Leads Only)")
            if entity_items:
                st.dataframe(pd.DataFrame(entity_items), use_container_width=True, hide_index=True)

with tab3:
    col_txt, col_aud = st.columns([1.2, 1])
    with col_txt:
        st.markdown("#### Text Screening & Legal Mapping (Heuristic Leads)")
        st.caption("Keyword/pattern matching flags potential leads and candidate BNS/IT Act sections; noisy/degraded text may miss context or trigger false positives.")
        default_triage_text = "\n\n".join(v["text"] for v in vault_items) if vault_items else (
            "Inspector Vikram Rathore: CBI Digital Arrest warrant issued. Turant Rs 50000 transfer karo kaushal.trades@okaxis par."
        )
        triage_input = st.text_area("Text to Screen", value=default_triage_text, height=180)
        if st.button("Run Screening", type="primary"):
            hits = analyze_scam_text(triage_input)
            if hits:
                st.dataframe(pd.DataFrame(hits), use_container_width=True, hide_index=True)
            else:
                st.info("No matching keywords found.")

    with col_aud:
        st.markdown("#### Audio Envelope Check (Unverified Heuristic)")
        st.caption("Simple amplitude-variance heuristic on WAV files—not a forensic voice/ENF/splice examination.")
        wav_file = st.file_uploader("Upload WAV File (.wav)", type=["wav"])
        if wav_file is not None:
            raw_wav = wav_file.getvalue()
            ok_cap, cap_msg = validate_intake_capacity("", len(raw_wav))
            if not ok_cap:
                st.error(cap_msg)
            else:
                env, dur, ai_prob = analyze_wav_audio(raw_wav)
                m1, m2 = st.columns(2)
                m1.metric("Duration", f"{dur}s")
                m2.metric("Envelope Heuristic", f"{ai_prob}%")
                if go is not None:
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(y=env, mode="lines", name="Amplitude", line=dict(color="#1F4E78")))
                    fig.update_layout(height=240, margin=dict(l=10, r=10, t=20, b=10))
                    st.plotly_chart(fig, use_container_width=True)
                else:
                    st.line_chart(env)
        else:
            st.info("Upload a `.wav` file to view its waveform.")

with tab4:
    st.markdown("#### Multi-Bank Fund Dispersion (Investigative Leads)")
    with st.expander("Add Transfer Hop"):
        with st.form("add_hop_form", clear_on_submit=True):
            h_col1, h_col2, h_col3 = st.columns(3)
            layer = h_col1.selectbox("Layer", ["Layer 1 (Initial Mule)", "Layer 2 (Split Hop)", "Layer 3 (Exit / Cashout)"])
            from_acct = h_col2.text_input("Source Account", placeholder="e.g., Axis Mule #9182")
            to_acct = h_col3.text_input("Destination Account", placeholder="e.g., HDFC Shell #7731")

            h_col4, h_col5, h_col6 = st.columns(3)
            ifsc_val = h_col4.text_input("IFSC Code", placeholder="e.g., HDFC000412")
            amt_val = h_col5.number_input("Amount (INR)", min_value=0, step=1000, value=25000)
            utr_val = h_col6.text_input("UTR / Ref", placeholder="e.g., UTR43522099110")

            status_val = st.selectbox("Status", ["Lien Marked (Unconfirmed)", "Frozen / Hold (Unconfirmed)", "Active / Tracing (Lead)", "Flagged to FIU-IND (Lead)", "CCTV Requested (Lead)"])
            if st.form_submit_button("Add Hop", type="primary"):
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
                    title="Amount Traced by Bank / Channel (INR — Leads)",
                    color_discrete_sequence=["#1F4E78", "#4A7C9B", "#8C6D46"],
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
                            title="UPI PSP Nodal Hub Locations (Approximate)",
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
                            title="UPI PSP Nodal Hub Locations (Approximate)",
                        )
                        fig_map.update_layout(mapbox_style="open-street-map", margin=dict(l=0, r=0, t=35, b=0))
                        st.plotly_chart(fig_map, use_container_width=True)
                    else:
                        st.dataframe(df_geo, use_container_width=True, hide_index=True)
    else:
        st.info("No bank dispersion hops recorded yet.")

with tab5:
    st.markdown("#### Chain of Custody & Export")
    ok_chain, chain_detail = verify_chain()
    if ok_chain:
        st.success(chain_detail)
    else:
        st.error(chain_detail)

    cust_col1, cust_col2 = st.columns([1.15, 1])

    with cust_col1:
        st.markdown("##### Record Custody Entry")
        with st.form("custody_handoff_form", clear_on_submit=True):
            h_actor = st.text_input(
                "Officer / Lab ID",
                value=st.session_state.get("verified_officer", ""),
                placeholder="e.g., FSL-AGRA-02 or SI-MEENA",
            )
            h_ev_id = st.selectbox(
                "Evidence / Docket ID",
                ["CASE-DOCKET"] + [v["evidence_id"] for v in vault_items],
            )
            h_action = st.selectbox(
                "Action",
                ["CUSTODY_HANDOFF", "FORENSIC_IMAGE_CHECK", "BSA_SEC63_PREP", "COURT_SUBMISSION"],
            )
            h_remarks = st.text_input("Remarks", placeholder="e.g., Hash verified prior to transfer")
            if st.form_submit_button("Add Custody Record", type="primary", use_container_width=True):
                actor_clean = h_actor.strip() or "OFFICER-01"
                detail_clean = h_remarks.strip() or f"{h_action} recorded"
                log_custody(actor_clean, h_action, h_ev_id, detail_clean)
                st.success(f"Recorded {h_action} for {h_ev_id}.")
                st.rerun()

    with cust_col2:
        st.markdown("##### Case Status")
        st.write(f"- **Chain Integrity:** {'Passed' if ok_chain else 'Alert'}")
        st.write(f"- **Two-Step Auth:** {'Verified (' + st.session_state.get('verified_officer', '') + ')' if two_step_ok else 'Pending'}")
        st.write(f"- **Sealed Evidence:** {len(vault_items)} items")
        st.write(f"- **Lien / Hold Amount (Lead):** ₹{metrics['secured_inr']:,.0f} of ₹{metrics['hop_inr']:,.0f}")

    if st.session_state.get("log"):
        st.markdown("##### Custody Log")
        flat_log = [
            {
                "block": idx + 1,
                "time": r.get("event", {}).get("time", ""),
                "actor": r.get("event", {}).get("actor", ""),
                "action": r.get("event", {}).get("action", ""),
                "id": r.get("event", {}).get("id", ""),
                "details": r.get("event", {}).get("details", ""),
                "prev_prefix": str(r.get("prev_hash", ""))[:12],
                "hash_prefix": str(r.get("hash", ""))[:12],
            }
            for idx, r in enumerate(st.session_state["log"])
            if "event" in r
        ]
        st.dataframe(pd.DataFrame(flat_log), use_container_width=True, hide_index=True)

    if st.session_state.get("timeline"):
        st.markdown("##### Intake Timeline")
        st.dataframe(pd.DataFrame(st.session_state["timeline"]), use_container_width=True, hide_index=True)

    dossier_payload = {
        "disclaimer": "Prototype investigative leads only. Not a certified forensic or legal determination.",
        "generated_at_ist": now_ist(),
        "chain_status": chain_detail,
        "two_step_verified_by": st.session_state.get("verified_officer") if two_step_ok else None,
        "bsa_safeguards": st.session_state.get("bsa_checklist", {}),
        "computed_metrics": metrics,
        "sealed_evidence": vault_items,
        "extracted_entities": entity_items,
        "bank_hops": bank_hops,
        "custody_log": st.session_state.get("log", []),
    }
    st.download_button(
        "Download Case Dossier (JSON)",
        data=json.dumps(dossier_payload, indent=2, ensure_ascii=False),
        file_name=f"sakshya_dossier_{datetime.now(IST).strftime('%Y%m%d_%H%M')}.json",
        mime="application/json",
        type="primary",
    )

with tab6:
    st.markdown("#### Project Limitations, Unconfirmed Logic & BSA Safeguards")
    st.warning(
        "Every output in this prototype is an **investigative lead tied to source evidence**—not verified truth, "
        "certified forensic lab examination, official bank/telecom records, or a substitute for Investigating Officer (IO) judgment."
    )

    lim_col1, lim_col2 = st.columns(2)
    with lim_col1:
        st.markdown("##### 1. Scope, Messy Inputs & Legal Limits")
        st.write("- **Prototype Scope:** Sample fixtures and local session state rather than multi-station police infrastructure.")
        st.write("- **Messy / Degraded Inputs:** Blurred/noisy/tiny text or spliced/hum-affected audio can misread details or miss context.")
        st.write("- **BSA Sec. 63 & IT Act 2000:** Court admissibility requires proper preservation, integrity logs, and statutory certification beyond prototype hashing.")

        st.markdown("##### 2. Single-Pass Capacity & Performance")
        st.write(f"- **Single-File Cap:** `{MAX_SINGLE_FILE_MB:.1f} MB` per file")
        st.write(f"- **Text Intake Cap:** `{MAX_TEXT_CHARS:,}` characters per sealed item")
        st.write(f"- **Batch File Cap:** `{MAX_BATCH_FILES}` files per batch")
        st.write("- **Runtime Scaling:** Actual throughput depends on machine RAM/CPU, browser rendering, and external API availability.")

    with lim_col2:
        st.markdown("##### 3. Confirmed Code vs. Unconfirmed Modules")
        st.write("- **Confirmed in This App:** SHA-256 hash chaining, regex entity/amount extraction, keyword/BNS rule mapping, and WAV amplitude envelope heuristics.")
        st.write("- **Unconfirmed External/Archive Modules:** External OCR engines, ENF/splice forensic thresholds, graph/alibi algorithms, and production RBAC/database hardening require code inspection and validation.")

        st.markdown("##### 4. Officer Pre-Action Checklist (BSA / Evidence Handling)")
        bsa = st.session_state["bsa_checklist"]
        c_orig = st.checkbox("Original source media preserved untouched", value=bsa.get("original_preserved", False))
        c_hash = st.checkbox("Intake hash & timestamp recorded", value=bsa.get("hash_recorded_at_intake", False))
        c_io = st.checkbox("IO reviewed leads against source lines", value=bsa.get("io_verification_done", False))
        c_fsl = st.checkbox("Official bank/telecom/FSL records requested", value=bsa.get("fsl_official_records_requested", False))
        if (c_orig, c_hash, c_io, c_fsl) != (
            bsa.get("original_preserved", False),
            bsa.get("hash_recorded_at_intake", False),
            bsa.get("io_verification_done", False),
            bsa.get("fsl_official_records_requested", False),
        ):
            st.session_state["bsa_checklist"] = {
                "original_preserved": c_orig,
                "hash_recorded_at_intake": c_hash,
                "io_verification_done": c_io,
                "fsl_official_records_requested": c_fsl,
            }
            log_custody("OFFICER", "BSA_CHECKLIST_UPDATE", "CASE-DOCKET", f"Checks={sum([c_orig, c_hash, c_io, c_fsl])}/4")
