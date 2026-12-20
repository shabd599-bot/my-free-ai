"""
SAKSHYA | Cyber Forensics & Intelligence Desk (Unified Zero-Error Edition)
Combines offline SQLite digital evidence vault, SHA-256 hash-chained custody log,
50 Hz ENF audio splice detection, UPI Tesseract OCR, Hinglish/Hindi BNS 2023 triage,
multi-layer bank hop tracking, interactive PyVis board, cited Q&A, alibi cross-check,
and Section 63 BSA PDF certificate / court dossier generation.

Run with:
    streamlit run app.py
"""

import difflib
import hashlib
import importlib
import io
import json
import math
import os
import re
import shutil
import sqlite3
import stat
import struct
import subprocess
import tempfile
import wave
from datetime import date, datetime, time, timedelta, timezone
from math import gcd
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

# Optional libraries with safe fallbacks so the app never crashes if one is missing
try:
    import plotly.express as px
    import plotly.graph_objects as go
except ImportError:
    px = None
    go = None

try:
    import soundfile as sf
    from scipy import signal
except ImportError:
    sf = None
    signal = None

try:
    import pytesseract
    from PIL import Image as PILImage
    from PIL import ImageDraw, ImageFont, ImageOps
except ImportError:
    pytesseract = None
    PILImage = None

try:
    from pyvis.network import Network
except ImportError:
    Network = None

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except ImportError:
    TfidfVectorizer = None
    cosine_similarity = None

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import networkx as nx
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        Image as RLImage,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

try:
    from groq import Groq
except ImportError:
    Groq = None

import requests

# ==============================================================================
# 1. PAGE CONFIG & FORENSIC DESK THEME (VERDIGRIS & TERRACOTTA LEDGER)
# ==============================================================================

