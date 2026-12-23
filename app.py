import csv
import hashlib
import io
import json
import math
import os
import re
import struct
import wave
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd
import streamlit as st

try:
    import networkx as nx
except ImportError:
    nx = None

try:
    import plotly.graph_objects as go
except ImportError:
    go = None

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

try:
    import docx as python_docx
except ImportError:
    python_docx = None

try:
    import openpyxl
except ImportError:
    openpyxl = None

st.set_page_config(
    page_title="SAKSHYA | Offline Forensic & Trail Workbench",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))
TWO_STEP_PASSCODE = "202608"
STATE_SCHEMA_VERSION = "2026-12-23-v3"

TEXT_EXTENSIONS = {
    ".txt", ".log", ".csv", ".tsv", ".json", ".jsonl", ".xml",
    ".md", ".eml", ".html", ".htm", ".yaml", ".yml",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".wma"}

RISK_KEYWORDS = {
    "authority_impersonation": [
        "cbi", "rbi", "trai", "ed", "ncb", "cyber cell", "customs", "police",
        "supreme court", "warrant", "digital arrest", "inspector", "dcp",
    ],
    "urgency_coercion": [
        "immediately", "urgent", "turant", "abhi", "within 1 hour",
        "do not tell", "freeze", "suspend", "arrest", "penalty", "fine",
    ],
    "payment_transfer": [
        "transfer", "upi", "ifsc", "account", "neft", "rtgs", "imps",
        "pay", "fee", "refund", "usdt", "crypto", "wallet", "utr",
    ],
    "remote_access_it": [
        "anydesk", "teamviewer", "rustdesk", "quicksupport", "apk", "otp",
        "screen share", "remote access", "link click", "kyc update",
    ],
}

MAGIC_SIGNATURES = {
    b"%PDF": ".pdf",
    b"\x89PNG": ".png",
    b"\xff\xd8\xff": ".jpg",
    b"RIFF": ".wav",
    b"ID3": ".mp3",
    b"PK\x03\x04": ".zip_or_office",
}

PHONE_RE = re.compile(r"(?:\+91[\-\s]?)?[6-9]\d{9}")
UPI_RE = re.compile(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
AMOUNT_RE = re.compile(r"(?:Rs\.?|INR|₹)\s?[\d,]+(?:\.\d{1,2})?", flags=re.IGNORECASE)
WALLET_RE = re.compile(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b")
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
URL_RE = re.compile(r"https?://[^\s'\"<>]+", flags=re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")

FORENSIC_AUDIO_PROMPT = (
    "Investigation audio log. Terms: UPI, IFSC, UTR, OTP, account, transfer, "
    "warrant, customs, police, verification, refund."
)

DEFAULT_STATE: dict[str, Any] = {
    "schema_version": STATE_SCHEMA_VERSION,
    "log": [],
    "bank_hops": [],
    "pins": [],
    "resolved_files": [],
    "two_step_verified": False,
    "verified_officer": "",
    "tamper_demo": False,
}


def init_state(force_reset: bool = False) -> None:
    if force_reset or st.session_state.get("schema_version") != STATE_SCHEMA_VERSION:
        st.session_state.clear()
    for key, default_val in DEFAULT_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = [] if isinstance(default_val, list) else default_val


init_state(force_reset=False)


def clean_str(value: Any, fallback: str = "") -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return fallback
    cleaned = str(value).replace("'", "").strip()
    return cleaned if cleaned else fallback


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fmt_mmss(seconds: float) -> str:
    total_sec = max(0, int(seconds))
    return f"{total_sec // 60:02d}:{total_sec % 60:02d}"


def log_custody(actor: str, action: str, obj_id: str, details: str) -> None:
    log_list = st.session_state.setdefault("log", [])
    prev_hash = log_list[-1]["hash"] if log_list else "GENESIS"
    rec = {
        "event": {
            "actor": clean_str(actor, "OFFICER-01"),
            "action": clean_str(action, "ACTION"),
            "id": clean_str(obj_id, "OBJ"),
            "details": clean_str(details, ""),
            "time": now_ist(),
        },
        "prev_hash": prev_hash,
    }
    rec["hash"] = sha256_text(json.dumps(rec, sort_keys=True))
    log_list.append(rec)


def verify_chain() -> tuple[bool, str]:
    if st.session_state.get("tamper_demo", False):
        return False, "Simulated tamper alert on custody chain"
    prev = "GENESIS"
    for idx, block in enumerate(st.session_state.get("log", [])):
        if not all(k in block for k in ("event", "prev_hash", "hash")):
            continue
        payload = {"event": block["event"], "prev_hash": block["prev
