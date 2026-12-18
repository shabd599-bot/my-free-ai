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

# ---------------------------------------------------------
# 1. PAGE CONFIG & EDITORIAL COMMAND THEME ENGINE
# ---------------------------------------------------------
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
    "tamper_demo": False,
    "soft_tint": False,
    "test_results": None,
    "two_step_verified": False,
    "verified_officer": "",
}

for k, v in DEFAULT_STATE.items():
    if k not in st.session_state:
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)


def reset_workspace(keep_tint: bool = False):
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = {} if isinstance(v, dict) else ([] if isinstance(v, list) else v)
    st.session_state["soft_tint"] = keep_tint


def apply_creative_theme(warm_tint: bool):
    if warm_tint:
        canvas_bg = "#FAF6F0"
        grid_line = "rgba(180, 120, 60, 0.07)"
        sidebar_bg = "#F3ECE1"
        surface_bg = "#FFFDF9"
        surface_alt = "#F7F1E7"
        border_col = "#E2D6C5"
        ink_main = "#1C1917"
        ink_muted = "#57534E"
        accent_primary = "#B45309"
        accent_secondary = "#0F766E"
        accent_banner = "linear-gradient(120deg, #1E1B18 0%, #2C2219 55%, #3B2616 100%)"
        pill_bg = "rgba(180, 83, 9, 0.12)"
        pill_fg = "#92400E"
    else:
        canvas_bg = "#F4F6F9"
        grid_line = "rgba(30, 58, 138, 0.05)"
        sidebar_bg = "#EBF0F5"
        surface_bg = "#FFFFFF"
        surface_alt = "#F8FAFC"
        border_col = "#DCE3EC"
        ink_main = "#0F172A"
        ink_muted = "#475569"
        accent_primary = "#1D4ED8"
        accent_secondary = "#0F766E"
        accent_banner = "linear-gradient(120deg, #0B132B 0%, #132247 58%, #0E3A4A 100%)"
        pill_bg = "rgba(29, 78, 216, 0.10)"
        pill_fg = "#1E40AF"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {ink_main};
        }}

        code, pre, .mono {{
            font-family: 'JetBrains Mono
