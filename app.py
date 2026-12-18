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

# -------------------------------------------------------------------------
# 1. CUSTOM EMBLEMS (ASHOKA PILLAR & SAKSHYA CREST) + PAGE CONFIG
# -------------------------------------------------------------------------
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


# -------------------------------------------------------------------------
# 2. INDIAN BANKING, IFSC DECODER & GEO-INTELLIGENCE
# -------------------------------------------------------------------------
UPI_PSP_BANKS = {
    "okaxis": ("Axis Bank (GPay)", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "okicici": ("ICICI Bank (GPay)", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "oksbi": ("State Bank of India", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "okhdfcbank": ("HDFC Bank (GPay)", "Mumbai Nodal Hub", 19.0760, 72.8777),
    "ybl": ("YES Bank (PhonePe)", "Bengaluru PSP Hub", 12.9716, 77.5946),
    "ibl": ("ICICI Bank (PhonePe)", "Bengaluru PSP Hub", 12.9716, 77.5946),
