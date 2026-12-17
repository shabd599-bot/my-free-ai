import streamlit as st
import hashlib
import json
import re
import math
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone, timedelta
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

try:
    from groq import Groq
except ImportError:
    Groq = None

# ---------------------------------------------------------
# 1. PAGE CONFIG & UNIVERSAL THEME ENGINE
# ---------------------------------------------------------
st.set_page_config(
    page_title="SAKSHYA | Cyber Forensics & Digital Evidence Workbench",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))

# Initialize Session State
DEFAULT_STATE = {
    "vault": [],
    "log": [],
    "entities": [],
    "reviews": {},
    "payments": [],
    "timeline": [],
    "qa_history": [],
    "cert_generated": False,
    "tamper_demo": False,
    "dark_mode": False,
    "test_results": None,
}
for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = v


def apply_theme(dark: bool):
    if dark:
        bg = "#0B111E"
        card = "#111927"
        text = "#F8FAFC"
        subtext = "#94A3B8"
        border = "#1E293B"
        accent = "#38BDF8"
    else:
        bg = "#F8FAFC"
        card = "#FFFFFF"
        text = "#0F172A"
        subtext = "#475569"
        border = "#CBD5E1"
        accent = "#2563EB"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg};
            color: {text};
        }}
        .sakshya-header {{
            background: {card};
            border-left: 5px solid {accent};
            border-top: 1px solid {border};
            border-right: 1px solid {border};
            border-bottom: 1px solid {border};
            padding: 1.1rem 1.4rem;
            border-radius: 10px;
            margin-bottom: 1rem;
        }}
        .sakshya-title {{
            font-size: 1.65rem;
            font-weight: 800;
            color: {text};
            margin: 0;
        }}
        .sakshya-sub {{
            font-size: 0.9rem;
            color: {subtext};
            margin-top: 0.25rem;
        }}
        .pill-badge {{
            background: rgba(37, 99, 235, 0.12);
            color: {accent};
            border: 1px solid {accent};
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
        }}
        [data-testid="stMetric"] {{
            background-color: {card};
            border: 1px solid {border};
            padding: 12px 16px;
            border-radius: 8px;
        }}
        .source-line-box {{
            background-color: {card};
            border: 1px solid {border};
            padding: 12px;
            border-radius: 8px;
            font-family: monospace;
            font-size: 0.88rem;
            line-height: 1.6;
        }}
        .highlight-line {{
            background-color: rgba(245, 158, 11, 0.25);
            border-left: 3px solid #D97706;
            padding: 2px 6px;
            font-weight: 700;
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
# 3. MULTILINGUAL SCAM LEXICON (ENGLISH, HINGLISH, HINDI)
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
    "Payment / KYC Demand": [
        "bhejo", "transfer", "upi", "pay", "kyc", "electricity bill", "fine",
        "verification fee", "refund", "पैसे", "भेजो", "भुगतान",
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
# 4. SYNTHETIC DEMO CASE LOADER (PLAYBOOK STAGE 2)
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
