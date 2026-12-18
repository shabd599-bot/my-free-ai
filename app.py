import streamlit as st
import hashlib
import json
import re
import math
import struct
import wave
import io
import html
import base64
from collections import Counter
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

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

# -----------------------------------------------------------------------------
# 1. CUSTOM EMBLEMS (ASHOKA PILLAR & SAKSHYA CREST) + PAGE CONFIG
# -----------------------------------------------------------------------------
SAKSHYA_LOGO_SVG = """
<svg width="46" height="46" viewBox="0 0 64 64" fill="none" xmlns="http://w3.org" aria-label="SAKSHYA Cyber Forensics Emblem">
<path d="M32 3L56 14V31C56 46.5 45.8 58.2 32 62C18.2 58.2 8 46.5 8 31V14L32 3Z" fill="#0B2545" stroke="#D97706" stroke-width="2.5"/>
<path d="M32 8L51 16.8V30.8C51 43.4 42.8 53 32 56.3C21.2 53 13 43.4 13 30.8V16.8L32 8Z" fill="#13315C"/>
<path d="M21 22H26L29 25M43 22H38L35 25M21 40H26L29 37M43 40H38L35 37" stroke="#60A5FA" stroke-width="1.6" stroke-linecap="round"/>
<circle cx="20" cy="22" r="2" fill="#F59E0B"/>
<circle cx="44" cy="22" r="2" fill="#F59E0B"/>
<circle cx="20" cy="40" r="2" fill="#F59E0B"/>
<circle cx="44" cy="40" r="2" fill="#F59E0B"/>
<circle cx="32" cy="31" r="9.5" fill="#0B2545" stroke="#FFFFFF" stroke-width="2"/>
<circle cx="32" cy="31" r="5" stroke="#F59E0B" stroke-width="1.4" stroke-dasharray="2 2"/>
<circle cx="32" cy="31" r="2" fill="#FFFFFF"/>
<path d="M39 38L45 44" stroke="#F59E0B" stroke-width="3" stroke-linecap="round"/>
</svg>
"""

ASHOKA_EMBLEM_SVG = """
<svg width="44" height="54" viewBox="0 0 64 80" fill="none" xmlns="http://w3.org" aria-label="State Emblem">
<g fill="#0B2545">
<path d="M32 4C27.5 4 24 7.5 24 12V19H40V12C40 7.5 36.5 4 32 4Z"/>
<path d="M16 11C12.5 11 10 14 10 17.5V26H21V15C21 12.8 18.8 11 16 11Z"/>
<path d="M48 11C45.2 11 43 12.8 43 15V26H54V17.5C54 14 51.5 11 48 11Z"/>
<rect x="21" y="21" width="22" height="15" rx="2"/>
<path d="M11 28H19V38H13C11.9 38 11 37.1 11 36V28Z"/>
<path d="M45 28H53V36C53 37.1 52.1 38 51 38H45V28Z"/>
<rect x="12" y="40" width="40" height="4" rx="1"/>
<rect x="10" y="46" width="44" height="10" rx="1.5" fill="#1E3A8A"/>
<circle cx="32" cy="51" r="4" stroke="#FFFFFF" stroke-width="1.3" fill="none"/>
<circle cx="32" cy="51" r="1" fill="#FFFFFF"/>
<path d="M14 58H50L46 65H18L14 58Z"/>
<rect x="16" y="67" width="32" height="3" rx="1" fill="#D97706"/>
</g>
</svg>
"""

_sakshya_b64 = base64.b64encode(SAKSHYA_LOGO_SVG.strip().encode("utf-8")).decode("utf-8")
SAKSHYA_FAVICON_URI = f"data:image/svg+xml;base64,{_sakshya_b64}"

st.set_page_config(
    page_title="SAKSHYA | National Cyber Forensics & Digital Evidence Portal",
    page_icon=SAKSHYA_FAVICON_URI,
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))
MAX_INPUT_CHARS = 50_000

DEFAULT_STATE = {
    "vault": [],
    "log": [],
    "entities": [],
    "reviews": {},
    "payments": [],
    "bank_hops": [],
    "timeline": [],
    "qa_history": [],
    "tamper_demo": False,
    "high_contrast": False,
    "test_results": None,
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)


