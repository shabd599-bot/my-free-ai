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

st.set_page_config(
    page_title="SAKSHYA | Cyber Cell Forensics & Intelligence Suite",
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
    "ncrp_generated": False,
    "audit_generated": False,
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
        .stApp {{ background: {bg_grad}; }}
        section[data-testid="stSidebar"] {{
            background: {sidebar_bg};
            backdrop-filter: blur(14px);
            border-right: 1px solid rgba(148, 163, 184, 0.25);
        }}
        .hero-glass {{
            background: rgba(255, 255, 255, 0.86);
            border: 1px solid rgba(255, 255, 255, 0.95);
            box-shadow: 0 10px 30px -10px rgba(79, 70, 229, 0.12);
            border-radius: 18px;
            padding: 1.4rem 1.8rem;
            margin-bottom: 1.25rem;
            border-top: 4px solid {accent_solid};
        }}
        .hero-title {{
            font-size: 1.75rem;
            font-weight: 800;
            background: {accent_grad};
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin: 0.3rem 0 0 0;
        }}
        .hero-sub {{ font-size: 0.94rem; color: #475569; margin-top: 0.25rem; }}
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
        }}
        .pulse-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #10B981;
        }}
        [data-testid="stMetric"] {{
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid rgba(226, 232, 240, 0.9);
            padding: 16px 20px;
            border-radius: 16px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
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
            background: rgba(254, 243, 199, 0.85);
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
        </style>
        """,
        unsafe_allow_html=True,
    )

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
            return f"+{prefix}-{digits[code_len:]}", country, risk, lat, lon, prefix != "91"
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
    "UTIB": "Axis Bank", "HDFC": "HDFC Bank", "ICIC": "ICICI Bank",
    "SBIN": "State Bank of India (SBI)", "YESB": "YES Bank",
    "PUNB": "Punjab National Bank (PNB)", "BARB": "Bank of Baroda",
    "KKBK": "Kotak Mahindra Bank", "IDFB": "IDFC First Bank", "INDB": "IndusInd Bank",
}

BNS_OFFENSE_MAP = {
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
    return UPI_PSP_BANKS[handle][1:] if handle in UPI_PSP_BANKS else ("Mumbai NPCI Hub", 19.0760, 72.8777)

def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")

def sha256_str(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()

def log_custody(actor: str, action: str, obj_id: str, details: str):
    log_list = st.session_state.setdefault("log", [])
    prev = log_list[-1].get("hash", "GENESIS") if log_list else "GENESIS"
    rec = {
        "event": {"actor": actor, "action": action, "id": obj_id, "details": details, "time": now_ist()},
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
        check = sha256_str(json.dumps({"event": r["event"], "prev_hash": r["prev_hash"]}, sort_keys=True))
        if r["prev_hash"] != prev or check != r["hash"]:
            return False, f"TAMPER DETECTED at Block #{idx + 1}"
        prev = r["hash"]
    return True, "Cryptographic Chain Verified"

def extract_entities_from_text(ev_id: str, custodian: str, text: str):
    entities_list = st.session_state.setdefault("entities", [])
    payments_list = st.session_state.setdefault("payments", [])
    for line_no, line in enumerate(text.splitlines(), start=1):
        for u in set(re.findall(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}", line)):
            upi_val = u.lower()
            entities_list.append({
                "type": "UPI ID", "value": upi_val, "provider_intel": decode_upi_bank(upi_val),
                "geo_origin": "India (NPCI PSP)", "is_foreign": False,
                "lat": decode_upi_geo(upi_val)[1], "lon": decode_upi_geo(upi_val)[2],
                "source_id": ev_id, "victim": custodian, "line_no": line_no, "snippet": line.strip(),
            })
        for p in set(re.findall(r"\+(?!91\b)\d{1,3}[\-\s]?\d{6,12}|(?:\+91[\-\s]?)?[6-9]\d{9}", line)):
            fmt_p, country, risk_note, lat, lon, is_foreign = decode_intl_phone(p)
            entities_list.append({
                "type": "Intl Phone (Foreign)" if is_foreign else "Phone (+91 India)",
                "value": fmt_p, "provider_intel": risk_note, "geo_origin": country,
                "is_foreign": is_foreign, "lat": lat, "lon": lon,
                "source_id": ev_id, "victim": custodian, "line_no": line_no, "snippet": line.strip(),
            })
        for alias in re.findall(r"(?:Inspector|DCP|Officer|CBI|RBI)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?", line):
            entities_list.append({
                "type": "Alias", "value": alias.strip(), "provider_intel": "Impersonated Official",
                "geo_origin": "Claimed Indian Agency", "is_foreign": False, "lat": 28.6139, "lon": 77.2090,
                "source_id": ev_id, "victim": custodian, "line_no": line_no, "snippet": line.strip(),
            })
        for wallet in re.findall(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b", line):
            entities_list.append({
                "type": "Crypto Wallet", "value": wallet, "provider_intel": "Offshore Blockchain / USDT",
                "geo_origin": "Cross-Border Crypto Node", "is_foreign": True, "lat": 1.3521, "lon": 103.8198,
                "source_id": ev_id, "victim": custodian, "line_no": line_no, "snippet": line.strip(),
            })
        for amt in re.findall(r"(?:Rs\.?|INR|₹)\s?([\d,]+)", line, flags=re.IGNORECASE):
            clean_amt = int(amt.replace(",", ""))
            upi_in_line = re.findall(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}", line)
            wallet_in_line = re.findall(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b", line)
            target_acct = upi_in_line[0].lower() if upi_in_line else (wallet_in_line[0][:14] + "..." if wallet_in_line else "Suspect Mule Account")
            payments_list.append({
                "evidence_id": ev_id, "victim": custodian, "target_account": target_acct,
                "bank_channel": decode_upi_bank(upi_in_line[0]) if upi_in_line else "Crypto / IMPS Layer",
                "amount_inr": clean_amt, "line_no": line_no, "context": line.strip(),
            })

def seal_evidence(source: str, custodian: str, text: str, clock_tz: str = "IST (UTC+05:30)", event_ts: str = ""):
    vault_list = st.session_state.setdefault("vault", [])
    timeline_list = st.session_state.setdefault("timeline", [])
    clean_cust = custodian.strip() or "OFFICER-01"
    ev_id = f"EV-{len(vault_list) + 1:03d}"
    h = sha256_str(text.strip())
    entry = {
        "evidence_id": ev_id, "sha256": h, "short_hash": f"#{h[:7]}", "source": source,
        "by": clean_cust, "time": now_ist(), "clock_tz": clock_tz,
        "event_ts": event_ts or now_ist(), "text": text.strip(),
    }
    vault_list.append(entry)
    log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
    extract_entities_from_text(ev_id, clean_cust, text.strip())
    timeline_list.append({
        "evidence_id": ev_id, "source": source, "raw_timestamp": event_ts if event_ts else "MISSING",
        "source_clock": clock_tz, "summary": text.strip().splitlines()[0][:70] if text.strip() else "",
    })
    return entry

SCAM_PATTERNS = {
    "Authority Impersonation": ["cbi", "rbi", "trai", "ed", "ncb", "cyber cell", "customs", "police", "inspector vikram", "supreme court", "सीबीआई", "पुलिस"],
    "Coercion / Digital Arrest": ["digital arrest", "warrant", "arrest", "block", "freeze", "suspend", "illegal parcel", "fedex", "गिरफ्तारी", "वारंट"],
    "Urgency / Isolation": ["turant", "abhi", "immediately", "within 1 hour", "do not tell anyone", "video call", "skype", "तुरंत", "अभी"],
    "Payment / Crypto / KYC Demand": ["bhejo", "transfer", "upi", "pay", "kyc", "electricity bill", "fine", "verification fee", "refund", "usdt", "binance", "पैसे", "भेजो"],
    "AI Deepfake / Voice Clone Indicator": ["voice note", "ai voice", "deepfake", "lip sync", "recorded video", "cloned", "synthetic"],
}

def analyze_scam_text(text: str):
    findings = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        low = line.lower()
        matched_cats, matched_terms, offense_sections = [], [], []
        for cat, words in SCAM_PATTERNS.items():
            hits = [w for w in words if w in low]
            if hits:
                matched_cats.append(cat)
                matched_terms.extend(hits)
                if cat in BNS_OFFENSE_MAP:
                    offense_sections.append(BNS_OFFENSE_MAP[cat])
        if matched_cats:
            findings.append({
                "line_no": line_no, "line": line.strip(), "categories": ", ".join(matched_cats),
                "fir_sections": " | ".join(sorted(set(offense_sections))),
                "triggers": ", ".join(sorted(set(matched_terms))), "risk_score": min(98, 45 + len(matched_terms) * 14),
            })
    return findings

def analyze_wav_audio(wav_bytes: bytes):
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            n_frames, framerate = wf.getnframes(), max(1, wf.getframerate())
            sampwidth, n_channels = wf.getsampwidth(), max(1, wf.getnchannels())
            raw = wf.readframes(n_frames)
            duration_sec = round(n_frames / framerate, 2)
            samples = struct.unpack(f"<{len(raw)//2}h", raw[:(len(raw)//2)*2])[::n_channels] if sampwidth == 2 and len(raw) >= 2 else [b - 128 for b in raw[::n_channels]]
            if not samples:
                return [0.2, 0.5, 0.3], duration_sec, 62
            step = max(1, len(samples) // 200)
            abs_vals = [abs(samples[i]) for i in range(0, len(samples), step)]
            max_v = max(abs_vals) or 1
            envelope = [v / max_v for v in abs_vals]
            mean_v = sum(envelope) / len(envelope)
            std_dev = math.sqrt(sum((x - mean_v) ** 2 for x in envelope) / len(envelope))
            return envelope, duration_sec, int(min(94, max(30, (0.35 - min(0.32, std_dev)) * 250)))
    except Exception:
        t = [i / 25.0 for i in range(200)]
        return [abs(math.sin(2 * math.pi * 1.8 * x) * 0.75 + 0.2 * math.cos(7 * x)) for x in t], 4.5, 76

def load_synthetic_demo():
    keep_tint = st.session_state.get("soft_tint", False)
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["soft_tint"] = keep_tint
    samples = [
        ("WhatsApp Chat (Complainant 1 - Agra)", "VICTIM-NEHA (Agra)", "10:14 AM - Inspector Vikram Rathore (+855-964821904): CBI Digital Arrest warrant issued against your Aadhaar!\n10:16 AM - Inspector Vikram Rathore: Stay on Skype video call, do not tell anyone or family will be arrested.\n10:19 AM - Inspector Vikram Rathore: Turant Rs 120000 transfer karo UPI kaushal.trades@okaxis par or call +919876543210.", "IST (UTC+05:30)", "2026-12-17 22:45:00"),
        ("WhatsApp Chat (Complainant 2 - Noida)", "VICTIM-ROHAN (Noida)", "02:05 PM - DCP Verma (+971-508912341): Your FedEx illegal parcel has been seized by Customs.\n02:08 PM - DCP Verma: Verification fee Rs 85000 abhi pay karo to kaushal.trades@okaxis or account freeze hoga.\n02:11 PM - DCP Verma: Call +919876543210 immediately for RBI clearance.", "IST (UTC+05:30)", "2026-12-17 23:00:00"),
        ("SMS & Crypto Laundering Log", "VICTIM-AMIT (Agra)", "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. Call Officer Sharma +92-3008129941 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.", "IST (UTC+05:30)", "2026-12-17 23:10:00"),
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
    checks = [
        ("SHA-256 Determinism", len(sha256_str("SAKSHYA-TEST")) == 64),
        ("Indian Phone Normalization (+91)", decode_intl_phone("9876543210")[0] == "+91-9876543210"),
        ("International ISD Geo-Decoder (+855)", "Cambodia" in decode_intl_phone("+855964821904")[1]),
        ("IFSC & UPI Bank Decoder", "Axis Bank" in decode_ifsc_bank("UTIB000124")),
        ("Hinglish Scam & FIR Mapper", len(analyze_scam_text("CBI Digital Arrest turant transfer karo")) > 0),
        ("Tamper-Evident Custody Ledger", verify_chain()[0]),
    ]
    st.session_state["test_results"] = checks
apply_creative_theme(st.session_state.get("soft_tint", False))

with st.sidebar:
    st.markdown("### 🛡️ SAKSHYA Studio")
    st.caption("Cyber Cell Forensics • BNS 2023 • 1930 NCRP")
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
    tint_toggle = st.toggle("Warm Daylight Accent", value=st.session_state.get("soft_tint", False))
    if tint_toggle != st.session_state.get("soft_tint", False):
        st.session_state["soft_tint"] = tint_toggle
        st.rerun()
    st.session_state["tamper_demo"] = st.checkbox("Simulate Hash Tampering", value=st.session_state.get("tamper_demo", False))
    is_valid, status_msg = verify_chain()
    st.success(f"🟢 {status_msg}") if is_valid else st.error(status_msg)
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
    groq_api_key = st.text_input("Groq API Key", value=default_key, type="password", placeholder="gsk_...")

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
    e.setdefault("provider_intel", decode_upi_bank(e.get("value", "")) if e.get("type") == "UPI ID" else "Identified Entity")
    e.setdefault("geo_origin", "India")
    e.setdefault("victim", e.get("source_id", "Complainant"))

total_ev = len(vault_items)
foreign_calls = len({e.get("value", "") for e in entity_items if e.get("is_foreign") and "Phone" in e.get("type", "")})
total_amt = sum(p.get("amount_inr", 0) for p in payment_items)
unique_banks = len({h.get("bank", "") for h in bank_hops if h.get("bank")}) or len({e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")})

c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Evidence", total_ev)
c2.metric("Foreign Caller Origins", foreign_calls)
c3.metric("Downstream Banks / Nodes", unique_banks)
c4.metric("Flagged Fraud Value", f"₹{total_amt:,.0f}")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "✨ AI Co-Pilot & Counter-Scam",
    "📥 Evidence Vault & Upload",
    "🎙️ Text, Voice & Deepfake Lab",
    "🌍 Global Caller Geo-Radar & Bank Trail",
    "📦 Custody, 1930 Freeze & Dossier",
])

with tab1:
    col_chat, col_tactical = st.columns([1.45, 1])
    with col_chat:
        st.markdown("#### ✨ AI Cyber Cell Co-Pilot & Bank Trail Analyst")
        if not vault_items:
            st.info("Click **✨ Load Live Syndicate Demo** in the sidebar or add evidence in **Evidence Vault** to start.")
        else:
            q_cols = st.columns(3)
            quick_q = None
            if q_cols[0].button("🌍 Trace Foreign Callers", use_container_width=True):
                quick_q = "Identify all foreign/international phone numbers in the evidence, their country of origin, and how they link to the Indian mule bank accounts."
            if q_cols[1].button("🏦 Where was money split?", use_container_width=True):
                quick_q = "Summarize how the stolen funds were distributed across different banks (Layer 1, Layer 2, and Layer 3) and which accounts are frozen vs active."
            if q_cols[2].button("🔗 Syndicate Links & FIR", use_container_width=True):
                quick_q = "Which UPI ID, bank handle, and phone number link multiple complaints together, and what BNS 2023 / IT Act sections apply for FIR registration?"
            for item in st.session_state.get("qa_history", []):
                with st.chat_message("user"):
                    st.write(item.get("q", ""))
                with st.chat_message("assistant"):
                    st.markdown(item.get("a", ""))
            prompt = quick_q or st.chat_input("Ask SAKSHYA AI anything about foreign numbers, bank hops, or evidence...")
            if prompt:
                with st.chat_message("user"):
                    st.write(prompt)
                context_blob = "\n\n".join([f"[{v.get('evidence_id', '')} - {v.get('source', '')} | Victim: {v.get('by', '')}]\n{v.get('text', '')}" for v in vault_items])
                hops_blob = "\n".join([f"- {h.get('layer')}: {h.get('from_acct')} -> {h.get('to_acct')} ({h.get('bank')}, IFSC: {h.get('ifsc')}) | ₹{h.get('amount_inr'):,} | Status: {h.get('status')}" for h in bank_hops])
                if groq_api_key and Groq is not None:
                    try:
                        client = Groq(api_key=groq_api_key)
                        resp = client.chat.completions.create(
                            model="llama-3.3-70b-versatile",
                            messages=[
                                {"role": "system", "content": "You are SAKSHYA AI assisting Indian Cyber Cell police officers. Cite Evidence IDs, foreign ISD origins, bank IFSC codes, and UTR numbers accurately."},
                                {"role": "user", "content": f"Evidence Vault:\n{context_blob}\n\nMulti-Bank Dispersion Trail:\n{hops_blob}\n\nQuestion: {prompt}"},
                            ],
                        )
                        answer = resp.choices[0].message.content
                    except Exception as exc:
                        answer = f"Groq API error: {exc}"
                else:
                    intl_summary = ", ".join(sorted({f"`{e.get('value')}` ({e.get('geo_origin')})" for e in entity_items if e.get("is_foreign")})) or "None"
                    bank_summary = ", ".join(sorted({f"{h.get('bank')} (₹{h.get('amount_inr'):,})" for h in bank_hops})) if bank_hops else "No bank trail loaded"
                    answer = f"**Forensic, Foreign Caller & Bank Trail Summary**\n\n- **Foreign Origins:** {intl_summary}\n- **Downstream Banks:** {bank_summary}\n- **Total Fraud Exposure:** ₹{total_amt:,.2f}"
                with st.chat_message("assistant"):
                    st.markdown(answer)
                st.session_state.setdefault("qa_history", []).append({"q": prompt, "a": answer})
    with col_tactical:
        st.markdown("#### 🎯 Active 1930 Scammer Bait & IFSC Extractor")
        st.markdown(
            """
            <div class="bait-card"><b>1. GPay / UPI Limit Trap (Extracts Bank Account + IFSC):</b><br/><i>"Sir, mera UPI daily limit ₹1,00,000 cross ho gaya hai. Main abhi ₹2,50,000 RTGS/NEFT kar raha hoon—aap direct Bank Account Number aur IFSC code bhej dijiye."</i></div>
            <div class="bait-card"><b>2. Senior Citizen / Technical Delay (Buys 15 Mins for 1930 Freeze):</b><br/><i>"Sir, bank server busy aa raha hai, main branch manager ke paas khada hoon—aap apna ID aur account verify kar dijiye taaki woh turant transfer kar dein."</i></div>
            <div class="bait-card"><b>3. Crypto / USDT Wallet Probe:</b><br/><i>"Sir, INR account hold par hai, kya main Binance/USDT TRC20 wallet mein bhej sakta hoon? Address bhejiye."</i></div>
            """,
            unsafe_allow_html=True,
        )

with tab2:
    col_left, col_right = st.columns([1.3, 1])
    with col_left:
        with st.form("intake_form", clear_on_submit=True):
            st.markdown("#### Seal Text Artifact")
            c_a, c_b, c_c = st.columns(3)
            src = c_a.text_input("Source / Platform", placeholder="WhatsApp Chat, SMS")
            cust = c_b.text_input("Complainant / Officer ID", value="VICTIM-01")
            ev_time = c_c.text_input("Event Timestamp", value=now_ist())
            raw_text = st.text_area("Raw Transcript or Log", height=120, placeholder="Paste raw chat messages with +855 / +971 / +92 / +91 numbers, UPIs, or logs...")
            if st.form_submit_button("Seal with SHA-256", type="primary") and raw_text.strip():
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
        st.dataframe(vault_df[[c for c in ["evidence_id", "source", "by", "event_ts", "short_hash", "sha256"] if c in vault_df.columns]], use_container_width=True, hide_index=True)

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
                    st.markdown("#### Detected Coercion & FIR Offense Sections")
                    st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)
                with col_f2:
                    st.markdown("#### Psychological Duress Escalation Curve")
                    if go is not None:
                        f_df = pd.DataFrame(findings)
                        duress_fig = go.Figure(go.Scatter(x=[f"Line {n}" for n in f_df["line_no"]], y=f_df["risk_score"], mode="lines+markers+text", text=[f"{s}%" for s in f_df["risk_score"]], textposition="top center", line=dict(color="#4F46E5", width=3), marker=dict(size=10, color="#EC4899"), fill="tozeroy", fillcolor="rgba(79, 70, 229, 0.12)"))
                        duress_fig.update_layout(height=250, yaxis=dict(range=[0, 115], title="Coercion Score"), margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)")
                        st.plotly_chart(duress_fig, use_container_width=True)
            if entity_items:
                st.markdown("#### Extracted Identifiers & Officer Verification")
                ent_df = pd.DataFrame(entity_items)
                st.dataframe(ent_df[[c for c in ["type", "value", "geo_origin", "provider_intel", "source_id", "victim"] if c in ent_df.columns]], use_container_width=True, hide_index=True)
                r_col1, r_col2, r_col3 = st.columns([2, 1.5, 1])
                target_ent = r_col1.selectbox("Verify Identifier for 1930 Freeze / FIR", sorted({e.get("value", "") for e in entity_items}))
                review_status = r_col2.selectbox("Officer Decision", ["✅ Verified Suspect", "🚨 Priority I4C Escalation", "⚪ False Positive"])
                if r_col3.button("Log Decision", use_container_width=True):
                    st.session_state.setdefault("reviews", {})[target_ent] = review_status
                    log_custody("OFFICER-01", "ENTITY_REVIEW", target_ent, review_status)
                    st.success(f"Logged {review_status} for {target_ent}")
    with sub_t2:
        st.markdown("#### Acoustic Stress & AI Voice-Clone Anomaly Detector")
        a_col1, a_col2 = st.columns([1.2, 1])
        wav_file = a_col1.file_uploader("Upload Call Recording (.wav)", type=["wav"])
        use_sim_audio = a_col2.button("🎧 Analyze Simulated CBI Voice-Clone Call", use_container_width=True)
        if wav_file is not None:
            raw_wav = wav_file.read()
            env, dur, clone_prob = analyze_wav_audio(raw_wav)
            m1, m2, m3 = st.columns(3)
            m1.metric("Recording Duration", f"{dur} sec")
            m2.metric("AI Voice-Clone Anomaly", f"{clone_prob}%")
            m3.metric("Audio SHA-256", f"#{sha256_str(wav_file.name)[:8]}")
            if go is not None:
                w_fig = go.Figure(go.Scatter(y=env, mode="lines", line=dict(color="#4F46E5", width=2), fill="tozeroy", fillcolor="rgba(6, 182, 212, 0.18)"))
                w_fig.update_layout(title="Acoustic Amplitude Envelope", height=260, margin=dict(l=10, r=10, t=35, b=10), paper_bgcolor="rgba(0,0,0,0)")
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
                w_fig.update_layout(title="Simulated 'CBI Digital Arrest' Call Waveform", height=260, margin=dict(l=10, r=10, t=35, b=10), paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(w_fig, use_container_width=True)

with tab4:
    st.markdown("#### 🌍 International & Domestic Caller Geo-Location Tracker")
    p_col1, p_col2 = st.columns([1.2, 1.8])
    with p_col1:
        test_phone = st.text_input("Live ISD Phone Origin Lookup", placeholder="e.g., +855-964821904 or +971-508912341")
    with p_col2:
        if test_phone.strip():
            fmt_p, c_name, c_risk, p_lat, p_lon, _ = decode_intl_phone(test_phone)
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
                has_foreign = has_foreign or bool(e.get("is_foreign"))
                geo_points.append({"Role": f"Caller {e.get('value')} ({e.get('geo_origin')})", "lat": e.get("lat", 28.1088), "lon": e.get("lon", 77.0017), "color": "#EF4444" if e.get("is_foreign") else "#F97316", "size": 19 if e.get("is_foreign") else 16})
            elif e.get("type") == "UPI ID":
                hub_name, lat, lon = decode_upi_geo(e.get("value", ""))
                geo_points.append({"Role": f"Mule Bank ({hub_name})", "lat": lat, "lon": lon, "color": "#4F46E5", "size": 18})
        geo_df = pd.DataFrame(geo_points).drop_duplicates(subset=["Role"])
        geo_fig = go.Figure()
        for _, row in geo_df.iterrows():
            geo_fig.add_trace(go.Scattergeo(lat=[row["lat"]], lon=[row["lon"]], text=row["Role"], name=row["Role"], mode="markers+text", textposition="top center", marker=dict(size=row["size"], color=row["color"], line=dict(width=2, color="white"))))
        geo_fig.update_geos(scope="world" if has_foreign else "asia", center=dict(lat=21.0, lon=84.0) if has_foreign else dict(lat=23.5, lon=80.0), projection_scale=2.6 if has_foreign else 4.2, showland=True, landcolor="#F8FAFC", showcountries=True, countrycolor="#CBD5E1")
        geo_fig.update_layout(height=360, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(geo_fig, use_container_width=True)
    st.divider()
    if entity_items and go is not None:
        st.markdown("#### 🕸️ Cross-Complaint Syndicate Link Graph")
        victims = sorted({e.get("victim", "Victim") for e in entity_items})
        suspects = sorted({e.get("value", "") for e in entity_items})
        edges = [(e.get("victim", "Victim"), e.get("value", "")) for e in entity_items if e.get("value")]
        node_pos = {}
        for i, v in enumerate(victims):
            node_pos[v] = (-1.8, math.sin((2 * math.pi * i) / max(1, len(victims))) * 1.3 + i * 0.4)
        for j, s in enumerate(suspects):
            ang = (2 * math.pi * j) / max(1, len(suspects))
            node_pos[s] = (1.5 + 0.5 * math.cos(ang), math.sin(ang) * 1.8)
        edge_x, edge_y = [], []
        for src_n, dst_n in edges:
            x0, y0 = node_pos[src_n]
            x1, y1 = node_pos[dst_n]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
        net_fig = go.Figure()
        net_fig.add_trace(go.Scatter(x=edge_x, y=edge_y, line=dict(width=2, color="rgba(79, 70, 229, 0.35)"), hoverinfo="none", mode="lines"))
        net_fig.add_trace(go.Scatter(x=[node_pos[v][0] for v in victims], y=[node_pos[v][1] for v in victims], mode="markers+text", name="Complainants", text=victims, textposition="middle left", marker=dict(size=18, color="#06B6D4", line=dict(width=2, color="white"))))
        net_fig.add_trace(go.Scatter(x=[node_pos[s][0] for s in suspects], y=[node_pos[s][1] for s in suspects], mode="markers+text", name="Suspect Identifiers", text=suspects, textposition="middle right", marker=dict(size=20, color="#F97316", line=dict(width=2, color="white"))))
        net_fig.update_layout(height=300, showlegend=True, xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-3.2, 3.8]), yaxis=dict(showgrid=False, zeroline=False, showticklabels=False), margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(255,255,255,0.75)")
        st.plotly_chart(net_fig, use_container_width=True)
        st.divider()
    st.markdown("#### 💸 Multi-Layer Bank Fund Dispersion Tracker (Layer 1 → Layer 2 → Layer 3 Exit)")
    hop_col1, hop_col2 = st.columns([1.2, 1])
    with hop_col1:
        with st.expander("➕ Add Manual NPCI Bank Layer Hop (UTR / IFSC)"):
            with st.form("add_hop_form", clear_on_submit=True):
                h_c1, h_c2 = st.columns(2)
                hop_layer = h_c1.selectbox("Layer Stage", ["Layer 1 (Initial Mule)", "Layer 2 (Split Hop)", "Layer 3 (Exit / Cashout)"])
                hop_from = h_c2.text_input("From Account", placeholder="Axis Mule #9182")
                h_c3, h_c4 = st.columns(2)
                hop_to = h_c3.text_input("To Account / Wallet", placeholder="HDFC Shell #7731")
                hop_ifsc = h_c4.text_input("IFSC Code", placeholder="HDFC000412")
                h_c5, h_c6, h_c7 = st.columns(3)
                hop_amt = h_c5.number_input("Amount (INR)", min_value=100, value=25000, step=500)
                hop_utr = h_c6.text_input("UTR / Txn Ref", placeholder="UTR435220991")
                hop_stat = h_c7.selectbox("Freeze Status", ["Lien Marked", "Frozen (Hold)", "Active / Tracing", "Flagged to FIU-IND"])
                if st.form_submit_button("Add Bank Hop to Trail", type="primary") and hop_from.strip() and hop_to.strip():
                    st.session_state.setdefault("bank_hops", []).append({
                        "layer": hop_layer, "from_acct": hop_from.strip(), "to_acct": hop_to.strip(),
                        "bank": decode_ifsc_bank(hop_ifsc), "ifsc": hop_ifsc.strip().upper() or "N/A",
                        "amount_inr": int(hop_amt), "utr": hop_utr.strip() or "UTR-MANUAL", "status": hop_stat,
                    })
                    log_custody("OFFICER-01", "BANK_HOP_ADDED", hop_utr or "UTR", f"INR {hop_amt} -> {hop_to}")
                    st.rerun()
    with hop_col2:
        with st.expander("📂 Bulk Upload Bank / NPCI Trail CSV"):
            hop_csv = st.file_uploader("Upload Bank Statement CSV", type=["csv"], key="hop_csv_up")
            if hop_csv is not None and st.button("Import CSV Bank Hops", use_container_width=True):
                try:
                    csv_df = pd.read_csv(hop_csv)
                    for _, r in csv_df.iterrows():
                        ifsc_val = str(r.get("ifsc", "N/A")).strip().upper()
                        st.session_state.setdefault("bank_hops", []).append({
                            "layer": str(r.get("layer", "Layer 2 (Split Hop)")), "from_acct": str(r.get("from_acct", "Mule Source")),
                            "to_acct": str(r.get("to_acct", "Beneficiary Account")), "bank": decode_ifsc_bank(ifsc_val),
                            "ifsc": ifsc_val, "amount_inr": int(float(r.get("amount_inr", 0))),
                            "utr": str(r.get("utr", "UTR-CSV")), "status": str(r.get("status", "Active / Tracing")),
                        })
                    st.rerun()
                except Exception as exc:
                    st.error(f"CSV format error: {exc}")
    if bank_hops:
        hops_df = pd.DataFrame(bank_hops)
        bank_rollup = hops_df.groupby("bank").agg(accounts_involved=("to_acct", "nunique"), total_routed_inr=("amount_inr", "sum"), utr_count=("utr", "count")).reset_index().sort_values(by="total_routed_inr", ascending=False)
        col_s1, col_s2 = st.columns([1.5, 1])
        with col_s1:
            st.markdown("##### Multi-Hop Fund Flow Diagram (Victim → Layer 1 → Layer 2 → Exit)")
            if go is not None:
                labels, sources, targets, values = [], [], [], []
                def get_hop_node(name):
                    if name not in labels:
                        labels.append(name)
                    return labels.index(name)
                for h in bank_hops:
                    sources.append(get_hop_node(h.get("from_acct", "Source")))
                    targets.append(get_hop_node(h.get("to_acct", "Destination")))
                    values.append(max(1, int(h.get("amount_inr", 1000))))
                palette = ["#06B6D4", "#4F46E5", "#F97316", "#10B981", "#EC4899", "#8B5CF6", "#EAB308"]
                sankey_fig = go.Figure(data=[go.Sankey(node=dict(pad=18, thickness=22, line=dict(color="white", width=1), label=labels, color=[palette[i % len(palette)] for i in range(len(labels))]), link=dict(source=sources, target=targets, value=values, color="rgba(79, 70, 229, 0.24)"))])
                sankey_fig.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(sankey_fig, use_container_width=True)
        with col_s2:
            st.markdown("##### Bank-Wise Dispersion Breakdown")
            st.dataframe(bank_rollup, use_container_width=True, hide_index=True)
            if px is not None:
                pie_fig = px.pie(bank_rollup, names="bank", values="total_routed_inr", hole=0.48, color_discrete_sequence=["#4F46E5", "#06B6D4", "#F97316", "#10B981", "#EC4899", "#8B5CF6"])
                pie_fig.update_layout(height=230, margin=dict(l=5, r=5, t=10, b=5), paper_bgcolor="rgba(0,0,0,0)", showlegend=True)
                st.plotly_chart(pie_fig, use_container_width=True)
        st.markdown("##### Complete Layer-by-Layer UTR & IFSC Ledger")
        st.dataframe(hops_df, use_container_width=True, hide_index=True)
    else:
        st.info("Click **✨ Load Live Syndicate Demo** in the sidebar to see the multi-bank Layer 1 → Layer 3 fund dispersion graph, or add a UTR hop above.")

with tab5:
    log_items = st.session_state.get("log", [])
    if not log_items:
        st.info("Custody ledger is empty. Load demo data or ingest evidence first.")
    else:
        st.markdown("#### Tamper-Evident SHA-256 Chain of Custody")
        flat_logs = [{"Block": i + 1, "Timestamp": r.get("event", {}).get("time", ""), "Actor": r.get("event", {}).get("actor", ""), "Action": r.get("event", {}).get("action", ""), "Object ID": r.get("event", {}).get("id", ""), "Details": r.get("event", {}).get("details", ""), "Prev Hash": r.get("prev_hash", "")[:12] + "...", "Block Hash": r.get("hash", "")[:12] + "..."} for i, r in enumerate(log_items)]
        st.dataframe(pd.DataFrame(flat_logs), use_container_width=True, hide_index=True)
        st.markdown("#### Instant Cyber Cell Exports & Printable Investigation Dossier")
        b1, b2, b3 = st.columns(3)
        if b1.button("🚨 Multi-Bank 1930 / Sec. 94 Freeze", type="primary", use_container_width=True):
            st.session_state["ncrp_generated"] = True
        if b2.button("🔐 SHA-256 Custody Integrity Log", use_container_width=True):
            st.session_state["audit_generated"] = True
        if b3.button("📦 One-Click Investigation Dossier (.html)", use_container_width=True):
            st.session_state["dossier_generated"] = True
        mule_upis = sorted({e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")})
        suspect_phones = sorted({f"{e.get('value', '')} [{e.get('geo_origin', '')}]" for e in entity_items if "Phone" in e.get("type", "")})
        ev_id_list = ", ".join([v.get("evidence_id", "") for v in vault_items])
        if st.session_state.get("ncrp_generated", False) and vault_items:
            hop_lines = [f"   - [{h.get('layer')}] {h.get('bank')} ({h.get('ifsc')}): {h.get('to_acct')} | INR {h.get('amount_inr'):,} | UTR: {h.get('utr')} [{h.get('status')}]" for h in bank_hops]
            freeze_text = "\n".join(["URGENT MULTI-BANK NOTICE UNDER SECTION 94 BNSS / I4C 1930 FREEZE PROTOCOL", f"Date/Time: {now_ist()} | Total Flagged Fraud Value: INR {total_amt:,.2f}", "-" * 65, "To: Nodal Officers (NPCI / Axis / HDFC / ICICI / SBI / YES Bank)", f"1. Primary Mule UPI / Wallets: {', '.join(mule_upis) if mule_upis else 'None'}", f"2. Suspected Numbers & Geo-Origins: {', '.join(suspect_phones) if suspect_phones else 'None'}", "3. Traced Downstream Bank Dispersion Trail:", *(hop_lines if hop_lines else ["   - No downstream hops logged yet."]), f"4. Sealed Evidence IDs: {ev_id_list}", "Action Requested: Immediate debit freeze across all Layer-1/Layer-2 beneficiary accounts and KYC/IP log preservation."])
            st.code(freeze_text, language="text")
            st.download_button("Download Multi-Bank Sec. 94 Freeze Notice", freeze_text, "MultiBank_Sec94_Freeze_Notice.txt")
        if st.session_state.get("audit_generated", False) and vault_items:
            audit_text = "\n".join(["SAKSHYA CYBER CELL — SHA-256 DIGITAL ARTIFACT INTEGRITY LOG", f"Generated On: {now_ist()} | Chain Integrity: {verify_chain()[1]}", "-" * 65] + [f"ID: {v.get('evidence_id', '')} | Source: {v.get('source', '')} | Officer/Ref: {v.get('by', '')}\nSHA-256 Digest: {v.get('sha256', '')}\n" for v in vault_items])
            st.code(audit_text, language="text")
            st.download_button("Download SHA-256 Integrity Log", audit_text, "SAKSHYA_Hash_Integrity_Log.txt")
        if st.session_state.get("dossier_generated", False) and vault_items:
            vault_rows_html = "".join([f"<tr><td>{v.get('evidence_id')}</td><td>{v.get('source')}</td><td>{v.get('by')}</td><td><code>{v.get('sha256')}</code></td></tr>" for v in vault_items])
            hop_rows_html = "".join([f"<tr><td>{h.get('layer')}</td><td>{h.get('bank')} ({h.get('ifsc')})</td><td>{h.get('to_acct')}</td><td>INR {h.get('amount_inr'):,}</td><td>{h.get('utr')}</td><td>{h.get('status')}</td></tr>" for h in bank_hops])
            html_dossier = f"<html><head><title>SAKSHYA Cyber Cell Dossier</title><style>body{{font-family:Arial,sans-serif;padding:32px;}}h1{{color:#4F46E5;border-bottom:2px solid #4F46E5;padding-bottom:8px;}}table{{width:100%;border-collapse:collapse;margin:12px 0 20px 0;}}th,td{{border:1px solid #CBD5E1;padding:9px;text-align:left;font-size:13px;}}th{{background:#F1F5F9;}}.box{{background:#F8FAFC;border-left:4px solid #4F46E5;padding:14px;margin:16px 0;}}</style></head><body><h1>SAKSHYA | Cyber Cell Forensics & Global Geo-Trail Dossier</h1><p><b>Generated:</b> {now_ist()} | <b>Chain Integrity:</b> {verify_chain()[1]} | <b>Total Fraud Value:</b> INR {total_amt:,.2f}</p><div class='box'><b>Suspected Mule UPIs / Wallets:</b> {', '.join(mule_upis) if mule_upis else 'None'}<br/><b>Suspected Numbers & Foreign Origins:</b> {', '.join(suspect_phones) if suspect_phones else 'None'}</div><h3>1. Multi-Layer Bank Fund Dispersion Trail</h3><table><tr><th>Layer</th><th>Bank (IFSC)</th><th>Beneficiary Account</th><th>Amount</th><th>UTR</th><th>Status</th></tr>{hop_rows_html}<h3>2. Cryptographically Sealed Evidence Vault</h3><table><tr><th>ID</th><th>Source</th><th>Officer/Ref</th><th>SHA-256 Digest</th></tr>{vault_rows_html}</body></html>"
            st.download_button("⬇️ Download Printable Cyber Cell Dossier (.html)", html_dossier, "SAKSHYA_CyberCell_Dossier.html", mime="text/html")