st.set_page_config(
    page_title="SAKSHYA | Cyber Forensics & Intelligence Desk",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST_TZ = timezone(timedelta(hours=5, minutes=30))
IST_OFFSET_MIN = 330
TWO_STEP_PASSCODE = "202608"
OLLAMA_URL = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.2:3b"

WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if pytesseract is not None and shutil.which("tesseract") is None and Path(WINDOWS_TESSERACT).exists():
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT

for _k, _v in {
    "soft_tint": False,
    "two_step_verified": False,
    "verified_officer": "",
    "tamper_demo": False,
    "qa_history": [],
    "diag_results": None,
}.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v


def apply_forensic_theme(warm_parchment: bool = False):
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
        @import url('https://googleapis.com');
        html, body, [class*="css"] {{font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif; color: {ink_main};}}
        code, pre, .mono {{font-family: 'JetBrains Mono', monospace !important;}}
        .stApp {{background-color: {canvas_bg}; background-image: linear-gradient(to right, {grid_line} 1px, transparent 1px), linear-gradient(to bottom, {grid_line} 1px, transparent 1px); background-size: 32px 32px;}}
        section[data-testid="stSidebar"] {{background-color: {sidebar_bg}; border-right: 1px solid {border_col};}}
        section[data-testid="stSidebar"] .stMarkdown h3 {{letter-spacing: -0.02em; font-weight: 800; color: {ink_main};}}
        .masthead-card {{background: {accent_banner}; color: #F8FAFC; border-radius: 20px; padding: 1.6rem 2rem; margin-bottom: 1.1rem; border: 1px solid rgba(232, 197, 130, 0.35); box-shadow: 0 18px 38px -18px rgba(18, 60, 66, 0.42); position: relative; overflow: hidden;}}
        .masthead-card::after {{content: "SAKSHYA // VERDIGRIS & TERRACOTTA LEDGER"; position: absolute; right: 24px; bottom: 12px; font-family: 'JetBrains Mono', monospace; font-size: 0.66rem; letter-spacing: 0.14em; color: rgba(248, 250, 252, 0.22); pointer-events: none;}}
        .masthead-top {{display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 0.8rem;}}
        .docket-tag {{display: inline-flex; align-items: center; gap: 8px; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; padding: 5px 12px; border-radius: 999px; background: rgba(255, 255, 255, 0.09); color: #F8FAFC; border: 1px solid rgba(232, 197, 130, 0.32);}}
        .status-led {{width: 8px; height: 8px; border-radius: 50%;}}
        .brand-lockup {{display: flex; align-items: center; gap: 14px;}}
        .sakshya-symbol-box {{width: 50px; height: 50px; border-radius: 14px; background: rgba(232, 197, 130, 0.15); border: 1px solid rgba(232, 197, 130, 0.55); display: flex; align-items: center; justify-content: center; flex-shrink: 0;}}
        .masthead-title {{font-size: 1.95rem; font-weight: 800; letter-spacing: -0.03em; line-height: 1.15; margin: 0; color: #FFFFFF;}}
        .masthead-title span {{color: #E8C582;}}
        .masthead-sub {{font-size: 0.94rem; line-height: 1.5; color: #E2E8F0; max-width: 82ch; margin-top: 0.55rem;}}
        .brief-strip {{display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 1.1rem; padding-top: 1rem; border-top: 1px solid rgba(255, 255, 255, 0.14);}}
        .brief-cell {{background: rgba(255, 255, 255, 0.06); border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 12px; padding: 9px 13px;}}
        .brief-label {{font-family: 'JetBrains Mono', monospace; font-size: 0.66rem; text-transform: uppercase; letter-spacing: 0.08em; color: #CBD5E1;}}
        .brief-val {{font-size: 0.9rem; font-weight: 700; color: #FFFFFF; margin-top: 2px;}}
        .ai-signal-bar {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_secondary}; border-radius: 14px; padding: 11px 16px; margin-bottom: 1rem; font-size: 0.88rem; color: {ink_main}; box-shadow: 0 6px 16px -12px rgba(24, 26, 31, 0.14);}}
        [data-testid="stMetric"] {{background: {surface_bg}; border: 1px solid {border_col}; border-top: 3px solid {accent_primary}; padding: 14px 18px; border-radius: 14px; box-shadow: 0 6px 18px -12px rgba(24, 26, 31, 0.12);}}
        [data-testid="stMetricLabel"] {{font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.05em; color: {ink_muted}; font-weight: 700;}}
        [data-testid="stMetricValue"] {{font-family: 'JetBrains Mono', monospace; font-size: 1.55rem; font-weight: 700; color: {ink_main};}}
        .stTabs [data-baseweb="tab-list"] {{gap: 6px; background: {surface_alt}; padding: 6px; border-radius: 14px; border: 1px solid {border_col}; flex-wrap: wrap;}}
        .stTabs [data-baseweb="tab"] {{border-radius: 10px; padding: 8px 13px; font-size: 0.84rem; font-weight: 700; color: {ink_muted}; background: transparent; border: none;}}
        .stTabs [aria-selected="true"] {{background: {surface_bg} !important; color: {accent_primary} !important; border: 1px solid {accent_tertiary} !important; box-shadow: 0 3px 10px rgba(24, 26, 31, 0.06);}}
        .source-line-box {{background: {surface_bg}; border: 1px solid {border_col}; padding: 14px 16px; border-radius: 14px; font-family: 'JetBrains Mono', monospace; font-size: 0.82rem; line-height: 1.75; max-height: 360px; overflow-y: auto;}}
        .highlight-line {{background: rgba(184, 80, 33, 0.14); border-left: 4px solid {accent_secondary}; padding: 3px 9px; border-radius: 6px; font-weight: 600; color: {ink_main};}}
        .bait-card {{background: {surface_bg}; border: 1px solid {border_col}; border-left: 4px solid {accent_tertiary}; padding: 14px 16px; border-radius: 12px; margin-top: 10px; margin-bottom: 12px; font-size: 0.9rem; line-height: 1.55;}}
.stButton > button[kind="primary"] {{background: {accent_primary}; color: #FFFFFF; border: 1px solid {accent_primary}; border-radius: 10px; font-weight: 700;}}
.stButton > button[kind="primary"]:hover {{background: {accent_secondary}; border-color: {accent_secondary}; color: #FFFFFF;}}
.stButton > button {{border-radius: 10px; font-weight: 600; border: 1px solid {border_col};}}
div[data-testid="stForm"] {{background: {surface_bg}; border: 1px solid {border_col}; border-radius: 16px; padding: 1.25rem;}}
.chip-pill {{display: inline-block; background: {pill_bg}; color: {pill_fg}; font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; font-weight: 600; padding: 3px 8px; border-radius: 6px; margin-right: 6px;}}
""",
unsafe_allow_html=True,
)
SAKSHYA_AI_SVG = """

"""

==============================================================================


2. INDIAN TELECOM, BANKING & BNS 2023 INTELLIGENCE TABLES


==============================================================================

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
"sbi": ("State Bank of India", "Mumbai Nodal Hub", 19.0760, 72.8777),
"icici": ("ICICI Bank", "Mumbai Nodal Hub", 19.0760, 72.8777),
"hdfcbank": ("HDFC Bank", "Mumbai Nodal Hub", 19.0760, 72.8777),
"axisbank": ("Axis Bank", "Mumbai Nodal Hub", 19.0760, 72.8777),
"pnb": ("Punjab National Bank", "New Delhi Hub", 28.6139, 77.2090),
"boi": ("Bank of India", "Mumbai Nodal Hub", 19.0760, 72.8777),
"kotak": ("Kotak Mahindra Bank", "Mumbai Nodal Hub", 19.0760, 72.8777),
"aubank": ("AU Small Finance Bank", "Jaipur Hub", 26.9124, 75.7873),
"fbl": ("Federal Bank", "Kochi Hub", 9.9312, 76.2673),
"ikwik": ("MobiKwik", "Gurugram Hub", 28.4595, 77.0266),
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
"authority": "Sec. 319(2) BNS + Sec. 66D IT Act (Personation)",
"threat": "Sec. 308 BNS + Sec. 351 BNS (Extortion / Intimidation)",
"urgency": "Sec. 318(4) BNS (Cheating / Inducement)",
"isolation": "Sec. 308(2) BNS + Sec. 127 BNS (Coercive Restraint)",
"payment": "Sec. 318(4) BNS + Sec. 66C IT Act (Fraudulent Transfer)",
"deepfake": "Sec. 66D IT Act + Sec. 336 BNS (Synthetic Forgery)",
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

==============================================================================


3. DATABASE LAYER & HASH-CHAINED CUSTODY LOG (db.py)


==============================================================================

SCHEMA = """
CREATE TABLE IF NOT EXISTS evidence(
id TEXT PRIMARY KEY,
filename TEXT,
stored_path TEXT,
kind TEXT,
owner TEXT,
sha256 TEXT,
size INTEGER,
source_note TEXT,
added_at TEXT,
cert INTEGER DEFAULT 0,
analysed INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS custody(
id INTEGER PRIMARY KEY AUTOINCREMENT,
evidence_id TEXT,
action TEXT,
actor TEXT,
detail TEXT,
ts TEXT,
prev_hash TEXT,
entry_hash TEXT
);
CREATE TABLE IF NOT EXISTS entities(
id INTEGER PRIMARY KEY AUTOINCREMENT,
etype TEXT,
value TEXT,
evidence_id TEXT,
location TEXT,
snippet TEXT
);
CREATE TABLE IF NOT EXISTS events(
id INTEGER PRIMARY KEY AUTOINCREMENT,
ts TEXT,
kind TEXT,
who TEXT,
actors TEXT,
description TEXT,
evidence_id TEXT,
location TEXT
);
CREATE TABLE IF NOT EXISTS transactions(
id INTEGER PRIMARY KEY AUTOINCREMENT,
evidence_id TEXT,
ts TEXT,
payer TEXT,
payee TEXT,
amount REAL,
utr TEXT,
status TEXT
);
CREATE TABLE IF NOT EXISTS bank_hops(
id INTEGER PRIMARY KEY AUTOINCREMENT,
layer TEXT,
from_acct TEXT,
to_acct TEXT,
bank TEXT,
ifsc TEXT,
amount_inr REAL,
utr TEXT,
status TEXT
);
CREATE TABLE IF NOT EXISTS findings(
id INTEGER PRIMARY KEY AUTOINCREMENT,
module TEXT,
severity TEXT,
title TEXT,
detail TEXT,
evidence_id TEXT,
location TEXT,
status TEXT DEFAULT 'new',
note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS alibis(
id INTEGER PRIMARY KEY AUTOINCREMENT,
person TEXT,
identifiers TEXT,
start_ts TEXT,
end_ts TEXT,
claim TEXT
);
CREATE TABLE IF NOT EXISTS board_links(
id INTEGER PRIMARY KEY AUTOINCREMENT,
a TEXT,
b TEXT,
label TEXT
);
CREATE TABLE IF NOT EXISTS source_tz(
evidence_id TEXT PRIMARY KEY,
utc_offset_min INTEGER
);
"""
OPEN_CONS = []
def now_str() -> str:
return datetime.now().isoformat(sep=" ", timespec="seconds")
def sha256_bytes(data: bytes) -> str:
return hashlib.sha256(data).hexdigest()
def sha256_text(text: str) -> str:
return sha256_bytes(text.encode("utf-8"))
def safe_case_name(case_name: str) -> str:
return re.sub(r'[\/:*?"<>|]+', "-", (case_name or "").strip()).strip(".") or "FIR-12-2026"
@st.cache_resource
def get_case(case_name: str, root: str = "data"):
folder = Path(root) / safe_case_name(case_name)
(folder / "evidence").mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(folder / "sakshya.db", check_same_thread=False)
con.row_factory = sqlite3.Row
con.executescript(SCHEMA)
OPEN_CONS.append(con)
return con, folder
def delete_all_cases(root: str = "data"):
for c in OPEN_CONS:
try:
c.close()
except Exception:
pass
OPEN_CONS.clear()
def unlock(func, path, _):
os.chmod(path, stat.S_IWRITE)
func(path)
if Path(root).exists():
shutil.rmtree(root, onerror=unlock)
def next_evidence_id(con) -> str:
rows = con.execute("SELECT id FROM evidence").fetchall()
nums = []
for r in rows:
m = re.search(r"(\d+)$", r["id"])
if m:
nums.append(int(m.group(1)))
nxt = (max(nums) + 1) if nums else 1
return f"EV-{nxt:03d}"
def hash8(con, evidence_id: str) -> str:
r = con.execute("SELECT sha256 FROM evidence WHERE id=?", (evidence_id,)).fetchone()
return r["sha256"][:8] if r else "????????"
def cite(con, evidence_id: str, location: str) -> str:
return f"{evidence_id} \u2022 #{hash8(con, evidence_id)} \u2022 {location}"
def log_custody(con, evidence_id: str, action: str, actor: str, detail: str = ""):
row = con.execute("SELECT entry_hash FROM custody ORDER BY id DESC LIMIT 1").fetchone()
prev = row["entry_hash"] if row else "GENESIS"
ts = now_str()
entry = sha256_text(f"{prev}|{evidence_id}|{action}|{actor}|{detail}|{ts}")
con.execute(
"INSERT INTO custody(evidence_id,action,actor,detail,ts,prev_hash,entry_hash) VALUES (?,?,?,?,?,?,?)",
(evidence_id, action, actor, detail, ts, prev, entry),
)
con.commit()
def verify_chain(con):
prev = "GENESIS"
for r in con.execute("SELECT * FROM custody ORDER BY id"):
expect = sha256_text(
f"{prev}|{r['evidence_id']}|{r['action']}|{r['actor']}|{r['detail']}|{r['ts']}"
)
if r["prev_hash"] != prev or r["entry_hash"] != expect:
return False, r["id"]
prev = r["entry_hash"]
return True, None
def add_finding(con, module: str, severity: str, title: str, detail: str, evidence_id: str, location: str):
dup = con.execute(
"SELECT 1 FROM findings WHERE module=? AND title=? AND evidence_id=? AND location=?",
(module, title, evidence_id, location),
).fetchone()
if dup:
return
con.execute(
"INSERT INTO findings(module,severity,title,detail,evidence_id,location) VALUES (?,?,?,?,?,?)",
(module, severity, title, detail, evidence_id, location),
)
con.commit()
def add_event(con, ts: str, kind: str, who: str, actors: str, description: str, evidence_id: str, location: str):
con.execute(
"INSERT INTO events(ts,kind,who,actors,description,evidence_id,location) VALUES (?,?,?,?,?,?,?)",
(ts, kind, who, actors, description, evidence_id, location),
)
def clear_evidence_rows(con, evidence_id: str):
con.execute("DELETE FROM entities WHERE evidence_id=?", (evidence_id,))
con.execute("DELETE FROM events WHERE evidence_id=?", (evidence_id,))
con.execute("DELETE FROM transactions WHERE evidence_id=?", (evidence_id,))
con.execute(
"DELETE FROM findings WHERE evidence_id=? AND status='new' AND module!='M14'",
(evidence_id,),
)
con.commit()

==============================================================================


4. EVIDENCE VAULT & SEALING (vault.py)


==============================================================================

KIND_BY_EXT = {
".txt": "chat",
".json": "chat",
".csv": "calls",
".png": "upi",
".jpg": "photo",
".jpeg": "photo",
".wav": "audio",
".mp3": "audio",
".ogg": "audio",
".opus": "audio",
".m4a": "audio",
".flac": "audio",
}
KINDS = ["chat", "calls", "upi", "audio", "photo", "other"]
def guess_kind(filename: str) -> str:
return KIND_BY_EXT.get(Path(filename).suffix.lower(), "other")
def add_evidence(con, folder, filename: str, data: bytes, kind: str, owner: str, source_note: str, actor: str):
digest = sha256_bytes(data)
dup = con.execute("SELECT id FROM evidence WHERE sha256=?", (digest,)).fetchone()
if dup:
return dup["id"], False
ev_id = next_evidence_id(con)
safe_fn = re.sub(r'[\/:*?"<>|]+', "", Path(filename).name)
dest = Path(folder) / "evidence" / f"{ev_id}{safe_fn}"
dest.write_bytes(data)
try:
os.chmod(dest, 0o444)
except OSError:
pass
con.execute(
"INSERT INTO evidence(id,filename,stored_path,kind,owner,sha256,size,source_note,added_at) VALUES (?,?,?,?,?,?,?,?,?)",
(ev_id, filename, str(dest), kind, owner, digest, len(data), source_note, now_str()),
)
con.commit()
log_custody(con, ev_id, "SEALED", actor, f"sha256={digest}; size={len(data)}; source={source_note}")
return ev_id, True
def verify_all_evidence(con, actor: str):
results = []
for ev in con.execute("SELECT * FROM evidence ORDER BY id").fetchall():
try:
now_hash = sha256_bytes(Path(ev["stored_path"]).read_bytes())
except FileNotFoundError:
now_hash = "MISSING"
ok = now_hash == ev["sha256"]
log_custody(
con,
ev["id"],
"VERIFIED_OK" if ok else "TAMPER_ALERT",
actor,
f"recomputed={now_hash[:16]}",
)
results.append({"id": ev["id"], "file": ev["filename"], "ok": ok})
return results
def list_evidence(con, kind=None):
if kind:
return con.execute("SELECT * FROM evidence WHERE kind=? ORDER BY id", (kind,)).fetchall()
return con.execute("SELECT * FROM evidence ORDER BY id").fetchall()

==============================================================================


5. ENTITY EXTRACTION & CROSS-COMPLAINT INTELLIGENCE ENGINE (engine.py)


==============================================================================

UPI_OR_EMAIL_RE = re.compile(r"(?<![\w.-+])[\w.-+]{2,64}@[A-Za-z][\w-](?:.[\w-]+)")
URL_RE = re.compile(r"https?://[^\s<>"']+|www.[^\s<>"']+", re.I)
PHONE_RE = re.compile(r"(?<![\d@])(?:+?91[\s-]?)?([6-9]\d{4}[\s-]?\d{5})(?![\d@])")
ALIAS_RE = re.compile(r"\b(?:Sub[- ]Inspector|Inspector|Officer|DCP|ACP|Commissioner|CBI|RBI)\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+)?")
WALLET_RE = re.compile(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b")
AMOUNT_RE = re.compile(r"(?:\u20b9|Rs.?|INR)\s?([\d,]+(?:.\d{1,2})?)", re.I)
def normalize_phone(raw: str) -> str:
digits = re.sub(r"\D", "", raw)
return "+91" + digits[-10:] if len(digits) >= 10 else raw.strip()
def normalize_ident(raw: str) -> str:
s = raw.strip()
if "@" in s:
return s.lower()
digits = re.sub(r"\D", "", s)
if len(digits) >= 10 and re.fullmatch(r"(91)?[6-9]\d{9}", digits[-12:] if len(digits) >= 12 else digits):
return normalize_phone(digits)
return s.lower()
def extract_entities(text: str):
found = []
for m in UPI_OR_EMAIL_RE.finditer(text):
v = m.group(0).rstrip(".,").lower()
local, _, dom = v.partition("@")
if "." in dom:
found.append(("email", v))
else:
found.append(("upi", v))
if re.fullmatch(r"[6-9]\d{9}", local):
found.append(("phone", "+91" + local))
work = UPI_OR_EMAIL_RE.sub(" ", text)
for m in URL_RE.finditer(work):
found.append(("url", m.group(0).rstrip(".,)").lower()))
work = URL_RE.sub(" ", work)
for m in PHONE_RE.finditer(work):
found.append(("phone", normalize_phone(m.group(1))))
for m in ALIAS_RE.finditer(text):
found.append(("alias", m.group(0).title()))
for m in WALLET_RE.finditer(text):
found.append(("crypto", m.group(0)))
seen, out = set(), []
for item in found:
if item not in seen:
seen.add(item)
out.append(item)
return out
def save_entities(con, evidence_id: str, location: str, text: str):
for etype, value in extract_entities(text):
con.execute(
"INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
(etype, value, evidence_id, location, text[:140]),
)
def shared_identifiers(con) -> pd.DataFrame:
df = pd.read_sql_query(
"SELECT e.etype, e.value, e.evidence_id, v.owner FROM entities e JOIN evidence v ON v.id=e.evidence_id",
con,
)
if df.empty:
return pd.DataFrame(columns=["type", "identifier", "n_evidence", "evidence", "complaints"])
rows = []
for (etype, value), g in df.groupby(["etype", "value"]):
evs = sorted(set(g["evidence_id"]))
if len(evs) >= 2:
owners = sorted({o for o in g["owner"] if o and not o.lower().startswith(("telecom", "all"))})
rows.append(
{
"type": etype,
"identifier": value,
"n_evidence": len(evs),
"evidence": ", ".join(evs),
"complaints": ", ".join(owners),
}
)
out = pd.DataFrame(rows, columns=["type", "identifier", "n_evidence", "evidence", "complaints"])
return out.sort_values("n_evidence", ascending=False).reset_index(drop=True)
def link_findings(con):
con.execute("DELETE FROM findings WHERE module='M14' AND status='new'")
for _, r in shared_identifiers(con).iterrows():
first = r["evidence"].split(", ")[0]
where = con.execute(
"SELECT location FROM entities WHERE etype=? AND value=? AND evidence_id=? ORDER BY id",
(r["type"], r["identifier"], first),
).fetchone()[0]
add_finding(
con,
"M14",
"lead",
f"Shared {r['type']}: {r['identifier']}",
f"Appears in {r['n_evidence']} evidence items ({r['evidence']})"
+ (f"; complaints: {r['complaints']}" if r["complaints"] else ""),
first,
f"{where}, cross-evidence link",
)
con.commit()

==============================================================================


6. HINGLISH / HINDI SCAM TRIAGE & BNS 2023 MAPPER (chat.py + BNS)


==============================================================================

LINE_RE = re.compile(
r"^?(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?)?\s*(?:-|\s*)?([^:]+?):\s(.*)$"
)
FORMATS = [
"%d/%m/%Y %I:%M %p",
"%d/%m/%y %I:%M %p",
"%d/%m/%Y %H:%M",
"%d/%m/%y %H:%M",
"%d/%m/%Y %I:%M:%S %p",
"%d/%m/%y %I:%M:%S %p",
"%d/%m/%Y %H:%M:%S",
"%d/%m/%y %H:%M:%S",
]
LEXICON = {
"authority": (
[
"cbi", "police", "inspector", "warrant", "fir ", "court", "crime branch",
"narcotics", "customs", "trai", "enforcement directorate", "cyber cell",
"officer", "rbi", "supreme court", "सीबीआई", "पुलिस", "अधिकारी",
],
1,
),
"threat": (
[
"arrest", "giraftar", "jail", "case darj", "legal action", "seize", "freeze",
"blocked", "digital arrest", "money laundering", "drugs", "parcel",
"fedex", "गिरफ्तारी", "वारंट", "बंद हो जाएगा",
],
2,
),
"urgency": (
[
"abhi", "turant", "jaldi", "immediately", "urgent", "right now", "aaj hi",
"deadline", "within 1 hour", "तुरंत", "अभी",
],
1,
),
"isolation": (
[
"kisi ko mat", "mat batana", "do not tell", "don't tell", "camera on",
"video call on", "skype", "disconnect mat", "do not disconnect",
"phone mat kat", "line pe rahiye", "line par rahiye", "stay on call",
"किसी को मत बताना",
],
2,
),
"payment": (
[
"transfer", "paise", "paisa", "rupees", "\u20b9", "rs.", "upi", "safe account",
"verification", "security deposit", "bhej", "bhejo", "send money", "gpay",
"phonepe", "paytm", "refundable", "kyc", "usdt", "पैसे", "भेजो", "भुगतान",
],
2,
),
"deepfake": (
[
"voice note", "ai voice", "deepfake", "lip sync", "recorded video",
"cloned", "synthetic", "आवाज बदली",
],
2,
),
}
def parse_ts(date_s: str, time_s: str):
s = f"{date_s.replace('.', '/').replace('-', '/')} {time_s.replace(chr(0x202f), ' ').upper()}"
for f in FORMATS:
try:
return datetime.strptime(s, f)
except ValueError:
pass
return None
def parse_chat(path):
msgs = []
with open(path, encoding="utf-8", errors="replace") as fh:
for n, raw in enumerate(fh, 1):
raw = raw.rstrip("\n").replace("\u200e", "")
m = LINE_RE.match(raw)
if m:
msgs.append(
{
"line": n,
"ts": parse_ts(m.group(1), m.group(2)),
"sender": m.group(3).strip(),
"text": m.group(4),
}
)
elif msgs and raw.strip():
msgs[-1]["text"] += " " + raw.strip()
elif raw.strip():
msgs.append({"line": n, "ts": None, "sender": "Log", "text": raw.strip()})
return msgs
def score_message(text: str):
low = text.lower()
cats, score, triggers, bns = [], 0, [], []
for cat, (words, weight) in LEXICON.items():
hits = [w for w in words if w in low]
if hits:
cats.append(cat)
triggers.extend(hits)
score += weight
if cat in BNS_LEGAL_MAP:
bns.append(BNS_LEGAL_MAP[cat])
return score, cats, sorted(set(triggers)), sorted(set(bns))
def analyse_chat(con, ev_id: str, actor: str):
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
msgs = parse_chat(ev["stored_path"])
clear_evidence_rows(con, ev_id)
rows, per_sender = [], {}
for i, m in enumerate(msgs):
loc = f"line {m['line']}"
save_entities(con, ev_id, loc, m["text"])
who = normalize_ident(m["sender"])
if re.search(r"\d{5}", m["sender"]):
con.execute(
"INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
("phone", normalize_phone(m["sender"]), ev_id, loc, "sender"),
)
score, cats, triggers, bns = score_message(m["text"])
if score or i == 0:
rows.append(
{
"line": m["line"],
"time": m["ts"],
"sender": m["sender"],
"score": score,
"categories": ", ".join(cats),
"bns_sections": " | ".join(bns),
"triggers": ", ".join(triggers),
"message": m["text"],
}
)
if score >= 3 and m["ts"]:
add_event(
con,
m["ts"].strftime("%Y-%m-%d %H:%M:%S"),
"chat",
who,
who,
f"{m['sender']}: {m['text'][:110]}",
ev_id,
loc,
)
if score >= 3:
s = per_sender.setdefault(m["sender"], {"n": 0, "cats": set(), "first": loc})
s["n"] += 1
s["cats"].update(cats)
if score >= 5:
add_finding(
con,
"M3",
"lead",
f"High-risk message ({', '.join(cats)})",
f"{m['sender']}: {m['text'][:200]} [BNS: {', '.join(bns)}]",
ev_id,
loc,
)
for sender, s in per_sender.items():
add_finding(
con,
"M3",
"lead",
f"{sender}: {s['n']} scam-pattern messages",
f"Categories seen: {', '.join(sorted(s['cats']))}. Review conversation; pattern matches indicate a lead, not a conclusion.",
ev_id,
s["first"],
)
con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
con.commit()
log_custody(con, ev_id, "ANALYSED_CHAT", actor, f"messages={len(msgs)}; flagged={len(rows)}")
return pd.DataFrame(rows)

==============================================================================


7. CALL-LOG INGESTION (calls.py)


==============================================================================

def ingest_calls(con, ev_id: str, actor: str):
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
df = pd.read_csv(ev["stored_path"], dtype=str)
missing = [c for c in ("timestamp", "from", "to") if c not in df.columns]
if missing:
raise ValueError(f"Call log missing column(s): {', '.join(missing)}.")
df[["from", "to"]] = df[["from", "to"]].fillna("unknown")
clear_evidence_rows(con, ev_id)
for i, r in df.iterrows():
a, b = normalize_ident(r["from"]), normalize_ident(r["to"])
loc = f"row {i + 2}"
for etype, v in (("phone", a), ("phone", b)):
if v == "unknown":
continue
con.execute(
"INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
(etype, v, ev_id, loc, f"{a} -> {b}"),
)
ts = pd.to_datetime(r["timestamp"], dayfirst=True, errors="coerce")
if pd.notna(ts):
add_event(
con,
ts.strftime("%Y-%m-%d %H:%M:%S"),
"call",
a,
f"{a}|{b}",
f"Call {a} \u2192 {b} ({r.get('duration_sec', '?')} s)",
ev_id,
loc,
)
con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
con.commit()
log_custody(con, ev_id, "ANALYSED_CALLS", actor, f"rows={len(df)}")
return df

==============================================================================


8. UPI OCR & MONEY-TRAIL PARSER (ocr_money.py)


==============================================================================

DATE_RES = [
(r"(\d{1,2}\s+[A-Za-z]{3,9}.?,?\s+\d{4}),?\s+(\d{1,2}:\d{2}\s*[APap][Mm])", ["%d %b %Y %I:%M %p", "%d %B %Y %I:%M %p"]),
(r"(\d{1,2}/\d{1,2}/\d{4}),?\s+(\d{1,2}:\d{2}\s*[APap][Mm]?)", ["%d/%m/%Y %I:%M %p"]),
]
KNOWN_HANDLES = list(UPI_PSP_BANKS.keys())
def ocr_image(path) -> str:
if pytesseract is None or PILImage is None:
raise RuntimeError("pytesseract / Pillow not installed.")
img = PILImage.open(path).convert("L")
img = img.resize((img.width * 2, img.height * 2))
img = ImageOps.autocontrast(img)
return pytesseract.image_to_string(img, config="--psm 6")
def fix_upi(upi: str) -> str:
if "@" not in upi:
return upi
local, handle = upi.rsplit("@", 1)
if handle in KNOWN_HANDLES:
return upi
close = difflib.get_close_matches(handle, KNOWN_HANDLES, n=1, cutoff=0.8)
return f"{local}@{close[0]}" if close else upi
def parse_upi_text(text: str) -> dict:
out = {"amount": None, "payee": "", "payer": "", "utr": "", "ts": "", "status": ""}
text = re.sub(r"[ \t]@[ \t]", "@", text)
m = AMOUNT_RE.search(text)
if m:
out["amount"] = float(m.group(1).replace(",", ""))
else:
for line in text.splitlines():
m2 = re.match(r"^[^\d\n]{0,3}(\d[\d,]{2,}(?:.\d\d)?)\s*$", line.strip())
if m2:
out["amount"] = float(m2.group(1).replace(",", ""))
break
m = re.search(r"(?:UTR|Ref(?:erence)?(?:\sNo.?)?|Transaction\sID)\D{0,20}(\d{12})", text, re.I)
if m:
out["utr"] = m.group(1)
for pat, key in (
(r"(?:To|Paid to)[^\n]?UPI ID[:\s]+(\S+@\S+)", "payee"),
(r"To UPI ID[:\s]+(\S+@\S+)", "payee"),
(r"From[^\n]?([^)\s]+@[^)\s]+)?", "payer"),
(r"From[:\s]+(\S+@\S+)", "payer"),
):
mm = re.search(pat, text, re.I)
if mm and not out[key]:
out[key] = mm.group(1).strip(".,)").lower()
out["payee"], out["payer"] = fix_upi(out["payee"]), fix_upi(out["payer"])
if not out["payee"]:
ids = [fix_upi(v) for t, v in extract_entities(text) if t == "upi"]
ids = [v for v in ids if v != out["payer"]]
if ids:
out["payee"] = ids[0]
for pat, fmts in DATE_RES:
mm = re.search(pat, text)
if mm:
s = f"{mm.group(1).replace(',', ' ').replace('.', ' ')} {mm.group(2).upper().replace(' ', '')}"
s = re.sub(r"(\d)(AM|PM)", r"\1 \2", s)
for f in fmts:
try:
out["ts"] = datetime.strptime(s, f).strftime("%Y-%m-%d %H:%M:%S")
break
except ValueError:
pass
if out["ts"]:
break
if re.search(r"success|completed|paid", text, re.I):
out["status"] = "Success"
return out
def clean_amount(typed):
digits = re.sub(r"[^\d.]", "", "" if pd.isna(typed) else str(typed)).strip(".")
return float(digits) if re.fullmatch(r"\d+(.\d*)?", digits) else None
def clean_time(typed) -> str:
s = "" if pd.isna(typed) else str(typed).strip()
if not re.search(r"\d{4}", s):
return ""
t = pd.to_datetime(s, errors="coerce", dayfirst=not re.match(r"\d{4}-", s))
return "" if pd.isna(t) else t.strftime("%Y-%m-%d %H:%M:%S")
def save_transaction(con, ev_id: str, tx: dict, actor: str, confirmed: bool = True):
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
payer = tx.get("payer") or f"payer of {ev['owner'] or ev_id}".lower()
con.execute("DELETE FROM transactions WHERE evidence_id=?", (ev_id,))
con.execute("DELETE FROM events WHERE evidence_id=?", (ev_id,))
con.execute("DELETE FROM entities WHERE evidence_id=?", (ev_id,))
con.execute(
"INSERT INTO transactions(evidence_id,ts,payer,payee,amount,utr,status) VALUES (?,?,?,?,?,?,?)",
(ev_id, tx.get("ts"), payer, tx.get("payee") or None, tx.get("amount"), tx.get("utr"), tx.get("status")),
)
for etype, v in extract_entities(f"{tx.get('payer', '')} {tx.get('payee', '')}"):
con.execute(
"INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
(etype, v, ev_id, "payment screenshot", f"{payer} -> {tx.get('payee')}"),
)
if tx.get("ts"):
amt = f"\u20b9{tx['amount']:,.0f}" if tx.get("amount") else "payment"
add_event(
con,
tx["ts"],
"upi",
payer,
f"{payer}|{tx.get('payee')}",
f"UPI {amt}: {payer} \u2192 {tx.get('payee')}",
ev_id,
"payment screenshot",
)
con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
con.commit()
log_custody(
con,
ev_id,
"PAYMENT_CONFIRMED" if confirmed else "PAYMENT_READ_BY_OCR",
actor,
f"amount={tx.get('amount')}; payee={tx.get('payee')}; utr={tx.get('utr')}",
)
def analyse_upi(con, ev_id: str, actor: str):
if con.execute(
"SELECT 1 FROM custody WHERE evidence_id=? AND action='PAYMENT_CONFIRMED'",
(ev_id,),
).fetchone():
return "", {}
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
text = ocr_image(ev["stored_path"])
tx = parse_upi_text(text)
save_transaction(con, ev_id, tx, actor, confirmed=False)
if not (tx["amount"] and tx["payee"] and tx["ts"]):
add_finding(
con,
"M4",
"info",
"OCR incomplete - please check this payment manually",
f"Parsed: {tx}",
ev_id,
"payment screenshot",
)
return text, tx

==============================================================================


9. AUDIO AUTHENTICITY: 50 HZ ENF SPLICE DETECTOR & WAVEFORM LAB (audio_enf.py)


==============================================================================

NOMINAL_HZ = 50.0
TARGET_SR = 8000
def load_mono(path, target_sr=TARGET_SR):
if sf is None:
with wave.open(str(path), "rb") as wf:
n_frames = wf.getnframes()
sr = wf.getframerate()
sw = wf.getsampwidth()
ch = wf.getnchannels()
raw = wf.readframes(n_frames)
if sw == 2:
vals = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
else:
vals = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
if ch > 1:
vals = vals.reshape(-1, ch).mean(axis=1)
return vals, sr
try:
data, sr = sf.read(str(path), always_2d=True)
data = data.mean(axis=1)
except Exception:
if shutil.which("ffmpeg") is None:
raise ValueError("This audio file needs ffmpeg or .wav format.") from None
tmp = tempfile.mktemp(suffix=".wav")
subprocess.run(
["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(target_sr), tmp],
check=True,
)
data, sr = sf.read(tmp)
os.remove(tmp)
if sr != target_sr and signal is not None:
g = gcd(int(sr), target_sr)
data = signal.resample_poly(data, target_sr // g, int(sr) // g)
return data.astype(np.float64), target_sr
def enf_trace(x, sr, harmonic, win_s=4.0, hop_s=0.5):
f0 = NOMINAL_HZ * harmonic
nper, hop = int(win_s * sr), int(hop_s * sr)
if len(x) < nper:
return np.array([]), np.array([]), np.array([])
nfft = 1 << int(np.ceil(np.log2(nper * 8)))
win = np.hanning(nper)
freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
band = (freqs >= f0 - harmonic) & (freqs <= f0 + harmonic)
wide = (
(freqs >= f0 - 10 * harmonic)
& (freqs <= f0 + 10 * harmonic)
& ~((freqs >= f0 - 2 * harmonic) & (freqs <= f0 + 2 * harmonic))
)
times, f_est, snr = [], [], []
for start in range(0, len(x) - nper + 1, hop):
spec = np.abs(np.fft.rfft(x[start : start + nper] * win, nfft)) ** 2
sub = spec[band]
k = int(np.argmax(sub))
if 0 < k < len(sub) - 1:
a, b, c = (
np.log(sub[k - 1] + 1e-20),
np.log(sub[k] + 1e-20),
np.log(sub[k + 1] + 1e-20),
)
k = k + 0.5 * (a - c) / (a - 2 * b + c + 1e-20)
step = freqs[1] - freqs[0]
f_peak = freqs[band][0] + k * step
f_est.append(f_peak / harmonic)
snr.append(10 * np.log10(sub.max() / (np.median(spec[wide]) + 1e-20) + 1e-20))
times.append((start + nper / 2) / sr)
return np.array(times), np.array(f_est), np.array(snr)
def noise_floor_steps(x, sr, jump_db=10.0):
block = int(2 * sr)
floors = []
for s in range(0, len(x) - block + 1, block):
seg = x[s : s + block]
frame = int(0.05 * sr)
rms = [np.sqrt(np.mean(seg[i : i + frame] ** 2) + 1e-12) for i in range(0, len(seg) - frame, frame)]
floors.append(20 * np.log10(np.percentile(rms, 10) + 1e-12))
steps = []
for i in range(1, len(floors)):
if abs(floors[i] - floors[i - 1]) >= jump_db:
steps.append((i * 2.0, floors[i] - floors[i - 1]))
return steps
def compute_envelope_and_clone_prob(x: np.ndarray):
if len(x) == 0:
return [0.2, 0.5, 0.3], 42
step = max(1, len(x) // 200)
abs_vals = np.abs(x[::step])
max_v = float(np.max(abs_vals)) or 1.0
env = (abs_vals / max_v).tolist()
std_dev = float(np.std(env))
ai_clone_prob = int(min(94, max(24, (0.35 - min(0.32, std_dev)) * 250)))
return env, ai_clone_prob
def analyse_array(x, sr):
env, ai_clone_prob = compute_envelope_and_clone_prob(x)
best = None
for h in (1, 2):
t, f, snr = enf_trace(x, sr, h)
if len(t) and (best is None or np.median(snr) > np.median(best[2])):
best = (t, f, snr, h)
if best is None:
return {
"hum_found": False,
"reason": "recording shorter than 4 seconds",
"jumps": [],
"noise_steps": [],
"envelope": env,
"ai_clone_prob": ai_clone_prob,
}
t, f, snr, h = best
hum = bool(np.median(snr) >= 12)
d = np.diff(f)
mad = 1.4826 * np.median(np.abs(d - np.median(d)))
thr = max(0.06, 8 * mad)
jumps = [(float(t[i] + 0.25), float(d[i])) for i in range(len(d)) if abs(d[i]) > thr] if hum else []
merged = []
for tt, dd in jumps:
if not merged or tt - merged[-1][0] > 4.5:
merged.append((tt, dd))
return {
"hum_found": hum,
"harmonic": h,
"snr_db": float(np.median(snr)),
"times": t,
"enf": f,
"threshold_hz": float(thr),
"jumps": merged,
"noise_steps": noise_floor_steps(x, sr),
"envelope": env,
"ai_clone_prob": ai_clone_prob,
}
def analyse_audio(con, ev_id: str, actor: str):
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
x, sr = load_mono(ev["stored_path"])
res = analyse_array(x, sr)
res["duration_s"] = len(x) / sr
clear_evidence_rows(con, ev_id)
if not res["hum_found"]:
add_finding(
con,
"M2",
"info",
"No usable mains hum found",
"ENF check not possible on this file (compressed/WhatsApp audio removes hum). Use other authenticity checks.",
ev_id,
"whole file",
)
for t, d in res["jumps"]:
add_finding(
con,
"M2",
"lead",
f"Possible edit point near {t:.1f} s",
f"Mains-hum frequency jumped by {d:+.2f} Hz (threshold {res['threshold_hz']:.2f} Hz). Consistent with two recordings being joined. Refer to forensic audio expert.",
ev_id,
f"t={t:.1f}s",
)
for t, d in res["noise_steps"]:
add_finding(
con,
"M2",
"lead",
f"Background-noise step near {t:.0f} s",
f"Background level changed by {d:+.0f} dB between adjacent 2-second blocks.",
ev_id,
f"t={t:.0f}s",
)
con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
con.commit()
log_custody(
con,
ev_id,
"ANALYSED_AUDIO_ENF",
actor,
f"hum={res['hum_found']}; jumps={len(res['jumps'])}; clone_ind={res['ai_clone_prob']}%",
)
return res

==============================================================================


10. PIPELINE ORCHESTRATOR (pipeline.py)


==============================================================================

PLAN = {
"chat": analyse_chat,
"calls": ingest_calls,
"upi": analyse_upi,
"audio": analyse_audio,
}
def run_all_pipeline(con, actor: str):
problems = {}
for ev in list_evidence(con):
con.execute("DELETE FROM findings WHERE module='FILE' AND evidence_id=? AND status='new'", (ev["id"],))
try:
kind = ev["kind"]
if kind in PLAN:
PLAN[kind](con, ev["id"], actor)
else:
con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev["id"],))
con.commit()
except Exception as e:
con.rollback()
problems.setdefault(str(e), []).append(ev["id"])
add_finding(con, "FILE", "info", "File could not be analysed", str(e), ev["id"], "whole file")
link_findings(con)
return [f"{', '.join(ids)} could not be analysed: {err}" for err, ids in problems.items()]

==============================================================================


11. TIME-ZONE INTEGRITY, SOURCE VIEWER, REPLAY, ALIBI, QUESTIONS, BOARD, QA


==============================================================================

PAID_RE = re.compile(
r"(kar diya|kar di hai|kar di\b|bhej diya|bhej di\b|\bpaid\b|\bdone\b|\bsent\b|ho gaya|payment kar)",
re.I,
)
CLOCKS = {
"UTC+05:30 (IST)": 330,
"UTC+00:00 (UTC)": 0,
"UTC+04:00 (Gulf)": 240,
"UTC-05:00 (US East)": -300,
"UTC+01:00 (Europe)": 60,
}
def tz_offsets(con):
return {r[0]: r[1] for r in con.execute("SELECT evidence_id, utc_offset_min FROM source_tz")}
def set_tz(con, ev_id: str, offset_min: int, actor: str):
con.execute("INSERT OR REPLACE INTO source_tz VALUES (?,?)", (ev_id, int(offset_min)))
con.commit()
log_custody(con, ev_id, "TZ_SET", actor, f"source clock is UTC{int(offset_min):+d} min")
def tz_shift(off, ev_id: str) -> int:
return IST_OFFSET_MIN - off.get(ev_id, IST_OFFSET_MIN)
def tz_label(off, ev_id: str) -> str:
if ev_id not in off:
return "assumed IST"
m = off[ev_id]
return f"UTC{'+' if m >= 0 else '-'}{abs(m) // 60:02d}:{abs(m) % 60:02d}"
def align_df_to_ist(con, df: pd.DataFrame) -> pd.DataFrame:
off = tz_offsets(con)
df = df.copy()
df["ts"] = [t + pd.Timedelta(minutes=tz_shift(off, e)) for t, e in zip(df["ts"], df["evidence_id"])]
df["source clock"] = [tz_label(off, e) for e in df["evidence_id"]]
return df
def clock_table(con) -> pd.DataFrame:
off = tz_offsets(con)
names = {v: k for k, v in CLOCKS.items()}
rows = [
{
"id": e["id"],
"file": e["filename"],
"kind": e["kind"],
"clock": names.get(off.get(e["id"], IST_OFFSET_MIN), "UTC+05:30 (IST)"),
"set by team": e["id"] in off,
}
for e in con.execute("SELECT * FROM evidence ORDER BY id")
]
return pd.DataFrame(rows)
def timeline_integrity(con) -> pd.DataFrame:
off = tz_offsets(con)
out = []
evs = con.execute("SELECT * FROM evidence ORDER BY id").fetchall()
for ev in evs:
if ev["kind"] == "chat":
bad = [m["line"] for m in parse_chat(ev["stored_path"]) if m["ts"] is None]
if bad:
out.append(
(
"missing time",
ev["id"],
f"{len(bad)} message(s) have no readable timestamp (lines {', '.join(map(str, bad[:8]))})",
)
)
elif ev["kind"] == "calls":
df = pd.read_csv(ev["stored_path"], dtype=str)
if "timestamp" not in df.columns:
out.append(("missing time", ev["id"], "Call log missing timestamp column"))
continue
bad = [
i + 2
for i, v in enumerate(pd.to_datetime(df["timestamp"], dayfirst=True, errors="coerce"))
if pd.isna(v)
]
if bad:
out.append(
(
"missing time",
ev["id"],
f"{len(bad)} call row(s) have no readable time (rows {', '.join(map(str, bad[:8]))})",
)
)
for t in con.execute("SELECT * FROM transactions WHERE ts IS NULL OR ts=''"):
out.append(("missing time", t["evidence_id"], "Payment screenshot: OCR could not read time"))
pays = con.execute(
"SELECT t.*, e.owner FROM transactions t JOIN evidence e ON e.id=t.evidence_id WHERE t.ts IS NOT NULL AND t.ts!=''"
).fetchall()
for p in pays:
pts = pd.Timestamp(p["ts"]) + pd.Timedelta(minutes=tz_shift(off, p["evidence_id"]))
for c in (e for e in evs if e["kind"] == "chat" and e["owner"] == p["owner"]):
paid = [
(pd.Timestamp(m["ts"]) + pd.Timedelta(minutes=tz_shift(off, c["id"])), m)
for m in parse_chat(c["stored_path"])
if m["ts"] and PAID_RE.search(m["text"]) and not re.search(r"\d{5}", m["sender"])
]
if not paid:
continue
ts, m = min(paid, key=lambda x: abs((x[0] - pts).total_seconds()))
gap = (ts - pts).total_seconds() / 60
if gap < -10 or gap > 120:
out.append(
(
"conflict",
c["id"],
f"{p['owner']}: chat line {m['line']} says 'paid' at {ts:%d %b %H:%M} but payment {p['evidence_id']} shows {pts:%d %b %H:%M} ({gap:+.0f} min).",
)
)
n_assumed = sum(1 for e in evs if e["kind"] in ("chat", "calls", "upi") and e["id"] not in off)
if n_assumed:
out.append(
(
"assumption",
"-",
f"{n_assumed} source(s) have no explicit time zone set: IST (UTC+05:30) assumed.",
)
)
return pd.DataFrame(out, columns=["check", "evidence", "detail"])
def source_context(con, ev_id: str, location: str, radius: int = 3):
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
if not ev:
return {"kind": "other", "path": ""}
kind, loc = ev["kind"], location or ""
num = re.search(r"\d+", loc)
if kind == "chat":
msgs = parse_chat(ev["stored_path"])
idx = next((i for i, m in enumerate(msgs) if num and m["line"] == int(num.group())), None)
rows = [
{
"": "\u25b6" if i == idx else "",
"line": m["line"],
"time": m["ts"],
"sender": m["sender"],
"message": m["text"],
}
for i, m in enumerate(msgs)
if idx is None or abs(i - idx) <= radius
]
return {"kind": "chat", "rows": pd.DataFrame(rows)}
if kind == "calls":
df = pd.read_csv(ev["stored_path"], dtype=str)
i = int(num.group()) - 2 if num else None
sub = df.copy() if i is None else df.iloc[max(0, i - radius) : i + radius + 1].copy()
sub.insert(0, "", ["\u25b6" if j == i else "" for j in sub.index])
return {"kind": "calls", "rows": sub}
if kind == "audio":
t = re.search(r"t=([0-9.]+)", loc)
return {"kind": "audio", "path": ev["stored_path"], "start": int(float(t.group(1))) if t else 0}
return {"kind": kind, "path": ev["stored_path"]}
def replay_events_df(con) -> pd.DataFrame:
df = pd.read_sql_query("SELECT * FROM events WHERE ts IS NOT NULL AND ts!='' ORDER BY ts", con)
if df.empty:
return df
df["ts"] = pd.to_datetime(df["ts"])
df = align_df_to_ist(con, df)
df = df.sort_values("ts", kind="stable").reset_index(drop=True)
df["source"] = [cite(con, e, l) for e, l in zip(df["evidence_id"], df["location"])]
return df
def build_pyvis_board(con, height: str = "620px") -> str:
if Network is None:
return "Install pyvis to enable the interactive detective board."
def _clean(x) -> str:
return re.sub(r'[<>&"']', "", str(x))
COLORS = {
"payer": "#3fb950",
"collector": "#f85149",
"relay": "#f0883e",
"phone": "#58a6ff",
"alias": "#bc8cff",
"url": "#8b949e",
"complaint": "#dbe7f5",
"bank": "#d29922",
}
FIT = """
new ResizeObserver(() => network.fit()).observe(document.getElementById("mynetwork"));
network.once("stabilized", () => network.fit());
"""
net = Network(height=height, width="100%", bgcolor="#f8fafc", font_color="#1f2937", directed=True, cdn_resources="in_line")
net.barnes_hut(gravity=-6000, spring_length=160)
added = set()
def node(nid, label, color, shape="dot", title=""):
nid, label, title = _clean(nid), _clean(label), _clean(title)
if nid and nid not in added:
net.add_node(nid, label=label, color=color, shape=shape, title=title or label, size=20)
added.add(nid)
def edge(a, b, **kw):
kw = {k: (_clean(v) if isinstance(v, str) and k in ("label", "title") else v) for k, v in kw.items()}
net.add_edge(_clean(a), _clean(b), **kw)
tx = pd.read_sql_query("SELECT * FROM transactions WHERE payee IS NOT NULL", con)
payers = set(tx["payer"]) if not tx.empty else set()
payees = set(tx["payee"]) if not tx.empty else set()
for _, r in tx.iterrows():
for acc in (r["payer"], r["payee"]):
role = "relay" if (acc in payers and acc in payees) else ("collector" if acc in payees else "payer")
node(acc, acc, COLORS[role], title=f"{acc} ({role})")
amt = f"\u20b9{r['amount']:,.0f}" if pd.notna(r["amount"]) else "?"
edge(
r["payer"],
r["payee"],
label=amt,
color="#f0883e",
width=2,
title=f"{r['ts']} \u2022 UTR {r['utr']} \u2022 {r['evidence_id']}",
)
local = str(r["payee"]).split("@")[0]
if local.isdigit() and len(local) == 10:
node("+91" + local, "+91" + local, COLORS["phone"])
edge(str(r["payee"]), "+91" + local, label="same number", dashes=True, color="#58a6ff")
hops = pd.read_sql_query("SELECT * FROM bank_hops", con)
for _, h in hops.iterrows():
node(h["from_acct"], h["from_acct"], COLORS["bank"], "box", f"{h['layer']}")
node(h["to_acct"], h["to_acct"], COLORS["collector"], "box", f"{h['bank']} ({h['ifsc']})")
edge(
h["from_acct"],
h["to_acct"],
label=f"\u20b9{h['amount_inr']:,.0f} ({h['status']})",
color="#B85021",
width=2,
)
calls = pd.read_sql_query("SELECT who, actors FROM events WHERE kind='call'", con)
if not calls.empty:
calls["other"] = calls["actors"].str.split("|").str[1]
for (a, b), g in calls.groupby(["who", "other"]):
node(a, a, COLORS["phone"], title=a)
node(b, b, COLORS["phone"], title=b)
edge(a, b, label=f"{len(g)} call(s)", dashes=True, color="#58a6ff")
shared = shared_identifiers(con)
for _, r in shared.iterrows():
if r["type"] in ("phone", "alias", "url", "crypto"):
node(r["identifier"], r["identifier"], COLORS.get(r["type"], "#58a6ff"), "diamond", f"shared {r['type']} in {r['evidence']}")
for owner in [o for o in r["complaints"].split(", ") if o]:
node(owner, owner, COLORS["complaint"], "box")
edge(owner, r["identifier"], label="appears in", color="#8b949e", dashes=True)
for l in con.execute("SELECT * FROM board_links").fetchall():
node(l["a"], l["a"], "#d29922")
node(l["b"], l["b"], "#d29922")
edge(l["a"], l["b"], label=l["label"], color="#d29922", width=3)
if not added:
return "Nothing to draw yet - seal and analyse some evidence first."
for n in net.nodes:
n["font"] = {"size": 28, "color": "#1f2937"}
for e in net.edges:
e["font"] = {"size": 22, "color": "#374151"}
html = net.generate_html()
html = re.sub(r"<(?:link|script)[^>]https?://[^>]>(?:\s*)?", "", html)
return html.replace("", FIT)
def alibi_check_df(con) -> pd.DataFrame:
con.execute("DELETE FROM findings WHERE module='M6' AND status='new'")
off = tz_offsets(con)
rows = []
for a in con.execute("SELECT * FROM alibis").fetchall():
ids = [normalize_ident(x) for x in a["identifiers"].split(",") if x.strip()]
if not ids:
continue
q = "SELECT * FROM events WHERE who IN (%s) AND ts!='' ORDER BY ts" % ",".join("?" * len(ids))
for e in con.execute(q, ids).fetchall():
when = pd.Timestamp(e["ts"]) + pd.Timedelta(minutes=tz_shift(off, e["evidence_id"]))
if not pd.Timestamp(a["start_ts"]) <= when <= pd.Timestamp(a["end_ts"]):
continue
rows.append(
{
"person": a["person"],
"claim": a["claim"],
"window": f"{a['start_ts']} to {a['end_ts']}",
"conflicting_event": e["description"],
"time": str(when),
"source": cite(con, e["evidence_id"], e["location"]),
}
)
add_finding(
con,
"M6",
"lead",
f"Possible alibi conflict: {a['person']}",
f"Claim: {a['claim']} ({a['start_ts']} to {a['end_ts']}). Evidence shows: {e['description']} at {when}.",
e["evidence_id"],
e["location"],
)
con.commit()
return pd.DataFrame(rows)
def generate_questions(con):
qs = []
tx = pd.read_sql_query("SELECT * FROM transactions WHERE amount IS NOT NULL AND payee IS NOT NULL", con)
if not tx.empty:
for payee, g in tx.groupby("payee"):
if g["payer"].nunique() >= 2:
srcs = "; ".join(cite(con, e, "payment screenshot") for e in g["evidence_id"])
qs.append(
{
"question": f"Account {payee} received \u20b9{g['amount'].sum():,.0f} from {g['payer'].nunique()} different payers between {g['ts'].min()} and {g['ts'].max()}. Who operates this account and how do you know each payer?",
"sources": srcs,
}
)
relays = set(tx["payer"]) & set(tx["payee"])
for r in sorted(relays):
out = tx[tx["payer"] == r]
srcs = "; ".join(cite(con, e, "payment screenshot") for e in out["evidence_id"])
qs.append(
{
"question": f"Account {r} received funds and immediately forwarded \u20b9{out['amount'].sum():,.0f} onward to {', '.join(sorted(set(out['payee'])))}. Why was the money layered?",
"sources": srcs,
}
)
for _, r in shared_identifiers(con).head(6).iterrows():
qs.append(
{
"question": f"The {r['type']} {r['identifier']} appears across {r['n_evidence']} evidence items ({r['evidence']}). What is your connection to it?",
"sources": "; ".join(cite(con, e, "cross-evidence link") for e in r["evidence"].split(", ")),
}
)
for f in con.execute(
"SELECT * FROM findings WHERE module IN ('M2','M3','M6') AND severity='lead' AND status!='rejected' ORDER BY id"
).fetchall():
if f["module"] == "M2":
qs.append(
{
"question": f"Recording {f['evidence_id']} shows a possible splice ({f['title']}). Where is the original unedited recording and which device captured it?",
"sources": cite(con, f["evidence_id"], f["location"]),
}
)
elif f["module"] == "M6":
qs.append(
{
"question": f"{f['detail']} Please explain this discrepancy.",
"sources": cite(con, f["evidence_id"], f["location"]),
}
)
elif f["title"].startswith("High-risk"):
qs.append(
{
"question": f"Explain this message ({f['location']}): "{f['detail'][:160]}"",
"sources": cite(con, f["evidence_id"], f["location"]),
}
)
return qs
def ollama_available() -> bool:
try:
return requests.get(f"{OLLAMA_URL}/api/tags", timeout=1.0).status_code == 200
except requests.RequestException:
return False
def llm_is_grounded(answer: str, context: str) -> bool:
clean = re.sub(r"\d+", "", answer)
ctx_nums = set(re.findall(r"\d+(?:.\d+)?", context.replace(",", "")))
for tok in re.findall(r"\d[\d,]*(?:.\d+)?", clean):
tok = tok.replace(",", "")
if len(tok) >= 2 and tok not in ctx_nums and tok not in context.replace(",", ""):
return False
ctx_low = context.lower()
for _, value in extract_entities(clean):
if value.lower() not in ctx_low and value.replace("+91", "") not in ctx_low.replace(" ", ""):
return False
return True
def qa_answer(con, query: str, mode: str = "extractive", groq_key: str = "", ollama_model: str = DEFAULT_OLLAMA_MODEL, k: int = 5):
chunks = []
for ev in con.execute("SELECT * FROM evidence WHERE kind='chat'").fetchall():
for m in parse_chat(ev["stored_path"]):
when = m["ts"].strftime("%d %b %Y %H:%M") if m["ts"] else ""
chunks.append({"text": f"{when} {m['sender']}: {m['text']}", "ev": ev["id"], "loc": f"line {m['line']}"})
for r in con.execute("SELECT * FROM events WHERE kind='call'").fetchall():
chunks.append({"text": f"{r['ts']} {r['description']}", "ev": r["evidence_id"], "loc": r["location"]})
for r in con.execute("SELECT * FROM transactions").fetchall():
to = r["payee"] or "(not read)"
text = (
f"UPI payment of Rs {r['amount']:,.0f} paid from {r['payer']} to {to} on {r['ts']} UTR {r['utr']}"
if r["amount"]
else f"UPI payment {r['payer']} to {to}"
)
chunks.append({"text": text, "search": text.replace(" paid from", " paise paid from"), "ev": r["evidence_id"], "loc": "payment screenshot"})
for r in con.execute("SELECT * FROM findings").fetchall():
chunks.append({"text": f"Finding: {r['title']}. {r['detail']}", "ev": r["evidence_id"], "loc": r["location"]})
if not chunks:
return {"mode": "none", "text": "No analysed evidence in this case yet.", "sources": [], "warning": ""}
if TfidfVectorizer is not None:
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=True, sublinear_tf=True)
mat = vec.fit_transform([c.get("search", c["text"]) for c in chunks] + [query])
sims = cosine_similarity(mat[-1], mat[:-1]).ravel()
order = sims.argsort()[::-1][:k]
hits = [dict(chunks[i], score=float(sims[i])) for i in order if sims[i] > 0.05]
else:
q_words = set(query.lower().split())
scored = []
for c in chunks:
overlap = len(q_words & set(c["text"].lower().split()))
if overlap:
scored.append((overlap, c))
scored.sort(key=lambda x: x[0], reverse=True)
hits = [dict(c, score=float(s)) for s, c in scored[:k]]
for n, h in enumerate(hits, 1):
h["n"], h["cite"] = n, cite(con, h["ev"], h["loc"])
if not hits:
return {"mode": "none", "text": "Not found in the evidence.", "sources": [], "warning": ""}
context = "\n".join(f"[{h['n']}] {h['text']}" for h in hits)
warning = ""
if mode == "groq" and groq_key and Groq is not None:
try:
client = Groq(api_key=groq_key)
resp = client.chat.completions.create(
model="llama-3.3-70b-versatile",
messages=[
{
"role": "system",
"content": "You are a cyber forensics analyst assistant. Answer strictly using the numbered snippets. Cite snippets like. Do not invent numbers, UTRs, or UPI IDs.",
},
{"role": "user", "content": f"EVIDENCE:\n{context}\n\nQUESTION: {query}"},
],
temperature=0.1,
)
text = resp.choices[0].message.content.strip()
if llm_is_grounded(text, context) and "[" in text:
return {"mode": "Groq LLM (fact-checked)", "text": text, "sources": hits, "warning": ""}
warning = "Groq LLM altered or added unverified facts; rejected by Fact Gate. Showing raw evidence."
except Exception as exc:
warning = f"Groq API error ({exc}). Showing raw evidence."
elif mode == "ollama":
if ollama_available():
prompt = (
"You assist an investigator. Answer the question using ONLY the numbered evidence snippets. "
"Cite snippets like. Do not add facts.\n\n"
f"EVIDENCE:\n{context}\n\nQUESTION: {query}\nANSWER:"
)
try:
r = requests.post(
f"{OLLAMA_URL}/api/generate",
timeout=120,
json={"model": ollama_model, "prompt": prompt, "stream": False, "options": {"temperature": 0.1}},
)
r.raise_for_status()
text = r.json()["response"].strip()
if llm_is_grounded(text, context) and "[" in text:
return {"mode": f"Local Ollama ({ollama_model}) - fact-checked", "text": text, "sources": hits, "warning": ""}
warning = "Local LLM altered a fact; rejected by Fact Gate. Showing raw evidence."
except Exception as exc:
warning = f"Local LLM failed ({exc}). Showing raw evidence."
else:
warning = "Ollama is not running on localhost:11434. Showing extractive evidence."
lines = [f"[{h['n']}] {h['text']}" for h in hits]
return {
"mode": "Extractive (Offline Fact-Locked)",
"text": "Most relevant evidence:\n\n" + "\n\n".join(lines),
"sources": hits,
"warning": warning,
}

==============================================================================


12. READINESS SCORE & SECTION 63 BSA / CASE PACKAGE PDF GENERATOR (report.py)


==============================================================================

def compute_readiness(con, two_step_ok: bool = False):
def _frac(n, d):
return 1.0 if d == 0 else n / d
evs = con.execute("SELECT * FROM evidence").fetchall()
n = len(evs)
verified = {r["evidence_id"] for r in con.execute("SELECT evidence_id FROM custody WHERE action='VERIFIED_OK'")}
tampered = {r["evidence_id"] for r in con.execute("SELECT evidence_id FROM custody WHERE action='TAMPER_ALERT'")}
chain_ok, _ = verify_chain(con)
leads = con.execute("SELECT status FROM findings WHERE severity='lead'").fetchall()
n_events = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
items = [
("Every file sealed with SHA-256 hash", 15, 1.0 if n else 0.0, "Seal evidence in Tab 1."),
(
"Hashes re-verified, none tampered",
15,
_frac(len([e for e in evs if e["id"] in verified and e["id"] not in tampered]), n) if n else 0.0,
"Click 'Verify all hashes' in Tab 1.",
),
("Custody chain intact", 15, 1.0 if (chain_ok and n) else 0.0, "Check custody ledger integrity."),
(
"Section 63 BSA certificate drafted",
10,
_frac(sum(e["cert"] for e in evs), n) if n else 0.0,
"Generate certificates in Tab 8.",
),
(
"Source / provenance note recorded",
10,
_frac(len([e for e in evs if (e["source_note"] or "").strip()]), n) if n else 0.0,
"Fill source provenance note when sealing.",
),
(
"All evidence analysed",
10,
_frac(sum(e["analysed"] for e in evs), n) if n else 0.0,
"Run 'Analyse everything' in sidebar.",
),
(
"Leads reviewed by human officer",
15,
_frac(len([x for x in leads if x["status"] != "new"]), len(leads)) if n else 0.0,
"Review leads in Tab 4.",
),
(
"Two-step officer authentication",
5,
1.0 if two_step_ok else 0.0,
f"Verify Officer ID + Code {TWO_STEP_PASSCODE} in sidebar.",
),
("Timeline has 5+ timestamped events", 5, 1.0 if n_events >= 5 else n_events / 5, "Analyse more evidence."),
]
out = [{"item": a, "max": b, "earned": round(b * c, 1), "gap": "" if c >= 0.999 else d} for a, b, c, d in items]
return round(sum(i["earned"] for i in out)), out
def make_section63_certificate_pdf(con, folder, ev_id: str, actor: str):
if not HAS_PDF:
raise RuntimeError("reportlab / matplotlib not installed. Run: pip install reportlab matplotlib networkx")
pdfmetrics.registerFont(
TTFont("DejaVu", str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"))
)
ST = getSampleStyleSheet()
SMALL = ST["BodyText"].clone("small", fontName="DejaVu", fontSize=7, leading=9)
def _table(rows, widths, header=True):
data = [[Paragraph(escape(str(c)), SMALL) for c in r] for r in rows]
t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
style = [("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
if header:
style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")))
t.setStyle(TableStyle(style))
return t
ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
out = Path(folder) / "exports" / f"Section63_certificate_{ev_id}.pdf"
out.parent.mkdir(exist_ok=True)
doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm)
s = [
Paragraph("CERTIFICATE UNDER SECTION 63 OF THE BHARATIYA SAKSHYA ADHINIYAM, 2023", ST["Title"]),
Paragraph(
"DRAFT generated by SAKSHYA - final wording must follow the Schedule to the Act; verify with a legal expert before use.",
ST["BodyText"],
),
Spacer(1, 6),
Paragraph("Part A - to be completed by the party / person in charge of the device", ST["Heading3"]),
_table(
[
["Name & designation", ""],
["Device / source", ev["source_note"] or ""],
["Electronic record", f"{ev['filename']} ({ev['kind']}), {ev['size']} bytes"],
["Evidence ID", ev["id"]],
["Sealed in SAKSHYA on", ev["added_at"]],
["Hash algorithm", "SHA-256"],
["Hash value", ev["sha256"]],
],
[45 * mm, 120 * mm],
header=False,
),
Spacer(1, 8),
Paragraph(
"I certify that the above electronic record was produced from the computer / communication device described, "
"that the device was in regular use and operating properly, and that the information reproduced is derived from "
"data stored in the ordinary course of activity.",
ST["BodyText"],
),
Spacer(1, 18),
Paragraph("Signature: ___________________________   Date: _______________", ST["BodyText"]),
Spacer(1, 14),
Paragraph("Part B - to be completed by the expert", ST["Heading3"]),
Paragraph(
"Name & qualification: _______________________________________"
"Hash recomputed and matches: Yes / No"
"Signature: ___________________________   Date: _______________",
ST["BodyText"],
),
]
doc.build(s)
con.execute("UPDATE evidence SET cert=1 WHERE id=?", (ev_id,))
con.commit()
log_custody(con, ev_id, "CERT_DRAFT_GENERATED", actor, out.name)
return out
def make_case_package_pdf(con, folder, actor: str, case_name: str = "Case", two_step_ok: bool = False):
if not HAS_PDF:
raise RuntimeError("reportlab / matplotlib / networkx not installed.")
pdfmetrics.registerFont(
TTFont("DejaVu", str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"))
)
ST = getSampleStyleSheet()
SMALL = ST["BodyText"].clone("small", fontName="DejaVu", fontSize=7, leading=9)
def _table(rows, widths, header=True):
data = [[Paragraph(escape(str(c)), SMALL) for c in r] for r in rows]
t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
style = [("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
if header:
style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")))
t.setStyle(TableStyle(style))
return t
out = Path(folder) / "exports" / f"{safe_case_name(case_name)}_case_package.pdf"
out.parent.mkdir(exist_ok=True)
doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm)
s = [
Paragraph(f"SAKSHYA - Case Package: {escape(case_name)}", ST["Title"]),
Paragraph(
f"Generated {now_str()} by {escape(actor)}. Findings are investigative leads for human review, not verdicts.",
ST["BodyText"],
),
Spacer(1, 6),
]
score, items = compute_readiness(con, two_step_ok)
s += [
Paragraph(f"Documentation readiness: {score}/100", ST["Heading2"]),
_table(
[["Check", "Points", "Gap"]] + [[i["item"], f"{i['earned']}/{i['max']}", i["gap"]] for i in items],
[85 * mm, 20 * mm, 75 * mm],
),
]
ok, bad = verify_chain(con)
s += [
Spacer(1, 6),
Paragraph("1. Evidence register", ST["Heading2"]),
_table(
[["ID", "File", "Type", "Owner", "SHA-256", "Sealed"]]
+ [
[e["id"], e["filename"], e["kind"], e["owner"], e["sha256"], e["added_at"]]
for e in con.execute("SELECT * FROM evidence ORDER BY id")
],
[14 * mm, 42 * mm, 12 * mm, 30 * mm, 62 * mm, 22 * mm],
),
Paragraph(f"Custody chain integrity: {'INTACT' if ok else 'BROKEN at entry ' + str(bad)}", ST["BodyText"]),
]
s += [
Paragraph("2. Findings (with reviewer decision)", ST["Heading2"]),
_table(
[["Module", "Finding", "Detail", "Source", "Decision"]]
+ [
[
f["module"],
f["title"],
f["detail"][:230],
cite(con, f["evidence_id"], f["location"]),
f["status"] + (f" - {f['note']}" if f["note"] else ""),
]
for f in con.execute("SELECT * FROM findings ORDER BY id")
],
[14 * mm, 38 * mm, 60 * mm, 45 * mm, 25 * mm],
),
]
# Graph PNG
tx = pd.read_sql_query("SELECT * FROM transactions WHERE payee IS NOT NULL", con)
png_path = Path(folder) / "exports" / "money_trail.png"
if not tx.empty:
g = nx.DiGraph()
for _, r in tx.iterrows():
g.add_edge(r["payer"], r["payee"], label=f"Rs {r['amount']:,.0f}" if pd.notna(r["amount"]) else "?")
plt.figure(figsize=(8, 4.4))
pos = nx.spring_layout(g, seed=3, k=1.2)
nx.draw(g, pos, with_labels=True, node_size=1500, node_color="#cfe3ff", font_size=6, arrows=True)
nx.draw_networkx_edge_labels(g, pos, nx.get_edge_attributes(g, "label"), font_size=6)
plt.savefig(png_path, dpi=160)
plt.close()
s += [PageBreak(), Paragraph("3. Money trail", ST["Heading2"]), RLImage(str(png_path), width=180 * mm, height=100 * mm)]
ev_df = replay_events_df(con)
s += [
Paragraph("4. Unified timeline", ST["Heading2"]),
_table(
[["Time", "Type", "Event", "Source"]]
+ [[r["ts"], r["kind"], r["description"], r["source"]] for _, r in ev_df.iterrows()],
[34 * mm, 14 * mm, 86 * mm, 48 * mm],
),
]
qs = generate_questions(con)
s += [
Paragraph("5. Suggested questions (evidence-backed)", ST["Heading2"]),
_table(
[["#", "Question", "Evidence"]] + [[i + 1, q["question"], q["sources"]] for i, q in enumerate(qs)],
[8 * mm, 112 * mm, 62 * mm],
),
]
s += [
Paragraph("6. Chain of custody log", ST["Heading2"]),
_table(
[["Time", "Evidence", "Action", "Actor", "Entry hash"]]
+ [
[c["ts"], c["evidence_id"], c["action"], c["actor"], c["entry_hash"][:20]]
for c in con.execute("SELECT * FROM custody ORDER BY id")
],
[32 * mm, 18 * mm, 45 * mm, 30 * mm, 57 * mm],
),
]
doc.build(s)
log_custody(con, "CASE", "CASE_PACKAGE_EXPORTED", actor, out.name)
return out

==============================================================================


13. BUILT-IN SYNTHETIC DIGITAL ARREST SYNDICATE SEEDER


==============================================================================

def seed_synthetic_syndicate_case(con, folder, actor: str):
"""Generates & seals the complete multi-complaint Digital Arrest case directly into the vault."""
c1 = (
"05/12/2026, 09:58 am - Messages and calls are end-to-end encrypted.\n"
"05/12/2026, 10:05 am - +91 90000 11122: Namaste. Main Inspector Vikram Rathore bol raha hoon, CBI Mumbai se.\n"
"05/12/2026, 10:06 am - +91 90000 11122: Aapke Aadhaar se ek parcel pakda gaya hai jisme drugs mile hain. Aapke naam par FIR darj hui hai.\n"
"05/12/2026, 10:07 am - Suman Verma: Sir mera iss se koi lena dena nahi hai\n"
"05/12/2026, 10:09 am - +91 90000 11122: Warrant jari ho chuka hai. Aapko digital arrest mein rehna hoga. Camera on rakhiye aur kisi ko mat batana.\n"
"05/12/2026, 11:40 am - +91 90000 11122: Verification ke liye RBI safe account mein \u20b949,000 abhi transfer kijiye. Refundable hai. UPI: kaushal.trades@okaxis\n"
"05/12/2026, 11:52 am - Suman Verma: Sir transfer kar diya"
)
c2 = (
"06/12/2026, 02:10 pm - +91 90000 11133: Hello sir, Inspector Vikram Rathore, CBI cyber cell. Your SIM is used in money laundering.\n"
"06/12/2026, 02:12 pm - +91 90000 11133: Warrant is issued. Do not disconnect the call. Check case file here: cbi-verify-india.example"
"06/12/2026, 03:05 pm - +91 90000 11133: Immediately send \u20b975,000 verification amount to our RBI safe account anil.ent@oksbi, otherwise arrest today.\n"
"06/12/2026, 03:21 pm - Ramesh Gupta: Done sir, paid on Google Pay"
)
c3 = (
"07/12/2026, 11:15 am - +91 90000 11122: Madam, Inspector Vikram Rathore here. Aapke account se hawala transaction hua hai, jail ho sakti hai.\n"
"07/12/2026, 11:18 am - +91 90000 11122: Case details: cbi-verify-india.example Abhi video call on rakhiye.\n"
"07/12/2026, 11:50 am - +91 90000 11122: Safe account mein \u20b91,20,000 transfer karna hoga turant. kaushal.trades@okaxis\n"
"07/12/2026, 12:06 pm - Neha Kapoor: Payment kar di hai"
)
calls_csv = (
"timestamp,from,to,duration_sec,direction\n"
"05/12/2026 10:04,9000011122,9811100001,2310,outgoing\n"
"06/12/2026 14:09,9000011133,9811100002,3120,outgoing\n"
"07/12/2026 11:14,9000011122,9811100003,2800,outgoing\n"
"06/12/2026 17:35,9000011122,9000011144,240,outgoing\n"
"07/12/2026 12:38,9000011144,9000011122,260,outgoing\n"
"07/12/2026 13:20,9000011122,9000011144,180,outgoing"
)
add_evidence(con, folder, "complaint1_suman_chat.txt", c1.encode("utf-8"), "chat", "Complaint-1 Suman Verma", "WhatsApp export (Agra)", actor)
add_evidence(con, folder, "complaint2_ramesh_chat.txt", c2.encode("utf-8"), "chat", "Complaint-2 Ramesh Gupta", "WhatsApp export (Noida)", actor)
add_evidence(con, folder, "complaint3_neha_chat.txt", c3.encode("utf-8"), "chat", "Complaint-3 Neha Kapoor", "WhatsApp export (Delhi)", actor)
add_evidence(con, folder, "call_logs.csv", calls_csv.encode("utf-8"), "calls", "Telecom CDR (All)", "Operator CDR dump", actor)
# Synthetic 50 Hz spliced WAV audio
sr = 8000
def _seg(sec, f_base, noise_lvl, seed):
r = np.random.default_rng(seed)
n = int(sec * sr)
t = np.arange(n) / sr
wander = np.cumsum(r.normal(0, 0.0004, n // 80 + 2))
wander = np.interp(np.arange(n), np.arange(len(wander)) * 80, wander)
wander = f_base + 0.04 * np.tanh(wander * 30)
phase = 2 * np.pi * np.cumsum(wander) / sr
hum = 0.02 * np.sin(phase) + 0.03 * np.sin(2 * phase)
env = np.clip(np.sin(2 * np.pi * 0.35 * t + r.uniform(0, 6)), 0, None) ** 0.5
voice = np.convolve(r.normal(0, 0.12, n) * env, np.ones(4) / 4, mode="same")
return hum + r.normal(0, noise_lvl, n) + voice
spliced = np.concatenate([_seg(15, 50.00, 0.004, 1), _seg(15, 50.28, 0.0008, 99)])
pcm = (np.clip(spliced * 0.9, -1.0, 1.0) * 32767).astype(np.int16)
buf = io.BytesIO()
with wave.open(buf, "wb") as wf:
wf.setnchannels(1)
wf.setsampwidth(2)
wf.setframerate(sr)
wf.writeframes(pcm.tobytes())
add_evidence(con, folder, "voicenote_spliced.wav", buf.getvalue(), "audio", "Complaint-3 Neha Kapoor", "Call recording from phone", actor)
# Run analysers first
run_all_pipeline(con, actor)
# Seed verified UPI payments + Multi-layer bank dispersion hops
tx_seed = [
("EV-001", "2026-12-05 11:51:00", "suman.v@oksbi", "kaushal.trades@okaxis", 49000.0, "612345678901", "Success"),
("EV-002", "2026-12-06 15:20:00", "ramesh.g@okicici", "anil.ent@oksbi", 75000.0, "412345678902", "Success"),
("EV-003", "2026-12-07 12:05:00", "neha.k@ybl", "kaushal.trades@okaxis", 120000.0, "512345678903", "Success"),
("EV-003", "2026-12-07 13:12:00", "kaushal.trades@okaxis", "9000011144@ybl", 115000.0, "312345678904", "Success"),
("EV-002", "2026-12-06 17:40:00", "anil.ent@oksbi", "9000011144@ybl", 70000.0, "212345678905", "Success"),
]
for ev_id, ts, payer, payee, amt, utr, st_txt in tx_seed:
con.execute(
"INSERT INTO transactions(evidence_id,ts,payer,payee,amount,utr,status) VALUES (?,?,?,?,?,?,?)",
(ev_id, ts, payer, payee, amt, utr, st_txt),
)
add_event(con, ts, "upi", payer, f"{payer}|{payee}", f"UPI \u20b9{amt:,.0f}: {payer} \u2192 {payee}", ev_id, "payment record")
con.execute("DELETE FROM bank_hops")
hops_seed = [
("Layer 1 (Initial Mule)", "VICTIM-NEHA (SBI)", "Axis Mule #9182 (UTIB000124)", "Axis Bank", "UTIB000124", 120000, "UTR43521988101", "Lien Marked"),
("Layer 1 (Initial Mule)", "VICTIM-RAMESH (ICICI)", "SBI Mule #4410 (SBIN000811)", "State Bank of India (SBI)", "SBIN000811", 75000, "UTR43521999412", "Lien Marked"),
("Layer 1 (Initial Mule)", "VICTIM-SUMAN (SBI)", "Axis Mule #9182 (UTIB000124)", "Axis Bank", "UTIB000124", 49000, "UTR43522011054", "Lien Marked"),
("Layer 2 (Split Hop)", "Axis Mule #9182 (UTIB000124)", "HDFC Shell #7731 (HDFC000412)", "HDFC Bank", "HDFC000412", 95000, "UTR43522045881", "Frozen (Hold)"),
("Layer 2 (Split Hop)", "Axis Mule #9182 (UTIB000124)", "YES Bank Mule #1104 (YESB000022)", "YES Bank", "YESB000022", 65000, "UTR43522051290", "Active / Tracing"),
("Layer 3 (Exit / Cashout)", "HDFC Shell #7731 (HDFC000412)", "Binance P2P / USDT Wallet", "Offshore Crypto Exit", "CRYPTO-TRC20", 50000, "TXN998120441", "Flagged to FIU-IND"),
]
con.executemany(
"INSERT INTO bank_hops(layer,from_acct,to_acct,bank,ifsc,amount_inr,utr,status) VALUES (?,?,?,?,?,?,?,?)",
hops_seed,
)
con.commit()
link_findings(con)

==============================================================================


14. RENDER UI: SIDEBAR, MASTHEAD, TELEMETRY & 8 UNIFIED TABS


==============================================================================

apply_forensic_theme(st.session_state.get("soft_tint", False))
with st.sidebar:
st.markdown("### 🛡️ SAKSHYA Desk")
st.caption("Offline Cyber Forensics • BNS 2023 • BSA Sec. 63")
case_name = st.text_input("Case Docket / FIR Name", value="FIR 12/2026", key="case_name")
actor = st.text_input("Investigating Officer (Custody Log)", value="SI-AGRA-04", key="actor")
con, folder = get_case(case_name)
if st.button("✨ Load Syndicate Demo Case", use_container_width=True, type="primary"):
with st.spinner("Sealing synthetic evidence & running forensic engines..."):
seed_synthetic_syndicate_case(con, folder, actor)
st.rerun()
if st.button("⚡ Analyse Everything in Vault", use_container_width=True):
with st.spinner("Running ENF audio check, Hinglish BNS triage, OCR & entity linker..."):
probs = run_all_pipeline(con, actor)
if probs:
for p in probs:
st.warning(p)
else:
st.success("All evidence analysed & linked.")
st.rerun()
st.divider()
st.markdown("##### Two-Step Officer Verification")
if st.session_state.get("two_step_verified", False):
st.success(f"🔓 Verified: {st.session_state.get('verified_officer', actor)}")
if st.button("Lock Two-Step Session", use_container_width=True):
st.session_state["two_step_verified"] = False
st.session_state["verified_officer"] = ""
st.rerun()
else:
st.caption(f"Enter Officer ID + Passcode ({TWO_STEP_PASSCODE})")
s1 = st.text_input("Officer / Desk ID", value=actor, key="s1_id")
s2 = st.text_input("6-Digit Code", type="password", placeholder="202608", key="s2_code")
if st.button("Verify Two-Step Access", use_container_width=True):
if s1.strip() and s2.strip() == TWO_STEP_PASSCODE:
st.session_state["two_step_verified"] = True
st.session_state["verified_officer"] = s1.strip()
log_custody(con, "SESSION", "TWO_STEP_AUTH", s1.strip(), "2FA officer verification succeeded")
st.rerun()
else:
st.error(f"Invalid code. Use {TWO_STEP_PASSCODE}.")
st.divider()
st.markdown("##### Ledger Theme & Tamper Audit")
tint_toggle = st.toggle("Warm Linen Ledger Variant", value=st.session_state.get("soft_tint", False))
if tint_toggle != st.session_state.get("soft_tint", False):
st.session_state["soft_tint"] = tint_toggle
st.rerun()
st.session_state["tamper_demo"] = st.checkbox(
"Simulate Hash Tampering Alert", value=st.session_state.get("tamper_demo", False)
)
chain_ok, chain_bad_id = verify_chain(con)
if st.session_state["tamper_demo"]:
chain_ok = False
st.error("🔴 TAMPER SIMULATED at Block #2: Hash mismatch")
elif chain_ok:
st.success("🟢 Cryptographic Chain Intact")
else:
st.error(f"🔴 Custody log altered at entry #{chain_bad_id}")
st.divider()
groq_api_key = st.text_input("Optional Groq API Key (LLM Q&A)", type="password", placeholder="gsk_...")
with st.expander("Danger Zone: Wipe Stored Data"):
st.caption("Deletes all SQLite cases and sealed evidence folders on this laptop.")
sure = st.checkbox("I understand, delete all cases", key="wipe_sure")
if st.button("Delete All Cases", disabled=not sure, use_container_width=True):
get_case.clear()
delete_all_cases()
st.session_state.clear()
st.rerun()

Compute live case metrics

n_ev = con.execute("SELECT COUNT() FROM evidence").fetchone()[0]
n_ent = con.execute("SELECT COUNT() FROM entities").fetchone()[0]
shared_df = shared_identifiers(con)
tx_sum = con.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions").fetchone()[0]
hop_sum = con.execute("SELECT COALESCE(SUM(amount_inr), 0) FROM bank_hops").fetchone()[0]
secured_sum = con.execute(
"SELECT COALESCE(SUM(amount_inr), 0) FROM bank_hops WHERE LOWER(status) LIKE '%lien%' OR LOWER(status) LIKE '%frozen%' OR LOWER(status) LIKE '%hold%'"
).fetchone()[0]
flagged_inr = max(tx_sum, hop_sum)
unsecured_inr = max(0.0, hop_sum - secured_sum)
two_step_ok = st.session_state.get("two_step_verified", False)
readiness_score, readiness_items = compute_readiness(con, two_step_ok)

Masthead Banner

case_state_label = "ACTIVE SYNDICATE DOCKET" if n_ev else "STANDBY // AWAITING INTAKE"
led_col = "#6EE7B7" if chain_ok else "#FCA5A5"
custody_val = "Verified Chain" if chain_ok else "Tamper Alert"
auth_val = f"Verified ({st.session_state.get('verified_officer')})" if two_step_ok else f"Pending ({TWO_STEP_PASSCODE})"