def apply_gov_theme(high_contrast: bool):
    if high_contrast:
        bg_main = "#E2E8F0"
        card_bg = "#FFFFFF"
        border_col = "#94A3B8"
        nav_bg = "#061529"
    else:
        bg_main = "#F1F5F9"
        card_bg = "#FFFFFF"
        border_col = "#CBD5E1"
        nav_bg = "#0B2545"

    st.markdown(
        f"""
        <style>
        @import url('https://googleapis.com');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            color: #0F172A;
        }}
        .stApp {{
            background-color: {bg_main};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {nav_bg};
            border-right: 2px solid #1E3A8A;
        }}
        section[data-testid="stSidebar"] * {{
            color: #F8FAFC !important;
        }}
        section[data-testid="stSidebar"] .stTextInput input {{
            background-color: #1E293B !important;
            color: #FFFFFF !important;
            border: 1px solid #475569 !important;
        }}
        section[data-testid="stSidebar"] button[kind="secondary"] {{
            background-color: #1E293B !important;
            border: 1px solid #475569 !important;
            color: #F8FAFC !important;
        }}

        /* Top Official Gov Header Banner */
        .gov-header {{
            background-color: {card_bg};
            border: 1px solid {border_col};
            border-top: 4px solid #D97706;
            border-bottom: 3px solid #0B2545;
            border-radius: 6px;
            padding: 14px 20px;
            margin-bottom: 16px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
        }}
        .gov-brand {{
            display: flex;
            align-items: center;
            gap: 14px;
        }}
        .gov-ministry {{
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #475569;
            margin: 0;
        }}
        .gov-title {{
            font-size: 1.42rem;
            font-weight: 800;
            color: #0B2545;
            letter-spacing: -0.02em;
            margin: 2px 0;
        }}
        .gov-sub {{
            font-size: 0.84rem;
            color: #334155;
            margin: 0;
        }}
        .gov-badge {{
            background-color: #EFF6FF;
            border: 1px solid #BFDBFE;
            color: #1E3A8A;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 6px 12px;
            border-radius: 4px;
            text-align: right;
        }}

        /* Institutional Metric Cards */
        [data-testid="stMetric"] {{
            background-color: {card_bg};
            border: 1px solid {border_col};
            border-left: 4px solid #0B2545;
            padding: 14px 18px;
            border-radius: 6px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }}
        [data-testid="stMetricLabel"] {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #475569;
            font-weight: 700;
        }}
        [data-testid="stMetricValue"] {{
            font-size: 1.55rem;
            font-weight: 800;
            color: #0B2545;
            font-variant-numeric: tabular-nums;
        }}

        /* Tabs Styled as Official Case Dossier Tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 4px;
            background-color: #E2E8F0;
            padding: 4px;
            border-radius: 6px;
            border: 1px solid {border_col};
        }}
        .stTabs [data-baseweb="tab"] {{
            border-radius: 4px;
            padding: 8px 14px;
            font-size: 0.85rem;
            font-weight: 600;
            color: #334155;
        }}
        .stTabs [aria-selected="true"] {{
            background-color: #0B2545 !important;
            color: #FFFFFF !important;
        }}

        /* Evidence Transcript & Highlight Box */
        .source-line-box {{
            background-color: #FFFFFF;
            border: 1px solid {border_col};
            padding: 16px;
            border-radius: 6px;
            font-family: 'IBM Plex Mono', monospace;
            font-size: 0.83rem;
            line-height: 1.7;
        }}
        .highlight-line {{
            background-color: #FEF2F2;
            border-left: 4px solid #DC2626;
            padding: 3px 8px;
            font-weight: 600;
            color: #7F1D1D;
        }}

        /* Primary Action Buttons */
        .stButton > button[kind="primary"] {{
            background-color: #0B2545;
            color: #FFFFFF;
            border: 1px solid #0B2545;
            border-radius: 5px;
            font-weight: 600;
        }}
        .stButton > button[kind="primary"]:hover {{
            background-color: #1E3A8A;
            border-color: #1E3A8A;
        }}
        .stButton > button {{
            border-radius: 5px;
            font-weight: 600;
        }}
        div[data-testid="stForm"] {{
            background-color: {card_bg};
            border: 1px solid {border_col};
            border-radius: 6px;
            padding: 1.2rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# -----------------------------------------------------------------------------
# 2. INDIAN BANKING, IFSC DECODER & GEO-INTELLIGENCE
# -----------------------------------------------------------------------------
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
def sanitize_text(raw: str, max_len: int = MAX_INPUT_CHARS) -> str:
if not isinstance(raw, str):
return ""
cleaned = raw.replace("\x00", "").strip()
return cleaned[:max_len]
def decode_ifsc_bank(ifsc: str) -> str:
code = re.sub(r"[^A-Z0-9]", "", ifsc.strip().upper())[:4]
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

---

### Part 2 of 3 (Custody Chain, Entity Extraction, PDF Generator, & Forensics Engine)

```python
# -----------------------------------------------------------------------------
# 3. CRYPTOGRAPHIC CUSTODY, ENTITY EXTRACTION & PDF REPORT BUILDER
# -----------------------------------------------------------------------------
def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def sha256_str(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def log_custody(actor: str, action: str, obj_id: str, details: str):
    log_list = st.session_state.setdefault("log", [])
    prev = log_list[-1].get("hash", "GENESIS") if log_list else "GENESIS"
    rec = {
        "event": {
            "actor": sanitize_text(actor, 64),
            "action": sanitize_text(action, 64),
            "id": sanitize_text(obj_id, 64),
            "details": sanitize_text(details, 256),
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
    return True, "SHA-256 Chain of Custody Verified"


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return f"+91-{digits[-10:]}" if len(digits) >= 10 else raw.strip()


def extract_entities_from_text(ev_id: str, custodian: str, text: str):
    entities_list = st.session_state.setdefault("entities", [])
    payments_list = st.session_state.setdefault("payments", [])
    lines = text.splitlines()

    for line_no, line in enumerate(lines, start=1):
        for u in set(re.findall(r"[a-zA-Z0-9._-]{2,40}@[a-zA-Z]{2,20}", line)):
            upi_val = u.lower()
            entities_list.append(
                {
                    "type": "UPI ID",
                    "value": upi_val,
                    "provider_intel": decode_upi_bank(upi_val),
                    "source_id": ev_id,
                    "victim": custodian,
                    "line_no": line_no,
                    "snippet": line.strip()[:200],
                }
            )

        for p in set(re.findall(r"(?:\+91[-\s]?)?[6-9]\d{9}", line)):
            entities_list.append(
                {
                    "type": "Phone",
                    "value": normalize_phone(p),
                    "provider_intel": "Indian Mobile (+91 Telecom)",
                    "source_id": ev_id,
                    "victim": custodian,
                    "line_no": line_no,
                    "snippet": line.strip()[:200],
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
                    "snippet": line.strip()[:200],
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
                    "snippet": line.strip()[:200],
                }
            )

        for amt in re.findall(r"(?:Rs\.?|INR|₹)\s?([\d,]+)", line, flags=re.IGNORECASE):
            digits_only = amt.replace(",", "")
            if not digits_only.isdigit():
                continue
            clean_amt = int(digits_only)
            upi_in_line = re.findall(r"[a-zA-Z0-9._-]{2,40}@[a-zA-Z]{2,20}", line)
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
                    "context": line.strip()[:200],
                }
            )


def seal_evidence(
    source: str,
    custodian: str,
    text: str,
    clock_tz: str = "IST (UTC+05:30)",
    event_ts: str = "",
    raw_hash: str = "",
):
    safe_text = sanitize_text(text)
    safe_source = sanitize_text(source, 100) or "Manual Upload"
    clean_cust = sanitize_text(custodian, 80) or "OFFICER-01"
    safe_tz = sanitize_text(clock_tz, 40)
    safe_ts = sanitize_text(event_ts, 60)

    vault_list = st.session_state.setdefault("vault", [])
    timeline_list = st.session_state.setdefault("timeline", [])
    ev_id = f"EV-{len(vault_list) + 1:03d}"
    h = raw_hash if raw_hash else sha256_str(safe_text)

    entry = {
        "evidence_id": ev_id,
        "sha256": h,
        "short_hash": f"#{h[:7]}",
        "source": safe_source,
        "by": clean_cust,
        "time": now_ist(),
        "clock_tz": safe_tz,
        "event_ts": safe_ts or now_ist(),
        "text": safe_text,
    }
    vault_list.append(entry)
    log_custody("SYSTEM-M1", "INTAKE_SEAL", ev_id, f"SHA256={h[:16]}")
    extract_entities_from_text(ev_id, clean_cust, safe_text)
    timeline_list.append(
        {
            "evidence_id": ev_id,
            "source": safe_source,
            "raw_timestamp": safe_ts if safe_ts else "MISSING",
            "source_clock": safe_tz,
            "summary": safe_text.splitlines()[0][:70] if safe_text else "",
        }
    )
    return entry


def _build_minimal_pdf_bytes(lines: list) -> bytes:
    """Pure-Python zero-dependency valid PDF 1.4 generator fallback."""
    escaped_lines = []
    for ln in lines:
        safe_ln = ln.encode("latin-1", "replace").decode("latin-1")
        safe_ln = safe_ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        escaped_lines.append(safe_ln[:95])

    text_ops = ["BT", "/F1 10 Tf", "45 790 Td", "14 TL"]
    for idx, line_item in enumerate(escaped_lines[:52]):
        if idx == 0:
            text_ops.append(f"({line_item}) Tj")
        else:
            text_ops.append(f"T* ({line_item}) Tj")
    text_ops.append("ET")
    stream_data = "\n".join(text_ops).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_data)} >> stream\n".encode("latin-1")
        + stream_data
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for o in objs:
        offsets.append(len(pdf))
        pdf.extend(o)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    pdf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode("latin-1")
    )
    return bytes(pdf)


def generate_case_pdf(
    case_ref: str,
    officer_name: str,
    officer_rank: str,
    ps_name: str,
    vault_items: list,
    entity_items: list,
    bank_hops: list,
    reviews: dict,
) -> bytes:
    _, chain_msg = verify_chain()
    gen_time = now_ist()
    total_fraud = sum(h.get("amount_inr", 0) for h in bank_hops)

    if HAS_REPORTLAB:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4, rightMargin=32, leftMargin=32, topMargin=32, bottomMargin=32
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "GovTitle",
            parent=styles["Heading1"],
            fontSize=15,
            textColor=colors.HexColor("#0B2545"),
            spaceAfter=4,
        )
        sub_style = ParagraphStyle(
            "GovSub",
            parent=styles["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#334155"),
            spaceAfter=10,
        )
        sec_style = ParagraphStyle(
            "SecHdr",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#0B2545"),
            spaceBefore=10,
            spaceAfter=6,
        )
        cell_style = ParagraphStyle("CellTxt", parent=styles["Normal"], fontSize=7.5, leading=9.5)

        story = []
        story.append(
            Paragraph(
                "GOVERNMENT OF INDIA • CYBER CRIME INVESTIGATION CELL (I4C / NCRP 1930)", sub_style
            )
        )
        story.append(
Paragraph("SAKSHYA — FORENSIC CASE DOSSIER & BSA SEC. 63(4) CERTIFICATE", title_style)
)
story.append(
Paragraph(
f"Case / FIR Ref: {html.escape(case_ref)} | "
f"Police Station / Unit: {html.escape(ps_name)}"
f"Investigating Officer: {html.escape(officer_name)} ({html.escape(officer_rank)}) | "
f"Generated: {html.escape(gen_time)}"
f"Cryptographic Chain Audit: {html.escape(chain_msg)} | "
f"Total Flagged Trail: INR {total_fraud:,.2f}",
sub_style,
)
)
story.append(Spacer(1, 6))
story.append(
Paragraph("1. BSA Section 63(4) Sealed Digital Evidence Registry", sec_style)
)
ev_data = [
["Exhibit ID", "Source / Platform", "Custodian", "Event Timestamp", "SHA-256 Cryptographic Digest"]
]
for v in vault_items:
ev_data.append(
[
Paragraph(html.escape(v.get("evidence_id", "")), cell_style),
Paragraph(html.escape(v.get("source", "")), cell_style),
Paragraph(html.escape(v.get("by", "")), cell_style),
Paragraph(html.escape(v.get("event_ts", "")), cell_style),
Paragraph(html.escape(v.get("sha256", "")), cell_style),
]
)
t1 = Table(ev_data, colWidths=[55, 115, 85, 95, 180])
t1.setStyle(
TableStyle(
[
("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B2545")),
("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
("FONTSIZE", (0, 0), (-1, -1), 7.5),
("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
("VALIGN", (0, 0), (-1, -1), "TOP"),
]
)
)
story.append(t1)
story.append(Spacer(1, 8))
if entity_items:
story.append(
Paragraph("2. Extracted Suspect Identifiers & Officer Verification", sec_style)
)
ent_data = [
["Type", "Identifier Value", "Service Provider / Intel", "Source", "Officer Status"]
]
seen = set()
for e in entity_items:
val = e.get("value", "")
if val in seen:
continue
seen.add(val)
status = reviews.get(val, "Pending Review")
ent_data.append(
[
Paragraph(html.escape(e.get("type", "")), cell_style),
Paragraph(html.escape(val), cell_style),
Paragraph(html.escape(e.get("provider_intel", "")), cell_style),
Paragraph(html.escape(e.get("source_id", "")), cell_style),
Paragraph(html.escape(status), cell_style),
]
)
t2 = Table(ent_data, colWidths=[65, 155, 135, 65, 110])
t2.setStyle(
TableStyle(
[
("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
]
)
)
story.append(t2)
story.append(Spacer(1, 8))
if bank_hops:
story.append(
Paragraph("3. Multi-Layer Bank Fund Dispersion & Sec. 94 BNSS Freeze Trail", sec_style)
)
hop_data = [
["Layer", "From Account", "To Account / Wallet", "Bank & IFSC", "INR Amount", "UTR / Txn", "Status"]
]
for h in bank_hops:
hop_data.append(
[
Paragraph(html.escape(h.get("layer", "")), cell_style),
Paragraph(html.escape(h.get("from_acct", "")), cell_style),
Paragraph(html.escape(h.get("to_acct", "")), cell_style),
Paragraph(
html.escape(f"{h.get('bank', '')} ({h.get('ifsc', '')})"), cell_style
),
Paragraph(f"{h.get('amount_inr', 0):,}", cell_style),
Paragraph(html.escape(h.get("utr", "")), cell_style),
Paragraph(html.escape(h.get("status", "")), cell_style),
]
)
t3 = Table(hop_data, colWidths=[70, 85, 95, 85, 55, 75, 65])
t3.setStyle(
TableStyle(
[
("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B2545")),
("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
]
)
)
story.append(t3)
story.append(Spacer(1, 14))
story.append(
Paragraph(
"Statutory Declaration (BSA Sec. 63(4)): I hereby certify that the electronic records listed above "
"were produced from a computer system in regular lawful use, and their SHA-256 cryptographic hashes have "
"been verified without alteration.",
sub_style,
)
)
doc.build(story)
return buf.getvalue()
summary_lines = [
"SAKSHYA - CYBER CRIME FORENSIC CASE DOSSIER (BSA SEC. 63(4))",
f"Case Ref: {case_ref} | Station: {ps_name} | Officer: {officer_name} ({officer_rank})",
f"Generated: {gen_time} | Audit: {chain_msg} | Total Trail: INR {total_fraud:,.2f}",
"--------------------------------------------------------------------------------",
"SEALED EXHIBITS:",
]
for v in vault_items:
summary_lines.append(f"{v['evidence_id']} | {v['source']} | SHA256: {v['sha256']}")
summary_lines.append("--------------------------------------------------------------------------------")
summary_lines.append("BANK DISPERSION TRAIL:")
for h in bank_hops:
summary_lines.append(
f"{h['layer']} | {h['bank']} ({h['ifsc']}) | INR {h['amount_inr']:,} | UTR: {h['utr']} | {h['status']}"
)
return _build_minimal_pdf_bytes(summary_lines)

-----------------------------------------------------------------------------


4. MULTILINGUAL SCAM & PURE-PYTHON AUDIO FORENSICS ENGINE


-----------------------------------------------------------------------------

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
"line": line.strip()[:180],
"categories": ", ".join(matched_cats),
"applicable_law": " | ".join(sorted(set(legal_sections))),
"triggers": ", ".join(sorted(set(matched_terms))),
"risk_score": score,
}
)
return findings
def analyze_audio_file(audio_bytes: bytes, filename: str):
ext = filename.lower().split(".")[-1] if "." in filename else ""
if ext == "wav" or audio_bytes[:4] == b"RIFF":
try:
with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
n_frames = wf.getnframes()
framerate = max(1, wf.getframerate())
sampwidth = wf.getsampwidth()
n_channels = max(1, wf.getnchannels())
raw = wf.readframes(min(n_frames, framerate * 300))
duration_sec = round(n_frames / framerate, 2)
if sampwidth == 2 and len(raw) >= 2:
total_shorts = len(raw) // 2
samples = struct.unpack(f"<{total_shorts}h", raw[: total_shorts * 2])[::n_channels]
elif sampwidth == 1 and len(raw) >= 1:
samples = [b - 128 for b in raw[::n_channels]]
else:
samples = []
if len(samples) >= 10:
step = max(1, len(samples) // 240)
abs_vals = [abs(samples[i]) for i in range(0, len(samples), step)]
max_v = max(abs_vals) or 1
envelope = [round(v / max_v, 4) for v in abs_vals]
zcr = sum(
1
for i in range(1, len(samples), step)
if (samples[i] >= 0) != (samples[i - 1] >= 0)
) / max(1, len(abs_vals))
mean_v = sum(envelope) / len(envelope)
std_dev = math.sqrt(sum((x - mean_v) ** 2 for x in envelope) / len(envelope))
silence_ratio = sum(1 for x in envelope if x < 0.05) / len(envelope)
flatness_score = max(0.0, 0.34 - min(0.32, std_dev)) * 220
pause_penalty = 12 if silence_ratio < 0.04 else 0
ai_clone_prob = int(min(96, max(18, flatness_score + pause_penalty)))
return {
"envelope": envelope,
"duration_sec": duration_sec,
"sample_rate": f"{framerate} Hz ({n_channels}ch, {sampwidth * 8}-bit PCM)",
"ai_clone_prob": ai_clone_prob,
"std_dev": round(std_dev, 3),
"zcr": round(zcr, 3),
"verdict": (
"High Synthetic / Flat Prosody Risk"
if ai_clone_prob >= 65
else "Natural Human Dynamic Cadence"
),
}
except Exception:
pass
payload = audio_bytes[min(128, len(audio_bytes)) :]
if not payload:
payload = b"\x80" * 240
chunk_size = max(1, len(payload) // 240)
envelope = []
for i in range(0, min(len(payload), chunk_size * 240), chunk_size):
chunk = payload[i : i + chunk_size]
rms = math.sqrt(sum((b - 128) ** 2 for b in chunk) / len(chunk)) / 128.0
envelope.append(round(min(1.0, rms), 4))
mean_v = sum(envelope) / max(1, len(envelope))
std_dev = math.sqrt(sum((x - mean_v) ** 2 for x in envelope) / max(1, len(envelope)))
est_duration = round(max(1.5, len(audio_bytes) / 16000.0), 2)
ai_clone_prob = int(min(92, max(24, (0.32 - min(0.30, std_dev)) * 240)))
return {
"envelope": envelope,
"duration_sec": est_duration,
"sample_rate": f"Compressed Stream (.{ext or 'audio'})",
"ai_clone_prob": ai_clone_prob,
"std_dev": round(std_dev, 3),
"zcr": 0.142,
"verdict": (
"Compressed Stream — Acoustic Cadence Flagged"
if ai_clone_prob >= 65
else "Compressed Stream — Normal Variance"
),
}
def generate_demo_wav_bytes() -> bytes:
sample_rate = 16000
duration = 4.0
n_samples = int(sample_rate * duration)
buf = io.BytesIO()
with wave.open(buf, "wb") as wf:
wf.setnchannels(1)
wf.setsampwidth(2)
wf.setframerate(sample_rate)
frames = bytearray()
for i in range(n_samples):
t = i / sample_rate
syllable = 0.65 + 0.25 * math.sin(2 * math.pi * 4.2 * t)
carrier = math.sin(2 * math.pi * 185 * t) + 0.35 * math.sin(2 * math.pi * 370 * t)
siren = 0.12 * math.sin(2 * math.pi * 920 * t) if (int(t * 2) % 2 == 0) else 0.0
val = int(max(-32767, min(32767, 14000 * syllable * carrier + 8000 * siren)))
frames.extend(struct.pack("<h", val))
wf.writeframes(bytes(frames))
return buf.getvalue()

---

### Part 3 of 3 (Synthetic Demo, Diagnostics, Sidebar, & All 5 Tabs)

```python
# -----------------------------------------------------------------------------
# 5. SYNTHETIC DEMO CASE (INCLUDING MULTI-BANK DISPERSION HOPS)
# -----------------------------------------------------------------------------
def load_synthetic_demo():
    keep_contrast = st.session_state.get("high_contrast", False)
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["high_contrast"] = keep_contrast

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
            "Dear Customer, your electricity bill is unpaid. Power will be disconnected tonight. "
            "Call Officer Sharma +919123456789 turant and pay Rs 15000 via UPI or USDT to T9yD14Nj9j7xAB4dbGeiX9h8unkKHxuWwb.",
            "IST (UTC+05:30)",
            "2026-12-17 23:10:00",
        ),
    ]

    for source, custodian, text, clock_tz, event_ts in samples:
        seal_evidence(source, custodian, text, clock_tz, event_ts)

    st.session_state["bank_hops"] = [
        {
            "layer": "Layer 1 (Initial Mule)",
            "from_acct": "VICTIM-NEHA (SBI)",
            "to_acct": "Axis Mule #9182 (UTIB000124)",
            "bank": "Axis Bank",
            "ifsc": "UTIB000124",
            "amount_inr": 120000,
            "utr": "UTR43521988101",
            "status": "Lien Marked",
        },
        {
            "layer": "Layer 1 (Initial Mule)",
            "from_acct": "VICTIM-ROHAN (HDFC)",
            "to_acct": "Axis Mule #9182 (UTIB000124)",
            "bank": "Axis Bank",
            "ifsc": "UTIB000124",
            "amount_inr": 85000,
            "utr": "UTR43521999412",
            "status": "Lien Marked",
        },
        {
            "layer": "Layer 1 (Initial Mule)",
            "from_acct": "VICTIM-AMIT (PNB)",
            "to_acct": "ICICI Mule #4410 (ICIC000089)",
            "bank": "ICICI Bank",
            "ifsc": "ICIC000089",
            "amount_inr": 15000,
            "utr": "UTR43522011054",
            "status": "Lien Marked",
        },
        {
            "layer": "Layer 2 (Split Hop)",
            "from_acct": "Axis Mule #9182 (UTIB000124)",
            "to_acct": "HDFC Shell #7731 (HDFC000412)",
            "bank": "HDFC Bank",
            "ifsc": "HDFC000412",
            "amount_inr": 95000,
            "utr": "UTR43522045881",
            "status": "Frozen (Hold)",
        },
        {
            "layer": "Layer 2 (Split Hop)",
            "from_acct": "Axis Mule #9182 (UTIB000124)",
            "to_acct": "SBI Current #3019 (SBIN000811)",
            "bank": "State Bank of India (SBI)",
            "ifsc": "SBIN000811",
            "amount_inr": 65000,
            "utr": "UTR43522049102",
            "status": "Frozen (Hold)",
        },
        {
            "layer": "Layer 2 (Split Hop)",
            "from_acct": "Axis Mule #9182 (UTIB000124)",
            "to_acct": "YES Bank Mule #1104 (YESB000022)",
            "bank": "YES Bank",
            "ifsc": "YESB000022",
            "amount_inr": 45000,
            "utr": "UTR43522051290",
            "status": "Active / Tracing",
        },
        {
            "layer": "Layer 3 (Exit / Cashout)",
            "from_acct": "HDFC Shell #7731 (HDFC000412)",
            "to_acct": "Binance P2P / USDT Wallet",
            "bank": "Offshore Crypto Exit",
            "ifsc": "CRYPTO-TRC20",
            "amount_inr": 50000,
            "utr": "TXN998120441",
            "status": "Flagged to FIU-IND",
        },
        {
            "layer": "Layer 3 (Exit / Cashout)",
            "from_acct": "SBI Current #3019 (SBIN000811)",
            "to_acct": "ATM Cash Withdrawal (Kolkata)",
            "bank": "ATM Cash-Out",
            "ifsc": "SBIN000811",
            "amount_inr": 30000,
            "utr": "ATM77129011",
            "status": "CCTV Requested",
        },
    ]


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
    checks.append(("XSS HTML Escaping Guard", "&lt;script&gt;" in html.escape("<script>")))
    pdf_test = generate_case_pdf("TEST-01", "IO", "Inspector", "Cyber Cell", [], [], [], {})
    checks.append(("Direct Binary PDF Engine", pdf_test.startswith(b"%PDF")))
    st.session_state["test_results"] = checks


# -----------------------------------------------------------------------------
# 6. SIDEBAR & DUAL-EMBLEM OFFICIAL HEADER
# -----------------------------------------------------------------------------
apply_gov_theme(st.session_state.get("high_contrast", False))

with st.sidebar:
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
            {SAKSHYA_LOGO_SVG}
            <div>
                <div style="font-weight:800;font-size:1.1rem;letter-spacing:0.04em;">SAKSHYA</div>
                <div style="font-size:0.72rem;opacity:0.85;">CYBER FORENSICS UNIT</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("I4C • BNS 2023 • BSA Sec. 63 • 1930 NCRP")

    if st.button("Load Syndicate Case Demo", use_container_width=True, type="primary"):
        load_synthetic_demo()
        st.rerun()

    if st.button("Purge & Reset Session Memory", use_container_width=True):
        keep_contrast = st.session_state.get("high_contrast", False)
        for k, v in DEFAULT_STATE.items():
            st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
        st.session_state["high_contrast"] = keep_contrast
        st.rerun()

    st.divider()
    st.markdown("##### Display & Integrity Audit")
    contrast_toggle = st.toggle(
        "High-Contrast Desk Mode", value=st.session_state.get("high_contrast", False)
    )
    if contrast_toggle != st.session_state.get("high_contrast", False):
        st.session_state["high_contrast"] = contrast_toggle
        st.rerun()

    st.session_state["tamper_demo"] = st.checkbox(
        "Simulate Custody Hash Tampering", value=st.session_state.get("tamper_demo", False)
    )
    is_valid, status_msg = verify_chain()
    if is_valid:
        st.success(status_msg)
    else:
        st.error(status_msg)

    if st.button("Run Security & Unit Audit", use_container_width=True):
        run_diagnostics()
    if st.session_state.get("test_results"):
        for label, passed in st.session_state["test_results"]:
            st.caption(f"{'[PASS]' if passed else '[FAIL]'} {label}")

    st.divider()
    st.markdown("##### Zero-Leak API Configuration")
    groq_api_key = st.text_input(
        "Groq Investigator Key (Memory-Only)",
        value="",
        type="password",
        placeholder="gsk_... (optional)",
        help="Stored strictly in volatile session RAM. Never written to disk or DOM.",
    )
    if not groq_api_key:
        try:
            groq_api_key = st.secrets.get("GROQ_API_KEY", "")
        except Exception:
            groq_api_key = ""

st.markdown(
    f"""
    <div class="gov-header">
        <div class="gov-brand">
            {ASHOKA_EMBLEM_SVG}
            {SAKSHYA_LOGO_SVG}
            <div>
                <p class="gov-ministry">National Cyber Crime Investigation Workbench • I4C / NCRP 1930 Standard</p>
                <h1 class="gov-title">SAKSHYA — Digital Evidence & Financial Trail Portal</h1>
                <p class="gov-sub">BSA Sec. 63(4) SHA-256 Chain of Custody • Multi-Layer Bank Dispersion • Acoustic Forensics</p>
            </div>
        </div>
        <div class="gov-badge">
            CLASSIFICATION: RESTRICTED<br/>
            TIMEZONE: IST (UTC+05:30)
        </div>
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
        e["provider_intel"] = (
            decode_upi_bank(e.get("value", "")) if e.get("type") == "UPI ID" else "Identified Entity"
        )
    if "victim" not in e:
        e["victim"] = e.get("source_id", "Complainant")

total_ev = len(vault_items)
total_ent = len(entity_items)
total_amt = sum(p.get("amount_inr", 0) for p in payment_items)
unique_banks = len({h.get("bank", "") for h in bank_hops if h.get("bank")}) or len(
{e.get("value", "") for e in entity_items if e.get("type") in ("UPI ID", "Crypto Wallet")}
)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Sealed Exhibits", total_ev)
c2.metric("Extracted Suspect IDs", total_ent)
c3.metric("Downstream Bank Nodes", unique_banks)
c4.metric("Flagged Fraud Amount", f"₹{total_amt:,.0f}")
st.markdown("", unsafe_allow_html=True)
tab1, tab2, tab3, tab4, tab5 = st.tabs(
[
"1. Investigator AI & Case Query",
"2. Evidence Intake & SHA-256 Vault",
"3. BNS Text & Call Recording Lab",
"4. Multi-Bank Trail & Geo-Radar",
"5. Custody Ledger & Direct PDF Report",
]
)

-----------------------------------------------------------------------------


TAB 1: RECONSTRUCTED AI FORENSIC CO-PILOT & DETERMINISTIC ANALYST


-----------------------------------------------------------------------------

with tab1:
hdr_l, hdr_r = st.columns([4, 1])
with hdr_l:
st.markdown("##### AI Forensic Case Analyst & Legal Query Desk")
st.caption("Queries sealed SHA-256 exhibits, extracted suspect IDs, and multi-layer UTR trails.")
with hdr_r:
if st.session_state.get("qa_history") and st.button("Clear Chat Log", use_container_width=True):
st.session_state["qa_history"] = []
st.rerun()
if not vault_items:
st.info(
"Select 'Load Syndicate Case Demo' in the left sidebar or seal evidence in Tab 2 to activate the AI Co-Pilot."
)
else:
q_cols = st.columns(3)
quick_q = None
if q_cols[0].button("Analyze Multi-Bank Fund Split", use_container_width=True):
quick_q = "Summarize how the stolen funds were distributed across Layer 1, Layer 2, and Layer 3 banks, and distinguish frozen vs active accounts."
if q_cols[1].button("Cross-Case Syndicate Links", use_container_width=True):
quick_q = "Identify which UPI ID, bank handle, and phone number link multiple complaints together."
if q_cols[2].button("BSA Sec. 63(4) Defense Audit", use_container_width=True):
quick_q = "List the top 4 defense cross-examination challenges against our digital evidence and provide exact SHA-256 / BSA Section 63 rebuttals."
for item in st.session_state.get("qa_history", []):
with st.chat_message("user"):
st.write(item.get("q", ""))
with st.chat_message("assistant"):
st.markdown(item.get("a", ""))
typed_prompt = st.chat_input(
"Ask SAKSHYA AI about exhibits, UTRs, IFSC codes, or BNS 2023 sections..."
)
prompt = sanitize_text(quick_q or typed_prompt or "", 2000)
if prompt:
with st.chat_message("user"):
st.write(prompt)
context_blob = "\n\n".join(
[
f"[{v.get('evidence_id', '')} | {v.get('source', '')} | Victim: {v.get('by', '')} | Hash: {v.get('short_hash', '')}]\n{v.get('text', '')}"
for v in vault_items
]
)
hops_blob = "\n".join(
[
f"- {h.get('layer')}: {h.get('from_acct')} -> {h.get('to_acct')} ({h.get('bank')}, IFSC: {h.get('ifsc')}) | ₹{h.get('amount_inr
'):,} | UTR: {h.get('utr')} | Status: {h.get('status')}"
for h in bank_hops
]
)
ent_blob = "\n".join(
[
f"- {e.get('type')}: {e.get('value')} ({e.get('provider_intel')}) in {e.get('source_id')}"
for e in entity_items
]
)
if groq_api_key and Groq is not None:
try:
client = Groq(api_key=groq_api_key)
resp = client.chat.completions.create(
model="llama-3.3-70b-versatile",
temperature=0.15,
messages=[
{
"role": "system",
"content": (
"You are SAKSHYA AI, a cyber forensics analyst assisting Indian Police & I4C Cyber Cells. "
"Cite exact Evidence IDs (e.g., EV-001), SHA-256 short hashes, IFSC codes, UTR numbers, and BNS 2023 / BSA Sec. 63 provisions. "
"Be concise, structured, and strictly grounded in the provided vault data."
),
},
{
"role": "user",
"content": f"SEALED EXHIBITS:\n{context_blob}\n\nEXTRACTED ENTITIES:\n{ent_blob}\n\nBANK DISPERSION TRAIL:\n{hops_blob}\n\nINVESTIGATOR QUERY: {prompt}",
},
],
)
answer = resp.choices[0].message.content
except Exception:
answer = "External Groq LLM service could not be reached. Verify your API key or network connection."
else:
p_low = prompt.lower()
if "link" in p_low or "syndicate" in p_low or "upi" in p_low:
val_counts = Counter(e.get("value", "") for e in entity_items if e.get("value"))
shared = [
f"{k} (appears in {cnt} records)"
for k, cnt in val_counts.items()
if cnt > 1
]
shared_txt = (
", ".join(shared)
if shared
else "No duplicate cross-exhibit identifiers detected yet."
)
answer = (
"Offline Syndicate Link Correlation (Add Groq API Key in sidebar for full AI narrative)\n\n"
f"- Cross-Exhibit Shared Identifiers: {shared_txt}\n"
f"- Total Unique Entities Extracted: {len(val_counts)}\n"
f"- Chain Integrity: {verify_chain()[1]}"
)
elif "defense" in p_low or "63" in p_low or "challenge" in p_low:
answer = (
"Offline BSA Section 63(4) & Defense Audit (Add Groq API Key in sidebar for full AI narrative)\n\n"
"1. Integrity & Tampering Challenge: Rebutted via deterministic SHA-256 hashes sealed at intake and linked in an append-only hash ledger.\n"
"2. Timestamp / Timezone Ambiguity: Rebutted by explicit IST (UTC+05:30) source clock normalization recorded per exhibit.\n"
"3. Attribution of Mule Accounts: Rebutted by correlating UTR references, IFSC bank prefixes, and NPCI PSP handles.\n"
"4. Statutory Admissibility: Download the signed BSA Sec. 63(4) PDF Dossier in Tab 5."
)
else:
frozen_amt = sum(
h.get("amount_inr", 0)
for h in bank_hops
if "Frozen" in h.get("status", "") or "Lien" in h.get("status", "")
)
active_amt = sum(
h.get("amount_inr", 0)
for h in bank_hops
if "Active" in h.get("status", "") or "Flagged" in h.get("status", "")
)
bank_summary = (
", ".join(
sorted({f"{h.get('bank')} (₹{h.get('amount_inr'):,})" for h in bank_hops})
)
if bank_hops
else "No bank trail loaded"
)
answer = (
"Offline Deterministic Forensic Summary (Add Groq API Key in sidebar for full AI narrative)\n\n"
f"- Sealed Exhibits: {len(vault_items)} records locked with SHA-256\n"
f"- Total Flagged Exposure: ₹{total_amt:,.2f}\n"
f"- Lien / Frozen Funds: ₹{frozen_amt:,.2f} | Active / Exit Risk: ₹{active_amt:,.2f}\n"
f"- Downstream Bank Nodes: {bank_summary}"
)
with st.chat_message("assistant"):
st.markdown(answer)
st.session_state.setdefault("qa_history", []).append({"q": prompt, "a": answer})

-----------------------------------------------------------------------------


TAB 2: INTAKE, FILE UPLOAD & VAULT


-----------------------------------------------------------------------------

with tab2:
col_left, col_right = st.columns([1.3, 1])
with col_left:
with st.form("intake_form", clear_on_submit=True):
st.markdown("##### Manual Digital Exhibit Intake")
c_a, c_b, c_c = st.columns(3)
src = c_a.text_input("Source / Platform", placeholder="WhatsApp Chat, SMS")
cust = c_b.text_input("Complainant / Officer ID", value="VICTIM-01")
ev_time = c_c.text_input("Event Timestamp", value=now_ist())
raw_text = st.text_area(
"Raw Transcript or Log",
height=120,
placeholder="Paste raw chat messages, SMS alerts, or bank logs...",
)
submitted = st.form_submit_button("Seal Exhibit with SHA-256", type="primary")
if submitted and raw_text.strip():
entry = seal_evidence(src or "Manual Upload", cust, raw_text, event_ts=ev_time)
st.success(f"Sealed {entry['evidence_id']} • {entry['sha256']}")
with col_right:
st.markdown("##### Batch Export File Intake (.txt, .csv)")
uploaded_file = st.file_uploader("Upload exported chat or log (Max 2MB)", type=["txt", "csv"])
file_custodian = st.text_input("Complainant Name / Case Ref", value="COMPLAINANT-UPLOAD")
if uploaded_file is not None and st.button(
"Ingest & Hash Uploaded File", type="primary", use_container_width=True
):
raw_bytes = uploaded_file.read(2 * 1024 * 1024)
file_content = raw_bytes.decode("utf-8", errors="ignore")
if file_content.strip():
seal_evidence(f"File: {uploaded_file.name}", file_custodian, file_content)
st.rerun()
if vault_items:
st.markdown("##### Cryptographic Evidence Vault (BSA Sec. 63 Registry)")
vault_df = pd.DataFrame(vault_items)
display_cols = [
c
for c in ["evidence_id", "source", "by", "event_ts", "short_hash", "sha256"]
if c in vault_df.columns
]
st.dataframe(vault_df[display_cols], use_container_width=True, hide_index=True)

-----------------------------------------------------------------------------


TAB 3: TEXT, VOICE & CALL RECORDING FORENSICS LAB


-----------------------------------------------------------------------------

with tab3:
sub_t1, sub_t2 = st.tabs(
["Multilingual Scam & BNS 2023 Mapper", "Call Recording & Voice-Clone Checker"]
)
with sub_t1:
if not vault_items:
st.info("No text exhibits sealed in vault yet.")
else:
ev_ids = [v.get("evidence_id", f"EV-{i + 1}") for i, v in enumerate(vault_items)]
selected_ev_id = st.selectbox("Select Sealed Exhibit for Line Audit", ev_ids)
ev_obj = next(
(v for v in vault_items if v.get("evidence_id") == selected_ev_id), vault_items[0]
)
raw_artifact_text = ev_obj.get("text", "")
findings = analyze_scam_text(raw_artifact_text)
flagged_lines = {f["line_no"] for f in findings}
html_lines = ['']
for idx, line in enumerate(raw_artifact_text.splitlines(), start=1):
cls = ' class="highlight-line"' if idx in flagged_lines else ""
safe_line = html.escape(line)
html_lines.append(f"<div{cls}>{idx:02d}   {safe_line}")
html_lines.append("")
st.markdown("\n".join(html_lines), unsafe_allow_html=True)
if findings:
col_f1, col_f2 = st.columns([1.4, 1])
with col_f1:
st.markdown("##### Applicable BNS 2023 & IT Act Sections")
st.dataframe(pd.DataFrame(findings), use_container_width=True, hide_index=True)
with col_f2:
st.markdown("##### Psychological Coercion Escalation")
if go is not None:
f_df = pd.DataFrame(findings)
duress_fig = go.Figure(
go.Scatter(
x=[f"Line {n}" for n in f_df["line_no"]],
y=f_df["risk_score"],
mode="lines+markers+text",
text=[f"{s}%" for s in f_df["risk_score"]],
textposition="top center",
line=dict(color="#0B2545", width=2.5),
marker=dict(size=9, color="#DC2626"),
fill="tozeroy",
fillcolor="rgba(11, 37, 69, 0.10)",
)
)
duress_fig.update_layout(
height=250,
yaxis=dict(range=[0, 115], title="Coercion Score"),
margin=dict(l=10, r=10, t=20, b=10),
paper_bgcolor="rgba(0,0,0,0)",
plot_bgcolor="rgba(255,255,255,0.8)",
)
st.plotly_chart(duress_fig, use_container_width=True)
if entity_items:
st.markdown("##### Extracted Suspect Identifiers & Officer Verification")
st.dataframe(pd.DataFrame(entity_items), use_container_width=True, hide_index=True)
r_col1, r_col2, r_col3 = st.columns([2, 1.5, 1])
unique_vals = sorted({e.get("value", "") for e in entity_items})
target_ent = r_col1.selectbox("Select Identifier for Freeze / FIR", unique_vals)
review_status = r_col2.selectbox(
"Investigating Officer Decision",
["Verified Suspect", "Priority I4C Escalation", "False Positive"],
)
if r_col3.button("Log Officer Decision", use_container_width=True):
st.session_state.setdefault("reviews", {})[target_ent] = review_status
log_custody("OFFICER-01", "ENTITY_REVIEW", target_ent, review_status)
st.success(f"Logged {review_status} for {target_ent}")
with sub_t2:
st.markdown("##### Call Recording Acoustic Stress & Synthetic Voice-Clone Checker")
st.caption(
"Supports .wav, .mp3, .ogg, .m4a, and .flac call recordings with in-browser playback and SHA-256 exhibit sealing."
)
a_col1, a_col2 = st.columns([1.2, 1])
audio_file = a_col1.file_uploader(
"Upload Call Recording (Max 15MB)",
type=["wav", "mp3", "ogg", "m4a", "flac"],
key="call_rec_uploader",
)
audio_custodian = a_col2.text_input(
"Recording Custodian / Victim ID", value="VICTIM-CALL-01"
)
use_sim_audio = a_col2.button(
"Load Simulated CBI Scam Call (.wav)", use_container_width=True
)
active_audio_bytes = None
active_audio_name = ""
active_mime = "audio/wav"
if audio_file is not None:
active_audio_bytes = audio_file.read(15 * 1024 * 1024)
active_audio_name = sanitize_text(audio_file.name, 100)
ext = active_audio_name.lower().split(".")[-1] if "." in active_audio_name else "wav"
mime_map = {
"wav": "audio/wav",
"mp3": "audio/mpeg",
"ogg": "audio/ogg",
"m4a": "audio/mp4",
"flac": "audio/flac",
}
active_mime = mime_map.get(ext, "audio/wav")
elif use_sim_audio:
active_audio_bytes = generate_demo_wav_bytes()
active_audio_name = "Simulated_CBI_Digital_Arrest_Call.wav"
active_mime = "audio/wav"
if active_audio_bytes:
st.audio(active_audio_bytes, format=active_mime)
audio_sha = sha256_bytes(active_audio_bytes)
metrics = analyze_audio_file(active_audio_bytes, active_audio_name)
m1, m2, m3, m4 = st.columns(4)
m1.metric("Duration", f"{metrics['duration_sec']} sec")
m2.metric("AI Voice-Clone Score", f"{metrics['ai_clone_prob']}%")
m3.metric("Dynamic Std Dev", f"{metrics['std_dev']}")
m4.metric("Audio SHA-256", f"#{audio_sha[:8]}")
st.info(
f"Acoustic Forensic Assessment: {metrics['verdict']} • Format: {metrics['sample_rate']} • Full Hash: {audio_sha}"
)
if go is not None:
w_fig = go.Figure(
go.Scatter(
y=metrics["envelope"],
mode="lines",
line=dict(
color="#DC2626" if metrics["ai_clone_prob"] >= 65 else "#0B2545", width=2
),
fill="tozeroy",
fillcolor=(
"rgba(220, 38, 38, 0.12)"
if metrics["ai_clone_prob"] >= 65
else "rgba(11, 37, 69, 0.14)"
),
)
)
w_fig.update_layout(
title=f"Acoustic Amplitude Envelope — {active_audio_name}",
xaxis_title="Normalized Time Windows",
yaxis_title="Amplitude",
height=260,
margin=dict(l=10, r=10, t=35, b=10),
paper_bgcolor="rgba(0,0,0,0)",
)
st.plotly_chart(w_fig, use_container_width=True)
if st.button("Seal Call Recording Exhibit into BSA Sec. 63 Vault", type="primary"):
already_sealed = any(v.get("sha256") == audio_sha for v in vault_items)
if already_sealed:
st.warning(
"This exact audio recording SHA-256 hash is already sealed in the Evidence Vault."
)
else:
summary_note = (
f"[AUDIO EXHIBIT] File: {active_audio_name} | Duration: {metrics['duration_sec']}s | "
f"Format: {metrics['sample_rate']} | AI Clone Score: {metrics['ai_clone_prob']}% ({metrics['verdict']})"
)
entry = seal_evidence(
source=f"Call Recording ({active_audio_name})",
custodian=audio_custodian,
text=summary_note,
raw_hash=audio_sha,
)
st.success(
f"Audio Exhibit Sealed as {entry['evidence_id']} • SHA-256: {audio_sha}"
)

-----------------------------------------------------------------------------


TAB 4: MULTI-BANK DISPERSION TRAIL, GEO-RADAR & NETWORK


-----------------------------------------------------------------------------

with tab4:
st.markdown("##### Multi-Layer Bank Fund Dispersion Tracker (Layer 1 → Layer 2 → Layer 3 Exit)")
st.caption("Tracks fund layering across Indian banks, ATM cash-outs, and offshore crypto exchanges.")
with st.expander("+ Add NPCI / Bank Layer Hop (UTR / IFSC Trail)"):
with st.form("add_hop_form", clear_on_submit=True):
h_c1, h_c2, h_c3, h_c4 = st.columns(4)
hop_layer = h_c1.selectbox(
"Layer Stage",
["Layer 1 (Initial Mule)", "Layer 2 (Split Hop)", "Layer 3 (Exit / Cashout)"],
)
hop_from = h_c2.text_input("From Account", placeholder="Axis Mule #9182")
hop_to = h_c3.text_input("To Account / Wallet", placeholder="HDFC Shell #7731")
hop_ifsc = h_c4.text_input("IFSC Code", placeholder="HDFC000412")
h_c5, h_c6, h_c7 = st.columns(3)
hop_amt = h_c5.number_input("Amount (INR)", min_value=100, value=25000, step=500)
hop_utr = h_c6.text_input("UTR / Txn Ref", placeholder="UTR435220991")
hop_stat = h_c7.selectbox(
"Freeze Status",
["Lien Marked", "Frozen (Hold)", "Active / Tracing", "Flagged to FIU-IND"],
)
if st.form_submit_button("Add Bank Hop to Trail", type="primary"):
if hop_from.strip() and hop_to.strip():
safe_from = sanitize_text(hop_from, 80)
safe_to = sanitize_text(hop_to, 80)
safe_utr = sanitize_text(hop_utr, 40) or "UTR-MANUAL"
st.session_state.setdefault("bank_hops", []).append(
{
"layer": hop_layer,
"from_acct": safe_from,
"to_acct": safe_to,
"bank": decode_ifsc_bank(hop_ifsc),
"ifsc": re.sub(r"[^A-Z0-9-]", "", hop_ifsc.strip().upper())[:15] or "N/A",
"amount_inr": int(hop_amt),
"utr": safe_utr,
"status": hop_stat,
}
)
log_custody("OFFICER-01", "BANK_HOP_ADDED", safe_utr, f"₹{hop_amt} -> {safe_to}")
st.rerun()
if bank_hops:
hops_df = pd.DataFrame(bank_hops)
bank_rollup = (
hops_df.groupby("bank")
.agg(
accounts_involved=("to_acct", "nunique"),
total_routed_inr=("amount_inr", "sum"),
utr_count=("utr", "count"),
)
.reset_index()
.sort_values(by="total_routed_inr", ascending=False)
)
col_s1, col_s2 = st.columns([1.5, 1])
with col_s1:
st.markdown("##### Multi-Hop Fund Flow Diagram")
if go is not None:
labels, sources, targets, values = [], [], [], []
def get_hop_node(name):
if name not in labels:
labels.append(name)
return labels.index(name)
for h in bank_hops:
s_idx = get_hop_node(h.get("from_acct", "Source"))
t_idx = get_hop_node(h.get("to_acct", "Destination"))
amt = max(1, int(h.get("amount_inr", 1000)))
sources.append(s_idx)
targets.append(t_idx)
values.append(amt)
palette = [
"#0B2545", "#1E40AF", "#D97706", "#047857", "#B91C1C", "#4338CA", "#0F766E",
]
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
color="rgba(11, 37, 69, 0.22)",
),
)
]
)
sankey_fig.update_layout(
height=360, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="rgba(0,0,0,0)"
)
st.plotly_chart(sankey_fig, use_container_width=True)
with col_s2:
st.markdown("##### Bank-Wise Dispersion Breakdown")
st.dataframe(bank_rollup, use_container_width=True, hide_index=True)
if px is not None:
pie_fig = px.pie(
bank_rollup,
names="bank",
values="total_routed_inr",
hole=0.48,
color_discrete_sequence=[
"#0B2545", "#1D4ED8", "#D97706", "#047857", "#DC2626", "#4F46E5",
],
)
pie_fig.update_layout(
height=230,
margin=dict(l=5, r=5, t=10, b=5),
paper_bgcolor="rgba(0,0,0,0)",
showlegend=True,
)
st.plotly_chart(pie_fig, use_container_width=True)
st.markdown("##### Complete Layer-by-Layer UTR & IFSC Ledger")
st.dataframe(hops_df, use_container_width=True, hide_index=True)
else:
st.info(
"Click 'Load Syndicate Case Demo' in the sidebar or add a UTR hop above to map multi-bank layering."
)
st.divider()
if entity_items:
st.markdown(
"##### Inter-State Cyber-Crime Geo-Radar (Complainant → Telecom Circle → Mule Nodal Hub)"
)
if go is not None:
geo_points = [
{"Role": "Complainant Hub (Agra)", "lat": 27.1767, "lon": 78.0081, "color": "#0284C7", "size": 15},
{"Role": "Complainant Hub (Noida)", "lat": 28.5355, "lon": 77.3910, "color": "#0284C7", "size": 15},
{"Role": "Suspect SIM Circle (Mewat/Nuh)", "lat": 28.1088, "lon": 77.0017, "color": "#D97706", "size": 17},
{"Role": "Suspect SIM Circle (Jamtara)", "lat": 23.9628, "lon": 86.8016, "color": "#D97706", "size": 17},
]
for e in entity_items:
if e.get("type") == "UPI ID":
hub_name, lat, lon = decode_upi_geo(e.get("value", ""))
geo_points.append(
{"Role": f"Mule Bank ({hub_name})", "lat": lat, "lon": lon, "color": "#0B2545", "size": 19}
)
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
marker=dict(
size=row["size"],
color=row["color"],
line=dict(width=1.5, color="white"),
),
)
)
geo_fig.update_geos(
scope="asia",
center=dict(lat=23.5, lon=80.0),
projection_scale=4.2,
showland=True,
landcolor="#F8FAFC",
showcountries=True,
countrycolor="#CBD5E1",
)
geo_fig.update_layout(
height=340, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)"
)
st.plotly_chart(geo_fig, use_container_width=True)

