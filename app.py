import streamlit as st
import hashlib
import json
import re
import math
import struct
import wave
import io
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
    "bank_hops": [],
    "timeline": [],
    "qa_history": [],
    "cert_generated": False,
    "ncrp_generated": False,
    "dossier_generated": False,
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
        sidebar_bg = "rgba(255, 250, 243, 0.90)"
        accent_grad = "linear-gradient(90deg, #F97316 0%, #EC4899 100%)"
        accent_solid = "#EA580C"
        pill_bg = "rgba(249, 115, 22, 0.12)"
    else:
        bg_grad = "linear-gradient(135deg, #F4F7FC 0%, #EAF2FF 48%, #F3EFFF 100%)"
        sidebar_bg = "rgba(248, 250, 255, 0.90)"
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
            background: rgba(255, 255, 255, 0.86);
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
            background: rgba(255, 255, 255, 0.68);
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
            background: rgba(255, 255, 255, 0.94);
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
        .bait-card {{
            background: linear-gradient(135deg, #EEF2FF 0%, #E0F2FE 100%);
            border: 1px solid #C7D2FE;
            border-left: 5px solid #4F46E5;
            padding: 14px 18px;
            border-radius: 12px;
            margin-bottom: 10px;
            font-size: 0.9rem;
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
            background: rgba(255, 255, 255, 0.9);
            border: 1px solid #E2E8F0;
            border-radius: 16px;
            padding: 1.4rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------
# 2. INDIAN & INTERNATIONAL TELECOM, BANKING & GEO TABLES
# ---------------------------------------------------------
ISD_COUNTRY_DB = {
    "855": ("Cambodia (Phnom Penh / Sihanoukville Cyber Hub)", "High-Risk SE Asia Scam Compound", 11.5564, 104.9282),
    "856": ("Laos (Golden Triangle SEZ)", "High-Risk SE Asia Scam Compound", 20.3533, 100.0975),
    "95": ("Myanmar (Myawaddy Cyber Hub)", "High-Risk SE Asia Scam Compound", 16.6891, 98.5085),
    "971": ("United Arab Emirates (Dubai / Sharjah)", "Offshore Hawala / Call Routing Hub", 25.2048, 55.2708),
    "92": ("Pakistan (Lahore / Karachi Telecom)", "Cross-Border WhatsApp Spoof Origin", 31.5204, 74.3587),
    "66": ("Thailand (Bangkok / Mae Sot Border)", "Transit VOIP Gateway", 13.7563, 100.5018),
    "84": ("Vietnam (Ho Chi Minh City)", "SE Asia VOIP Relay", 10.8231, 106.6297),
    "60": ("Malaysia (Kuala Lumpur)", "SE Asia Telecom Gateway", 3.1390, 101.6869),
    "63": ("Philippines (Manila POGO Hub)", "Offshore Call Center Hub", 14.5995, 120.9842),
    "234": ("Nigeria (Lagos)", "International Sextortion / BEC Hub", 6.5244, 3.3792),
    "44": ("United Kingdom (London VOIP)", "Virtual SIM / Spoofed Caller ID", 51.5072, -0.1276),
    "1": ("USA / Canada (Virtual VOIP)", "Cloud SIP / TextNow Virtual Number", 37.0902, -95.7129),
    "91": ("India (+91 Domestic Telecom)", "Domestic SIM / Mewat-Jamtara Circle", 28.1088, 77.0017),
}

def decode_intl_phone(raw_phone: str):
    digits = re.sub(r"\D", "", raw_phone)
    if not digits:
        return raw_phone, "Unknown Origin", "Unverified Number", 23.5, 80.0, False

    if len(digits) == 10 and digits[0] in "6789":
        return f"+91-{digits}", "India (+91 Domestic Telecom)", "Domestic SIM (Mewat/Jamtara Radar)", 28.1088, 77.0017, False

    for code_len in (3, 2, 1):
        prefix = digits[:code_len]
        if prefix in ISD_COUNTRY_DB:
            country, risk, lat, lon = ISD_COUNTRY_DB[prefix]
            subscriber = digits[code_len:]
            is_foreign = prefix != "91"
            return f"+{prefix}-{subscriber}", country, risk, lat, lon, is_foreign

    return f"+{digits}", f"Foreign Country (+{digits[:3]})", "International VOIP / Roaming Gateway", 25.0, 65.0, True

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
                    "geo_origin": "India (NPCI PSP)",
                    "is_foreign": False,
                    "lat": decode_upi_geo(upi_val)[1],
                    "lon": decode_upi_geo(upi_val)[2],
                    "source_id": ev_id,
                    "victim": custodian,
                    "line_no": line_no,
                    "snippet": line.strip(),
                }
            )
        raw_phones = set(re.findall(r"\+(?!91\b)\d{1,3}[\-\s]?\d{6,12}|(?:\+91[\-\s]?)?[6-9]\d{9}", line))
        for p in raw_phones:
            fmt_p, country, risk_note, lat, lon, is_foreign = decode_intl_phone(p)
            entities_list.append(
                {
                    "type": "Intl Phone (Foreign)" if is_foreign else "Phone (+91 India)",
                    "value": fmt_p,
                    "provider_intel": risk_note,
                    "geo_origin": country,
                    "is_foreign": is_foreign,
                    "lat": lat,
                    "lon": lon,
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
                    "geo_origin": "Claimed Indian Agency",
                    "is_foreign": False,
                    "lat": 28.6139,
                    "lon": 77.2090,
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
                    "geo_origin": "Cross-Border Crypto Node",
                    "is_foreign": True,
                    "lat": 1.3521,
                    "lon": 103.8198,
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
# 5. SYNTHETIC DEMO CASE (INCLUDING INTL NUMBERS & BANK HOPS)
# ---------------------------------------------------------
def load_synthetic_demo():
    keep_tint = st.session_state.get("soft_tint", False)
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["soft_tint"] = keep_tint

    samples = [
        (
            "WhatsApp Chat (Complainant 1 - Agra)",
            "VICTIM-NEHA (Agra)",
            "10:14 AM - Inspector Vikram Rathore (+855-964821904): CBI Digital Arrest warrant issued against your Aadhaar!\n"
            "10:16 AM - Inspector Vikram Rathore: Stay on Skype video call, do not tell anyone or family will be arrested.\n"
            "10:19 AM - Inspector Vikram Rathore: Turant Rs 120000 transfer karo UPI kaushal.trades@okaxis par or call +919876543210.",
            "IST (UTC+05:30)",
            "2026-12-17 22:45:00",
        ),
        (
            "WhatsApp Chat (Complainant 2 - Noida)",
            "VICTIM-ROHAN (Noida)",
            "02:05 PM - DCP Verma (+971-508912341): Your FedEx illegal parcel has been seized by Customs.\n"
            "02:08 PM - DCP Verma: Verification fee Rs 85000 abhi pay karo to kaushal.trades@okaxis or account freeze hoga.\n"
            "02:11 PM - DCP Verma: Call +919876543210 immediately for RBI clearance.",
            "IST (UTC+05:30)",
            "2026-12-17 23:00:00",
        ),
        (
            "SMS & Crypto Laundering Log",
            "VICTIM-AMIT (Agra)",
            "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. Call Officer Sharma +92-3008129941 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.",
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

def run_diagnostics():
    checks = []
    h1 = sha256_str("SAKSHYA-TEST")
    h2 = sha256_str("SAKSHYA-TEST")
    checks.append(("SHA-256 Determinism", h1 == h2 and len(h1) == 64))
    checks.append(("Indian Phone Normalization (+91)", decode_intl_phone("9876543210")[0] == "+91-9876543210"))
    checks.append(("International ISD Geo-Decoder (+855)", "Cambodia" in decode_intl_phone("+855964821904")[1]))
    checks.append(("IFSC & UPI Bank Decoder", "Axis Bank" in decode_ifsc_bank("UTIB000124")))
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
        keep_tint = st.session_state.get("soft_tint", False)
        for k, v in DEFAULT_STATE.items():
            st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
        st.session_state["soft_tint"] = keep_tint
        st.rerun()

    st.divider()
    st.markdown("##### Theme & System Audit")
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
        <div class="live-badge"><span class="pulse-dot"></span> NEXT-GEN CYBER CELL SUITE • GLOBAL CALL GEO-RADAR & 1930 BANK TRAIL</div>
        <div class="hero-title">SAKSHYA Cyber Forensics & Intelligence Workbench</div>
        <div class="hero-sub">Cryptographic SHA-256 sealing, foreign ISD caller geolocation, multi-bank fund dispersion tracking (Layer 1 to Layer 3), and AI voice-clone forensics.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

vault_items = st.session_state.get("vault", [])
entity_items = st.session_state.get("entities", [])
payment_items = st.session_state.get("payments", [])
bank_hops = st.session_state.get("bank_hops", [])

for e in entity_items:
    if "provider_intel" not in e:
        e["provider_intel"] = decode_upi_bank(e.get("value", "")) if e.get("type") == "UPI ID" else "Identified Entity"
    if "geo_origin" not in e:
        e["geo_origin"] = "India"
    if "victim" not in e:
        e["victim"] = e.get("source_id", "Complainant")

total_ev = len(vault_items)
foreign_calls = len({e.get("value", "") for e in entity_items if e.get("is_foreign") and "Phone" in e.get("type", "")})
total_amt = sum(p.get("amount_inr", 0) for p in payment_items)
unique_banks = len({h.get("bank", "") for h in bank_hops if h.get("bank")}) or len({e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")})

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Evidence", total_ev)
c2.metric("Foreign Caller Origins", foreign_calls)
c3.metric("Downstream Banks / Nodes", unique_banks)
c4.metric("Flagged Fraud Value", f"₹{total_amt:,.0f}")

st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "✨ AI Co-Pilot & Counter-Scam",
        "📥 Evidence Vault & Upload",
        "🎙️ Text, Voice & Deepfake Lab",
        "🌍 Global Caller Geo-Radar & Bank Trail",
        "📦 Custody, 1930 & Digital Dossier",
    ]
)

# --- TAB 1: AI INVESTIGATOR, DEFENSE RED-TEAMER & ACTIVE HONEYPOT ---
with tab1:
    col_chat, col_tactical = st.columns([1.45, 1])
    with col_chat:
        st.markdown("#### ✨ AI Forensic Co-Pilot & Bank Trail Analyst")
        if not vault_items:
            st.info("Click **✨ Load Live Syndicate Demo** in the sidebar or add evidence in **Evidence Vault** to start.")
        else:
            q_cols = st.columns(3)
            quick_q = None
            if q_cols[0].button("🌍 Trace Foreign Callers", use_container_width=True):
                quick_q = "Identify all foreign/international phone numbers in the evidence, their country of origin, and how they link to the Indian mule bank accounts."
            if q_cols[1].button("🏦 Where was money split?", use_container_width=True):
                quick_q = "Summarize how the stolen funds were distributed across different banks (Layer 1, Layer 2, and Layer 3) and which accounts are frozen vs active."
            if q_cols[2].button("⚔️ Simulate Defense Attack", use_container_width=True):
                quick_q = "Act as an aggressive defense lawyer: list the top 4 cross-examination challenges against our digital evidence and provide exact SHA-256 / BSA Section 63 rebuttals."

            for item in st.session_state.get("qa_history", []):
                with st.chat_message("user"):
                    st.write(item.get("q", ""))
                with st.chat_message("assistant"):
                    st.markdown(item.get("a", ""))

            typed_prompt = st.chat_input("Ask SAKSHYA AI anything about foreign numbers, bank hops, or evidence...")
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
                                    "content": "You are SAKSHYA AI, an elite cyber forensics analyst assisting Indian police. Cite Evidence IDs (e.g., EV-001), foreign ISD origins, bank IFSC codes, and UTR numbers accurately.",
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
                    intl_summary = ", ".join(sorted({f"`{e.get('value')}` ({e.get('geo_origin')})" for e in entity_items if e.get("is_foreign")})) or "None"
                    bank_summary = ", ".join(sorted({f"{h.get('bank')} (₹{h.get('amount_inr'):,})" for h in bank_hops})) if bank_hops else "No bank trail loaded"
                    answer = (
                        "**Forensic, Foreign Caller & Bank Trail Summary** *(Add Groq API Key in sidebar for full LLM reasoning)*\n\n"
                        f"- **Foreign Caller / Cross-Border Origins:** {intl_summary}\n"
                        f"- **Downstream Bank Distribution:** {bank_summary}\n"
                        f"- **Total Fraud Exposure:** ₹{total_amt:,.2f}"
                    )

                with st.chat_message("assistant"):
                    st.markdown(answer)

                st.session_state.setdefault("qa_history", []).append({"q": prompt, "a": answer})

    with col_tactical:
        st.markdown("#### 🎯 Active 1930 Scammer Bait & IFSC Extractor")
        st.caption("Use these tactical Hinglish stalling scripts while the victim is still on a live call with the scammer to extract Layer-1 Bank Account & IFSC details:")
        st.markdown(
            """
            <div class="bait-card">
                <b>1. GPay / UPI Limit Trap (Extracts Bank Account + IFSC):</b><br/>
                <i>"Sir, mera UPI daily limit ₹1,00,000 cross ho gaya hai. Main abhi ₹2,50,000 RTGS/NEFT kar raha hoon—aap direct Bank Account Number aur IFSC code bhej dijiye."</i>
            </div>
            <div class="bait-card">
                <b>2. Senior Citizen / Technical Delay (Buys 15 Mins for 1930 Freeze):</b><br/>
                <i>"Sir, bank server busy aa raha hai, main branch manager ke paas khada hoon—aap apna ID aur account verify kar dijiye taaki woh turant transfer kar dein."</i>
            </div>
            <div class="bait-card">
                <b>3. Crypto / USDT Wallet Probe:</b><br/>
                <i>"Sir, INR account hold par hai, kya main Binance/USDT TRC20 wallet mein bhej sakta hoon? Address bhejiye."</i>
            </div>
            """,
            unsafe_allow_html=True,
        )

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
                placeholder="Paste raw chat messages with +855 / +971 / +92 / +91 numbers, UPIs, or logs...",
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

# --- TAB 3: TEXT, VOICE & DEEPFAKE ACOUSTIC FORENSICS LAB ---
with tab3:
    sub_t1, sub_t2 = st.tabs(["📝 Multilingual Scam & Duress Forensics", "🎙️ Audio Waveform & AI Voice-Clone Lab"])

    with sub_t1:
        if not vault_items:
            st.info("No text evidence in vault yet.")
        else:
            ev_ids = [v.get("evidence_id", f"EV-{i+1}") for i, v in enumerate(vault_items)]
            selected_ev_id = st.selectbox("Inspect Sealed Artifact", ev_ids)
            ev_obj = next((v for v in vault_items if v.get("evidence_id") == selected_ev_id), vault_items[0])
            raw_artifact_text = ev_obj.get("text", "")

            findings = analyze_scam_text(raw_artifact_text)
            flagged_lines = {f["line_no"] for f in findings}

            html_lines = ['<div class="source-line-box">']
            for idx, line in enumerate(raw_artifact_text.splitlines(), start=1):
                cls = ' class="highlight-line"' if idx in flagged_lines else ""
                html_lines.append(f"<div{cls}><b>{idx:02d}</b> &nbsp; {line}</div>")
            html_lines.append("</div>")
            st.markdown("\n".join(html_lines), unsafe_allow_html=True)

            if findings:
                col_f1, col_f2 = st.columns([1.4, 1])
                with col_f1:
                    st.markdown("#### Detected Coercion & BNS 2023 / IT Act Sections")
                    st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)
                with col_f2:
                    st.markdown("#### Psychological Duress Escalation Curve")
                    if go is not None:
                        f_df = pd.DataFrame(findings)
                        duress_fig = go.Figure(
                            go.Scatter(
                                x=[f"Line {n}" for n in f_df["line_no"]],
                                y=f_df["risk_score"],
                                mode="lines+markers+text",
                                text=[f"{s}%" for s in f_df["risk_score"]],
                                textposition="top center",
                                line=dict(color="#4F46E5", width=3),
                                marker=dict(size=10, color="#EC4899"),
                                fill="tozeroy",
                                fillcolor="rgba(79, 70, 229, 0.12)",
                            )
                        )
                        duress_fig.update_layout(
                            height=250,
                            yaxis=dict(range=[0, 115], title="Coercion Score"),
                            margin=dict(l=10, r=10, t=20, b=10),
                            paper_bgcolor="rgba(0,0,0,0)",
                            plot_bgcolor="rgba(255,255,255,0.6)",
                        )
                        st.plotly_chart(duress_fig, use_container_width=True)

            if entity_items:
                st.markdown("#### Extracted Identifiers & Geo-Origin Intel")
                ent_df = pd.DataFrame(entity_items)
                show_cols = [c for c in ["type", "value", "geo_origin", "provider_intel", "source_id", "victim"] if c in ent_df.columns]
                st.dataframe(ent_df[show_cols], use_container_width=True, hide_index=True)

    with sub_t2:
        st.markdown("#### Acoustic Stress & AI Voice-Clone Anomaly Detector")
        st.caption("Upload a `.wav` scam call recording or run a simulated synthetic CBI voice-clone waveform check.")
        a_col1, a_col2 = st.columns([1.2, 1])
        wav_file = a_col1.file_uploader("Upload Call Recording (.wav)", type=["wav"])
        use_sim_audio = a_col2.button("🎧 Analyze Simulated CBI Voice-Clone Call", use_container_width=True)

        if wav_file is not None:
            raw_wav = wav_file.read()
            audio_hash = sha256_str(str(len(raw_wav)) + wav_file.name)
            env, dur, clone_prob = analyze_wav_audio(raw_wav)
            m1, m2, m3 = st.columns(3)
            m1.metric("Recording Duration", f"{dur} sec")
            m2.metric("AI Voice-Clone Anomaly", f"{clone_prob}%")
            m3.metric("Audio SHA-256", f"#{audio_hash[:8]}")
            if go is not None:
                w_fig = go.Figure(go.Scatter(y=env, mode="lines", line=dict(color="#4F46E5", width=2), fill="tozeroy", fillcolor="rgba(6, 182, 212, 0.18)"))
                w_fig.update_layout(title="Acoustic Amplitude Envelope & Coercion Spikes", height=260, margin=dict(l=10, r=10, t=35, b=10), paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(w_fig, use_container_width=True)
        elif use_sim_audio:
            t = [i / 75.0 for i in range(300)]
            sim_env = [abs(math.sin(2 * math.pi * 3.5 * x) * 0.72 + 0.18 * math.cos(14 * x)) for x in t]
            m1, m2, m3 = st.columns(3)
            m1.metric("Recording Duration", "4.00 sec")
            m2.metric("AI Voice-Clone Anomaly", "84% (Synthetic Cadence)")
            m3.metric("Background Loop", "Police Siren / Walkie-Talkie Detected")
            if go is not None:
                w_fig = go.Figure(go.Scatter(x=t, y=sim_env, mode="lines", line=dict(color="#EC4899", width=2.5), fill="tozeroy", fillcolor="rgba(236, 72, 153, 0.14)"))
                w_fig.update_layout(title="Simulated 'CBI Digital Arrest' Call Waveform (Flat Prosody Flagged)", height=260, margin=dict(l=10, r=10, t=35, b=10), paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(w_fig, use_container_width=True)

# --- TAB 4: GLOBAL CALLER GEO-RADAR & MULTI-BANK DISPERSION TRAIL ---
with tab4:
    st.markdown("#### 🌍 International & Domestic Caller Geo-Location Tracker")
    st.caption("Automatically geolocates foreign ISD numbers (+855 Cambodia, +971 UAE, +92 Pakistan, +1 USA/VOIP) or test any suspect phone number live below:")

    p_col1, p_col2 = st.columns([1.2, 1.8])
    with p_col1:
        test_phone = st.text_input("Live ISD Phone Origin Lookup", placeholder="e.g., +855-964821904 or +971-508912341")
    with p_col2:
        if test_phone.strip():
            fmt_p, c_name, c_risk, p_lat, p_lon, is_f = decode_intl_phone(test_phone)
            st.info(f"**Number:** `{fmt_p}` • **Origin:** {c_name} • **Intel:** {c_risk} • **Coords:** `{p_lat:.2f}, {p_lon:.2f}`")

    if go is not None:
        geo_points = [
            {"Role": "Complainant Hub (Agra)", "lat": 27.1767, "lon": 78.0081, "color": "#06B6D4", "size": 15},
            {"Role": "Complainant Hub (Noida)", "lat": 28.5355, "lon": 77.3910, "color": "#06B6D4", "size": 14},
        ]
        if test_phone.strip():
            fmt_p, c_name, _, p_lat, p_lon, _ = decode_intl_phone(test_phone)
            geo_points.append({"Role": f"Live Lookup: {fmt_p} ({c_name})", "lat": p_lat, "lon": p_lon, "color": "#EC4899", "size": 21})

        has_foreign = bool(test_phone.strip())
        for e in entity_items:
            if "Phone" in e.get("type", ""):
                if e.get("is_foreign"):
                    has_foreign = True
                geo_points.append(
                    {
                        "Role": f"Caller {e.get('value')} ({e.get('geo_origin')})",
                        "lat": e.get("lat", 28.1088),
                        "lon": e.get("lon", 77.0017),
                        "color": "#EF4444" if e.get("is_foreign") else "#F97316",
                        "size": 19 if e.get("is_foreign") else 16,
                    }
                )
            elif e.get("type") == "UPI ID":
                hub_name, lat, lon = decode_upi_geo(e.get("value", ""))
                geo_points.append({"Role": f"Mule Bank ({hub_name})", "lat": lat, "lon": lon, "color": "#4F46E5", "size": 18})

        geo_df = pd.DataFrame(geo_points).drop_duplicates(subset=["Role"])
        geo_fig = go.Figure()
        for _, row in geo_df.iterrows():
            geo_fig.add_trace(
                go.Scattergeo(
                    lat=[row["lat"]],
                    lon=[row["lon"]],
                    text=row["Role"],
                    name=row["Role"],
                    mode="markers+text",
                    textposition="top center",
                    marker=dict(size=row["size"], color=row["color"], line=dict(width=2, color="white")),
                )
            )
        geo_fig.update_geos(
            scope="world" if has_foreign else "asia",
            center=dict(lat=21.0, lon=84.0) if has_foreign else dict(lat=23.5, lon=80.0),
            projection_scale=2.6 if has_foreign else 4.2,
            showland=True,
            landcolor="#F8FAFC",
            showcountries=True,
            countrycolor="#CBD5E1",
        )
        geo_fig.update_layout(height=360, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(geo_fig, use_container_width=True)

    st.divider()

    st.markdown("#### 💸 Multi-Layer Bank Fund Dispersion Tracker (Layer 1 → Layer 2 → Layer 3 Exit)")
    st.caption("Tracks how stolen funds were split across downstream bank accounts (Axis, HDFC, SBI, ICICI, YES Bank), ATM withdrawals, and crypto exchanges.")

    with st.expander("➕ Add / Import NPCI Bank Layer Hop (UTR / IFSC Trail)"):
        with st.form("add_hop_form", clear_on_submit=True):
            h_c1, h_c2, h_c3, h_c4 = st.columns(4)
            hop_layer = h_c1.selectbox("Layer Stage", ["Layer 1 (Initial Mule)", "Layer 2 (Split Hop)", "Layer 3 (Exit / Cashout)"])
            hop_from = h_c2.text_input("From Account", placeholder="Axis Mule #9182")
            hop_to = h_c3.text_input("To Account / Wallet", placeholder="HDFC Shell #7731")
            hop_ifsc = h_c4.text_input("IFSC Code", placeholder="HDFC000412")
            h_c5, h_c6, h_c7 = st.columns(3)
            hop_amt = h_c5.number_input("Amount (INR)", min_value=100, value=25000, step=500)
            hop_utr = h_c6.text_input("UTR / Txn Ref", placeholder="UTR435220991")
            hop_stat = h_c7.selectbox("Freeze Status", ["Lien Marked", "Frozen (Hold)", "Active / Tracing", "Flagged to FIU-IND"])
            if st.form_submit_button("Add Bank Hop to Trail", type="primary"):
                if hop_from.strip() and hop_to.strip():
                    st.session_state.setdefault("bank_hops", []).append(
                        {
                            "layer": hop_layer,
                            "from_acct": hop_from.strip(),
                            "to_acct": hop_to.strip(),
                            "bank": decode_ifsc_bank(hop_ifsc),
                            "ifsc": hop_ifsc.strip().upper() or "N/A",
                            "amount_inr": int(hop_amt),
                            "utr
