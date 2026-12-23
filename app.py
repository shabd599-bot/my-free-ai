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
STATE_SCHEMA_VERSION = "2026-12-23-v4"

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
UPI_RE = re.compile(r"[a-zA-Z0-9._-]+@[a-zA-Z]{2,}")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
AMOUNT_RE = re.compile(r"(?:Rs\.?|INR|₹)\s?[\d,]+(?:\.\d{1,2})?", flags=re.IGNORECASE)
WALLET_RE = re.compile(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b")
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
URL_RE = re.compile(r"https?://[^\s'\"<>]+", flags=re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")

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
    cleaned = str(value).replace("'", "").replace('"', "").strip()
    return cleaned if cleaned else fallback


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
        payload = {"event": block["event"], "prev_hash": block["prev_hash"]}
        expected = sha256_text(json.dumps(payload, sort_keys=True))
        if block["prev_hash"] != prev or expected != block["hash"]:
            return False, f"Chain mismatch at block #{idx + 1}"
        prev = block["hash"]
    return True, "Custody chain verified"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = (
        math.sin(dp / 2.0) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    )
    return 2.0 * radius_km * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def compute_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return round((math.degrees(math.atan2(y, x)) + 360.0) % 360.0, 1)


def detect_magic_mismatch(ext: str, data: bytes) -> str:
    head = data[:8]
    for sig, expected in MAGIC_SIGNATURES.items():
        if head.startswith(sig):
            if expected == ".zip_or_office" and ext in {".zip", ".docx", ".xlsx", ".pptx"}:
                return ""
            if expected != ext and not (expected == ".jpg" and ext in {".jpg", ".jpeg"}):
                return f"Signature mismatch: header looks like {expected} but extension is {ext or 'none'}"
    return ""


def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _fmt_mmss(seconds: float) -> str:
    total_sec = max(0, int(seconds))
    return f"{total_sec // 60:02d}:{total_sec % 60:02d}"


@st.cache_resource(show_spinner=False)
LOCAL_MODEL_CANDIDATES = [
    "models/whisper-small",
    "models/faster-whisper-small",
    "models/whisper-base",
    "models/faster-whisper-base",
    "models/whisper-tiny",
    "models/faster-whisper-tiny",
]


def _resolve_whisper_source(whisper_dir: str) -> tuple[str | None, bool, str]:
    """Return (model_source, is_local_dir, status_note)."""
    target = (whisper_dir or "").strip()
    candidates: list[str] = []
    if target:
        candidates.append(target)
    for cand in LOCAL_MODEL_CANDIDATES:
        if cand not in candidates:
            candidates.append(cand)

    # Also scan any subdirectory under ./models that contains model.bin
    if os.path.isdir("models"):
        for root, _, files in os.walk("models"):
            if "model.bin" in files and root not in candidates:
                candidates.append(root)

    for path_cand in candidates:
        if os.path.isdir(path_cand) and os.path.isfile(os.path.join(path_cand, "model.bin")):
            return path_cand, True, f"Using local model folder: {path_cand}"

    # If user typed a standard Whisper size (tiny, base, small, medium, large-v3), allow cached lookup
    known_sizes = {
        "tiny", "tiny.en", "base", "base.en", "small", "small.en",
        "medium", "medium.en", "large-v1", "large-v2", "large-v3", "large-v3-turbo",
    }
    if target.lower() in known_sizes:
        return target.lower(), False, f"Using Whisper model cache/ID: {target.lower()}"

    return None, False, f"No local model.bin found in '{target}' or ./models"


@st.cache_resource(show_spinner=False)
def _get_whisper_model(whisper_dir: str, cpu_threads: int = 4) -> tuple[Any, str]:
    if WhisperModel is None:
        return None, "faster-whisper is not installed in this Python environment."

    source, is_local, source_note = _resolve_whisper_source(whisper_dir)
    if source is None:
        return None, source_note

    try:
        model = WhisperModel(
            source,
            device="cpu",
            compute_type="int8",
            cpu_threads=max(1, int(cpu_threads)),
            num_workers=1,
            local_files_only=is_local,
        )
        return model, source_note
    except Exception as exc:
        return None, f"Failed to load Whisper model '{source}': {exc}"


@st.cache_data(show_spinner=False)
def _transcribe_audio_cached(
    file_hash: str,
    ext: str,
    data: bytes,
    whisper_dir: str,
    language: str | None,
    cpu_threads: int,
) -> tuple[str, list[dict[str, Any]], list[str]]:
    _ = file_hash
    notes: list[str] = []
    segments_out: list[dict[str, Any]] = []

    if ext == ".wav":
        try:
            with wave.open(io.BytesIO(data), "rb") as wf:
                frames = wf.getnframes()
                rate = max(1, wf.getframerate())
                dur = round(frames / rate, 2)
                notes.append(f"WAV {dur}s @ {rate}Hz")
                raw = wf.readframes(frames)
                if wf.getsampwidth() == 2 and len(raw) >= 2:
                    n_s = len(raw) // 2
                    samples = struct.unpack(f"<{n_s}h", raw[: n_s * 2])
                    rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))
                    notes.append(f"RMS {rms:.1f}")
        except Exception as exc:
            notes.append(f"WAV header note: {exc}")

    model, load_note = _get_whisper_model(whisper_dir, cpu_threads=cpu_threads)
    notes.append(load_note)
    if model is None:
        return "", segments_out, notes

    tmp_dir = os.environ.get("TEMP") or os.environ.get("TMP") or "."
    tmp_path = os.path.join(tmp_dir, f"sakshya_aud_{file_hash[:12]}{ext or '.bin'}")
    try:
        with open(tmp_path, "wb") as f:
            f.write(data)
        lang_arg = language.strip().lower() if language and language.strip() else None
        raw_segments, info = model.transcribe(
            tmp_path,
            language=lang_arg,
            beam_size=5,
            best_of=3,
            vad_filter=True,
            vad_parameters={
                "threshold": 0.45,
                "min_speech_duration_ms": 250,
                "min_silence_duration_ms": 1200,
                "speech_pad_ms": 300,
            },
            condition_on_previous_text=False,
            initial_prompt=FORENSIC_AUDIO_PROMPT,
        )
        notes.append(f"Lang={info.language} ({info.language_probability:.2f})")
        lines: list[str] = []
        logprobs: list[float] = []
        for seg in raw_segments:
            txt = seg.text.strip()
            if not txt:
                continue
            lp = round(float(getattr(seg, "avg_logprob", 0.0)), 3)
            logprobs.append(lp)
            lines.append(f"[{_fmt_mmss(seg.start)} - {_fmt_mmss(seg.end)}] {txt}")
            segments_out.append({
                "start_sec": round(float(seg.start), 2),
                "end_sec": round(float(seg.end), 2),
                "avg_logprob": lp,
                "transcript": txt,
            })
        if logprobs:
            notes.append(f"Mean logprob={sum(logprobs)/len(logprobs):.2f}")
        return "\n".join(lines), segments_out, notes
    except Exception as exc:
        notes.append(f"Whisper error: {exc}")
        return "", segments_out, notes
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