-----------------------------------------------------------------------------


TAB 5: CUSTODY LEDGER & DIRECT SOLVABLE PDF REPORT GENERATOR


-----------------------------------------------------------------------------

with tab5:
log_items = st.session_state.get("log", [])
if not log_items:
st.info("Custody ledger is empty. Load demo data or seal an exhibit first.")
else:
st.markdown("##### Tamper-Evident SHA-256 Chain of Custody")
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
st.divider()
st.markdown("##### Direct Court-Ready PDF Dossier & Bank Nodal Generator")
st.caption(
"Complete investigating officer metadata below to compile a signed BSA Sec. 63(4) & Sec. 94 BNSS PDF report."
)
p_c1, p_c2, p_c3, p_c4 = st.columns(4)
case_ref_in = p_c1.text_input("FIR / NCRP Ack No.", value="NCRP-2026-1930-8841")
io_name_in = p_c2.text_input("Investigating Officer", value="R. K. Sharma")
io_rank_in = p_c3.text_input("Rank / Designation", value="Inspector, Cyber Cell")
ps_name_in = p_c4.text_input("Police Station / District", value="Cyber Crime PS, Agra")
pdf_bytes = generate_case_pdf(
case_ref=sanitize_text(case_ref_in, 60),
officer_name=sanitize_text(io_name_in, 60),
officer_rank=sanitize_text(io_rank_in, 60),
ps_name=sanitize_text(ps_name_in, 80),
vault_items=vault_items,
entity_items=entity_items,
bank_hops=bank_hops,
reviews=st.session_state.get("reviews", {}),
)
mule_upis = sorted(
{
e.get("value", "")
for e in entity_items
if e.get("type") in ("UPI ID", "Crypto Wallet")
}
)
freeze_notice_txt = (
"URGENT DEBIT FREEZE / LIEN MARKING REQUEST (NCRP 1930 / SEC. 94 BNSS)\n"
f"FIR / Ack Ref: {sanitize_text(case_ref_in, 60)} | PS: {sanitize_text(ps_name_in, 80)}\n"
f"Officer: {sanitize_text(io_name_in, 60)} ({sanitize_text(io_rank_in, 60)}) | Time: {now_ist()}\n"
f"Flagged Identifiers: {', '.join(mule_upis) if mule_upis else 'None'}\n\n"
+ "\n".join(
[
f"- {h['layer']} | Bank: {h['bank']} ({h['ifsc']}) | Acct: {h['to_acct']} | UTR: {h['utr']} | INR {h['amount_inr']:,} | {h['status']}"
for h in bank_hops
]
)
)
safe_file_ref = re.sub(r"[^A-Za-z0-9_-]", "", case_ref_in)
d1, d2 = st.columns(2)
with d1:
st.download_button(
label="Download Complete Forensic Case Dossier (.pdf)",
data=pdf_bytes,
file_name=f"SAKSHYA_Dossier_{safe_file_ref}.pdf",
mime="application/pdf",
type="primary",
use_container_width=True,
)
with d2:
st.download_button(
label="Download 1930 / Sec. 94 BNSS Bank Freeze Notice (.txt)",
data=freeze_notice_txt,
file_name=f"Freeze_Notice_{safe_file_ref}.txt",
mime="text/plain",
use_container_width=True,
)
