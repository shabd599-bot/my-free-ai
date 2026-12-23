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
    if WhisperModel is None:
        notes.append("faster-whisper not installed; audio transcription skipped.")
        return "", segments_out, notes

    if not os.path.isdir(whisper_dir):
        notes.append(f"Whisper folder '{whisper_dir}' not found; metadata only.")
        return "", segments_out, notes

    model = _get_whisper_model(whisper_dir, cpu_threads=cpu_threads)
    if model is None:
        notes.append("Whisper model unavailable.")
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


def _extract_pdf_text(data: bytes) -> tuple[str, list[str]]:
    if PdfReader is None:
        return "", ["pypdf not installed; PDF skipped."]
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [p.extract_text() or "" for p in reader.pages]
        return "\n".join(pages).strip(), [f"PDF pages: {len(reader.pages)}"]
    except Exception as exc:
        return "", [f"PDF error: {exc}"]


def _extract_docx_text(data: bytes) -> tuple[str, list[str]]:
    if python_docx is None:
        return "", ["python-docx not installed; DOCX skipped."]
    try:
        doc = python_docx.Document(io.BytesIO(data))
        paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paras), [f"DOCX paragraphs: {len(paras)}"]
    except Exception as exc:
        return "", [f"DOCX error: {exc}"]


def _extract_xlsx_text(data: bytes) -> tuple[str, list[str]]:
    if openpyxl is None:
        return "", ["openpyxl not installed; XLSX skipped."]
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        lines: list[str] = []
        sheet_count = len(wb.sheetnames)
        for name in wb.sheetnames:
            ws = wb[name]
            lines.append(f"--- Sheet: {name} ---")
            for row in ws.iter_rows(values_only=True):
                vals = [str(c).strip() for c in row if c is not None and str(c).strip()]
                if vals:
                    lines.append(" | ".join(vals))
        wb.close()
        return "\n".join(lines), [f"XLSX sheets: {sheet_count}"]
    except Exception as exc:
        return "", [f"XLSX error: {exc}"]


def _inspect_zip_safely(data: bytes) -> tuple[str, list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            lines = [f"{info.filename} ({info.file_size:,} B)" for info in infos[:200]]
            return "\n".join(lines), [f"ZIP entries: {len(infos)} (read-only listing)"]
    except Exception as exc:
        return "", [f"ZIP error: {exc}"]


def resolve_any_file(
    filename: str,
    data: bytes,
    whisper_dir: str = "models/whisper-small",
    language: str | None = None,
    cpu_threads: int = 4,
) -> dict[str, Any]:
    clean_name = clean_str(filename, "unnamed_file")
    ext = os.path.splitext(clean_name.lower())[1]
    digest = sha256_bytes(data)
    size_bytes = len(data)
    notes: list[str] = [f"Size: {size_bytes:,} B", f"Ext: {ext or 'none'}"]

    spoof_alert = detect_magic_mismatch(ext, data)
    if spoof_alert:
        notes.append(spoof_alert)

    category = "binary_or_other"
    extracted_text = ""
    transcript_segments: list[dict[str, Any]] = []

    if ext in AUDIO_EXTENSIONS:
        category = "audio_recording"
        extracted_text, transcript_segments, aud_notes = _transcribe_audio_cached(
            file_hash=digest,
            ext=ext,
            data=data,
            whisper_dir=whisper_dir,
            language=language,
            cpu_threads=cpu_threads,
        )
        notes.extend(aud_notes)
    elif ext in IMAGE_EXTENSIONS:
        category = "image_screenshot"
        if Image is not None and pytesseract is not None:
            try:
                img = Image.open(io.BytesIO(data))
                notes.append(f"Image {img.width}x{img.height} ({img.mode})")
                extracted_text = (pytesseract.image_to_string(img) or "").strip()
            except Exception as exc:
                notes.append(f"OCR error: {exc}")
        else:
            notes.append("Pillow/pytesseract unavailable; OCR skipped.")
    elif ext == ".pdf":
        category = "pdf_document"
        extracted_text, p_notes = _extract_pdf_text(data)
        notes.extend(p_notes)
    elif ext == ".docx":
        category = "word_document"
        extracted_text, d_notes = _extract_docx_text(data)
        notes.extend(d_notes)
    elif ext == ".xlsx":
        category = "excel_spreadsheet"
        extracted_text, x_notes = _extract_xlsx_text(data)
        notes.extend(x_notes)
    elif ext == ".zip":
        category = "zip_archive"
        extracted_text, z_notes = _inspect_zip_safely(data)
        notes.extend(z_notes)
    elif ext in TEXT_EXTENSIONS:
        category = "chat_or_text_log"
        raw = _decode_bytes(data)
        if ext in {".csv", ".tsv"}:
            delim = "\t" if ext == ".tsv" else ","
            try:
                reader = csv.reader(io.StringIO(raw), delimiter=delim)
                extracted_text = "\n".join(" | ".join(c.strip() for c in r if c.strip()) for r in reader if any(r))
            except Exception:
                extracted_text = raw
        elif ext == ".json":
            try:
                extracted_text = json.dumps(json.loads(raw), indent=2, ensure_ascii=False, default=str)
            except Exception:
                extracted_text = raw
        else:
            extracted_text = raw
    else:
        raw = _decode_bytes(data)
        printable_ratio = sum(1 for ch in raw if ch.isprintable() or ch in "\r\n\t") / max(1, len(raw))
        if printable_ratio > 0.85:
            category = "text_fallback"
            extracted_text = raw
            notes.append("Decoded as printable text")
        else:
            notes.append("Binary preserved with SHA-256")

    phones = sorted(set(PHONE_RE.findall(extracted_text)))
    upis = sorted(set(u.lower() for u in UPI_RE.findall(extracted_text)))
    ifscs = sorted(set(IFSC_RE.findall(extracted_text.upper())))
    amounts = sorted(set(AMOUNT_RE.findall(extracted_text)))
    wallets = sorted(set(WALLET_RE.findall(extracted_text)))
    ips = sorted(set(IPV4_RE.findall(extracted_text)))
    urls = sorted(set(URL_RE.findall(extracted_text)))
    emails = sorted(set(EMAIL_RE.findall(extracted_text)))

    low = extracted_text.lower()
    matched_groups: list[str] = []
    hits_all: list[str] = []
    for grp, words in RISK_KEYWORDS.items():
        hits = [w for w in words if w in low]
        if hits:
            matched_groups.append(grp)
            hits_all.extend(hits)

    fin_count = len(phones) + len(upis) + len(ifscs) + len(amounts) + len(wallets)
    it_count = len(ips) + len(urls) + len(emails)
    risk_score = min(
        100,
        (25 if spoof_alert else 0)
        + len(matched_groups) * 22
        + len(set(hits_all)) * 6
        + min(20, fin_count * 5)
        + min(15, it_count * 5),
    )

    if not extracted_text.strip() and category in {"audio_recording", "image_screenshot", "pdf_document", "binary_or_other"}:
        decision = "MANUAL_INSPECTION_REQUIRED"
        action = "No text/transcript recovered automatically; verify local parser/Whisper setup or inspect raw file."
    elif spoof_alert or risk_score >= 60 or ("remote_access_it" in matched_groups and fin_count >= 1):
        decision = "CRITICAL_ESCALATION"
        action = "Preserve read-only copy, verify SHA-256 hash, and escalate accounts/IPs/URLs for investigation."
    elif risk_score >= 30 or fin_count >= 1 or it_count >= 1:
        decision = "MODERATE_REVIEW"
        action = "Cross-check extracted phones, handles, IFSC codes, IPs, and URLs against case records."
    else:
        decision = "LOW_SIGNAL_ARCHIVE"
        action = "Archive with SHA-256 hash; low automated indicator density."

    return {
        "file_name": clean_name,
        "category": category,
        "size_bytes": size_bytes,
        "sha256": digest,
        "decision": decision,
        "risk_score": risk_score,
        "spoof_alert": spoof_alert or "None",
        "recommended_action": action,
        "phones": ", ".join(phones) if phones else "None",
        "upi_ids": ", ".join(upis) if upis else "None",
        "ifsc_codes": ", ".join(ifscs) if ifscs else "None",
        "amounts": ", ".join(amounts) if amounts else "None",
        "wallets": ", ".join(wallets) if wallets else "None",
        "ips": ", ".join(ips) if ips else "None",
        "urls": ", ".join(urls) if urls else "None",
        "emails": ", ".join(emails) if emails else "None",
        "notes": " | ".join(notes),
        "extracted_text": extracted_text,
        "transcript_segments": transcript_segments,
    }


def build_trail_table(hops: list[dict[str, Any]], rapid_minutes: float = 30.0) -> pd.DataFrame:
    cols = [
        "timestamp",
        "from_account",
        "from_ifsc",
        "to_account",
        "to_ifsc",
        "amount",
        "flag",
        "sha256",
    ]
    if not hops:
        return pd.DataFrame(columns=cols)

    work = pd.DataFrame(hops).copy()
    work["amount"] = pd.to_numeric(work.get("amount", 0.0), errors="coerce").fillna(0.0)
    work["_ts"] = pd.to_datetime(work.get("timestamp"), errors="coerce")
    work = work.sort_values(by=["_ts"], na_position="last").reset_index(drop=True)

    rows: list[dict[str, Any]] = []
    prev_ts: pd.Timestamp | None = None
    for idx, r in work.iterrows():
        ts = r["_ts"]
        src_acc = clean_str(r.get("from_account"), "SRC_UNKNOWN")
        src_ifsc = clean_str(r.get("from_ifsc"), "IFSC_NA")
        dst_acc = clean_str(r.get("to_account"), "DST_UNKNOWN")
        dst_ifsc = clean_str(r.get("to_ifsc"), "IFSC_NA")
        amt = round(float(r["amount"]), 2)

        flags: list[str] = []
        if prev_ts is not None and pd.notna(ts) and pd.notna(prev_ts):
            diff_min = (ts - prev_ts).total_seconds() / 60.0
            if 0.0 <= diff_min <= rapid_minutes:
                flags.append(f"Rapid hop ({diff_min:.1f} min)")
        status = clean_str(r.get("status"))
        if status:
            flags.append(status)
        if not flags:
            flags.append("Transfer")
        flag_str = " | ".join(dict.fromkeys(flags))

        ts_iso = "" if pd.isna(ts) else ts.isoformat()
        ts_disp = "" if pd.isna(ts) else ts.strftime("%Y-%m-%d %H:%M:%S")
        digest = sha256_text(
            json.dumps(
                {
                    "idx": int(idx),
                    "timestamp": ts_iso,
                    "from_account": src_acc,
                    "from_ifsc": src_ifsc,
                    "to_account": dst_acc,
                    "to_ifsc": dst_ifsc,
                    "amount": amt,
                    "flag": flag_str,
                },
                sort_keys=True,
            )
        )
        rows.append({
            "timestamp": ts_disp,
            "from_account": src_acc,
            "from_ifsc": src_ifsc,
            "to_account": dst_acc,
            "to_ifsc": dst_ifsc,
            "amount": amt,
            "flag": flag_str,
            "sha256": digest,
        })
        if pd.notna(ts):
            prev_ts = ts

    return pd.DataFrame(rows, columns=cols)


def build_trail_graph(ledger_df: pd.DataFrame):
    if go is None or nx is None or ledger_df.empty:
        return None
    g = nx.DiGraph()
    for _, row in ledger_df.iterrows():
        src = f"{row['from_account']}\n({row['from_ifsc']})"
        dst = f"{row['to_account']}\n({row['to_ifsc']})"
        amt = float(row["amount"])
        flag = str(row["flag"])
        g.add_node(src)
        g.add_node(dst)
        g.add_edge(src, dst, label=f"{amt:,.2f} | {flag}")

    pos = nx.spring_layout(g, seed=42)
    ex, ey, mx, my, mtxt = [], [], [], [], []
    for u, v, d in g.edges(data=True):
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        ex.extend([x0, x1, None])
        ey.extend([y0, y1, None])
        mx.append((x0 + x1) / 2.0)
        my.append((y0 + y1) / 2.0)
        mtxt.append(d["label"])

    nx_list, ny_list, n_lbl = [], [], []
    for n in g.nodes():
        x, y = pos[n]
        nx_list.append(x)
        ny_list.append(y)
        n_lbl.append(n)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines", line=dict(width=2, color="#64748B"), hoverinfo="none"))
    fig.add_trace(go.Scatter(x=mx, y=my, mode="text", text=mtxt, textposition="top center", hoverinfo="skip"))
    fig.add_trace(
        go.Scatter(
            x=nx_list,
            y=ny_list,
            mode="markers+text",
            text=n_lbl,
            textposition="bottom center",
            hovertext=[t.replace("\n", " ") for t in n_lbl],
            hoverinfo="text",
            marker=dict(size=16, color="#0F766E"),
        )
    )
    fig.update_layout(
        title="Money Trail Flow (Account, IFSC & Amount)",
        showlegend=False,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        margin=dict(l=15, r=15, t=40, b=15),
        height=370,
    )
    return fig


def build_offline_distance_map(
    ref_label: str,
    ref_lat: float,
    ref_lon: float,
    pin_label: str,
    pin_lat: float,
    pin_lon: float,
    dist_km: float,
):
    if go is None:
        return None
    mid_lat = (ref_lat + pin_lat) / 2.0
    mid_lon = (ref_lon + pin_lon) / 2.0
    fig = go.Figure()
    fig.add_trace(
        go.Scattermap(
            lat=[ref_lat, pin_lat],
            lon=[ref_lon, pin_lon],
            mode="lines",
            name="Span",
            line=dict(width=3, color="#2563EB"),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scattermap(
            lat=[mid_lat],
            lon=[mid_lon],
            mode="markers+text",
            name="Distance",
            text=[f"{dist_km:.2f} km"],
            textposition="top center",
            marker=dict(size=8, color="#1D4ED8"),
        )
    )
    fig.add_trace(
        go.Scattermap(
            lat=[ref_lat],
            lon=[ref_lon],
            mode="markers+text",
            name="Reference",
            text=[ref_label],
            textposition="top right",
            marker=dict(size=13, color="#059669"),
        )
    )
    fig.add_trace(
        go.Scattermap(
            lat=[pin_lat],
            lon=[pin_lon],
            mode="markers+text",
            name="Recorded Pin",
            text=[pin_label],
            textposition="top left",
            marker=dict(size=13, color="#DC2626"),
        )
    )
    fig.update_layout(
        map=dict(style="none", center=dict(lat=mid_lat, lon=mid_lon), zoom=8),
        margin=dict(l=10, r=10, t=40, b=10),
        height=390,
        title=f"Offline Coordinate Span: {ref_label} -> {pin_label} ({dist_km:.2f} km)",
    )
    return fig


def load_sample_case() -> None:
    st.session_state["bank_hops"] = [
        {
            "timestamp": "2026-12-23 09:05:00",
            "from_account": "ACCT-1001",
            "from_ifsc": "SBIN0001234",
            "to_account": "ACCT-2044",
            "to_ifsc": "UTIB0000124",
            "amount": 120000.0,
            "status": "Hop 1",
        },
        {
            "timestamp": "2026-12-23 09:16:00",
            "from_account": "ACCT-2044",
            "from_ifsc": "UTIB0000124",
            "to_account": "ACCT-3099",
            "to_ifsc": "HDFC0000412",
            "amount": 95000.0,
            "status": "Hop 2",
        },
    ]
    st.session_state["pins"] = [
        {"label": "Reference Desk", "lat": 28.5355, "lon": 77.3910, "timestamp": "2026-12-23 09:00:00"},
        {"label": "Recorded Pin A", "lat": 28.6139, "lon": 77.2090, "timestamp": "2026-12-23 09:15:00"},
        {"label": "Recorded Pin B", "lat": 28.4595, "lon": 77.0266, "timestamp": "2026-12-23 09:30:00"},
    ]
    log_custody("SYSTEM", "LOAD_SAMPLE", "CASE-OFFLINE", "Loaded offline sample trail and pins")


with st.sidebar:
    st.markdown("### SAKSHYA Offline Desk")
    if st.button("Load Sample Offline Data", width="stretch", type="primary"):
        load_sample_case()
        st.rerun()
    if st.button("Clear Workspace", width="stretch"):
        init_state(force_reset=True)
        st.rerun()

    st.divider()
    st.markdown("##### Officer Verification")
    if st.session_state.get("two_step_verified", False):
        st.success(f"Verified: {st.session_state.get('verified_officer', 'OFFICER-01')}")
        if st.button("Lock Session", width="stretch"):
            st.session_state["two_step_verified"] = False
            st.session_state["verified_officer"] = ""
            st.rerun()
    else:
        off_id = st.text_input("Officer ID", placeholder="e.g., OFF-01")
        passcode = st.text_input("Passcode", type="password", placeholder=TWO_STEP_PASSCODE)
        if st.button("Verify Access", width="stretch"):
            if clean_str(off_id) and passcode.strip() == TWO_STEP_PASSCODE:
                st.session_state["two_step_verified"] = True
                st.session_state["verified_officer"] = clean_str(off_id)
                log_custody(clean_str(off_id), "AUTH_OK", "SESSION", "Verified")
                st.rerun()
            else:
                st.error(f"Enter an Officer ID and passcode {TWO_STEP_PASSCODE}.")

    st.divider()
    st.session_state["tamper_demo"] = st.checkbox(
        "Simulate Custody Tamper", value=st.session_state.get("tamper_demo", False)
    )
    chain_ok, chain_msg = verify_chain()
    if chain_ok:
        st.success(chain_msg)
    else:
        st.error(chain_msg)


st.title("SAKSHYA Offline Forensic Workbench")
st.caption("Offline file resolver, audio transcription, money-trail flow, and coordinate distance calculation (style='none').")

m1, m2, m3 = st.columns(3)
m1.metric("Resolved Files", len(st.session_state.get("resolved_files", [])))
m2.metric("Trail Records", len(st.session_state.get("bank_hops", [])))
m3.metric("Custody Blocks", len(st.session_state.get("log", [])))

tab_resolver, tab_trail_geo, tab_custody = st.tabs([
    "1. Universal File Resolver",
    "2. Money Trail & Offline Distance",
    "3. Custody Log",
])

with tab_resolver:
    st.subheader("Universal File Resolver, Audio Transcription & Triage Decision")
    c_w1, c_w2, c_w3 = st.columns(3)
    whisper_path = c_w1.text_input("Local Whisper Model Directory", value="models/whisper-small")
    lang_hint = c_w2.text_input("Language Hint (optional)", value="", placeholder="e.g. hi or en")
    cpu_threads = c_w3.number_input("CPU Threads", min_value=1, max_value=32, value=4, step=1)

    files = st.file_uploader(
        "Upload any file type (audio, chat, image, PDF, DOCX, XLSX, ZIP, log, binary)",
        accept_multiple_files=True,
    )

    if files:
        batch_results: list[dict[str, Any]] = []
        for f in files:
            res = resolve_any_file(
                f.name,
                f.getvalue(),
                whisper_dir=whisper_path,
                language=lang_hint or None,
                cpu_threads=int(cpu_threads),
            )
            batch_results.append(res)
            log_custody(
                st.session_state.get("verified_officer") or "ANALYST",
                "RESOLVE_FILE",
                res["file_name"],
                f"Decision={res['decision']} SHA256={res['sha256'][:16]}",
            )
        st.session_state["resolved_files"] = batch_results

    stored_files = st.session_state.get("resolved_files", [])
    if stored_files:
        sum_df = pd.DataFrame([
            {
                "File": r.get("file_name", "unknown"),
                "Category": r.get("category", "unknown"),
                "Decision": r.get("decision", "UNREADABLE_MANUAL_CHECK"),
                "Risk Score": r.get("risk_score", 0),
                "Spoof Check": r.get("spoof_alert", "None"),
                "Phones": r.get("phones", "None"),
                "UPIs": r.get("upi_ids", "None"),
                "IFSCs": r.get("ifsc_codes", "None"),
                "Amounts": r.get("amounts", "None"),
                "Wallets": r.get("wallets", "None"),
                "IPs": r.get("ips", "None"),
                "URLs": r.get("urls", "None"),
                "Emails": r.get("emails", "None"),
                "SHA-256": str(r.get("sha256", ""))[:16] + "...",
            }
            for r in stored_files
        ])
        st.dataframe(sum_df, width="stretch", hide_index=True)

        file_names = [r.get("file_name", f"File-{i+1}") for i, r in enumerate(stored_files)]
        pick_name = st.selectbox("Inspect Resolved File", options=file_names)
        chosen = next(
            (r for r in stored_files if r.get("file_name") == pick_name),
            stored_files[0],
        )
        st.write(
            f"**Decision:** `{chosen.get('decision', 'UNREADABLE_MANUAL_CHECK')}` "
            f"({chosen.get('risk_score', 0)}/100) — "
            f"{chosen.get('recommended_action', 'Review file manually.')}"
        )
        st.caption(
            f"SHA-256: `{chosen.get('sha256', '')}` | "
            f"{chosen.get('notes', '')}"
        )
        st.text_area(
            "Extracted Text / Transcript / OCR Output",
            value=chosen.get("extracted_text", ""),
            height=220,
        )
        if chosen.get("transcript_segments"):
            st.dataframe(pd.DataFrame(chosen["transcript_segments"]), width="stretch", hide_index=True)
    else:
        st.info("Upload files above to extract text/transcripts, compute SHA-256 hashes, and generate triage decisions.")

with tab_trail_geo:
    st.subheader("A. Money Trail & IFSC Flow")
    hops_data = st.session_state.get("bank_hops", [])
    rapid_win = st.number_input("Rapid Hop Window (minutes)", min_value=1.0, value=30.0, step=5.0)
    ledger = build_trail_table(hops_data, rapid_minutes=float(rapid_win))

    ifsc_opts = ["All"] + sorted(set(ledger["from_ifsc"].dropna()).union(set(ledger["to_ifsc"].dropna())))
    sel_ifsc = st.selectbox("Filter by IFSC", options=ifsc_opts)
    if sel_ifsc != "All":
        ledger = ledger[(ledger["from_ifsc"] == sel_ifsc) | (ledger["to_ifsc"] == sel_ifsc)].reset_index(drop=True)

    t1, t2 = st.columns(2)
    t1.metric("Transfers Shown", len(ledger))
    t2.metric("Total Amount", f"{float(ledger['amount'].sum()) if not ledger.empty else 0.0:,.2f}")

    trail_fig = build_trail_graph(ledger)
    if trail_fig is not None:
        st.plotly_chart(trail_fig, width="stretch")
    st.dataframe(ledger, width="stretch", hide_index=True)

    st.divider()
    st.subheader("B. Offline Coordinate Distance")
    pins_list = st.session_state.get("pins", [])
    if not pins_list:
        pins_list = [
            {"label": "Reference Point", "lat": 28.5355, "lon": 77.3910, "timestamp": ""},
            {"label": "Recorded Pin", "lat": 28.6139, "lon": 77.2090, "timestamp": ""},
        ]
    pin_labels = [clean_str(p.get("label"), f"Pin {i+1}") for i, p in enumerate(pins_list)]

    c1, c2 = st.columns(2)
    with c1:
        r_idx = st.selectbox("Reference Coordinate", options=range(len(pin_labels)), format_func=lambda i: pin_labels[i], index=0)
        r_row = pins_list[r_idx]
        ref_lat = st.number_input("Reference Latitude", value=float(r_row["lat"]), format="%.6f")
        ref_lon = st.number_input("Reference Longitude", value=float(r_row["lon"]), format="%.6f")
    with c2:
        def_p = 1 if len(pin_labels) > 1 else 0
        p_idx = st.selectbox("Recorded Coordinate", options=range(len(pin_labels)), format_func=lambda i: pin_labels[i], index=def_p)
        p_row = pins_list[p_idx]
        pin_lat = st.number_input("Pin Latitude", value=float(p_row["lat"]), format="%.6f")
        pin_lon = st.number_input("Pin Longitude", value=float(p_row["lon"]), format="%.6f")

    dist_km = round(haversine_km(float(ref_lat), float(ref_lon), float(pin_lat), float(pin_lon)), 2)
    bearing = compute_bearing_deg(float(ref_lat), float(ref_lon), float(pin_lat), float(pin_lon))

    d1, d2, d3 = st.columns(3)
    d1.metric("Straight-Line Distance (km)", f"{dist_km:.2f} km")
    d2.metric("Straight-Line Distance (m)", f"{dist_km * 1000:,.0f} m")
    d3.metric("Bearing", f"{bearing} deg")

    map_fig = build_offline_distance_map(
        ref_label=pin_labels[r_idx],
        ref_lat=float(ref_lat),
        ref_lon=float(ref_lon),
        pin_label=pin_labels[p_idx],
        pin_lat=float(pin_lat),
        pin_lon=float(pin_lon),
        dist_km=dist_km,
    )
    if map_fig is not None:
        st.plotly_chart(map_fig, width="stretch")
    st.caption("Offline coordinate view uses style='none' and requires corroborating records for location claims.")

with tab_custody:
    st.subheader("Hash-Chained Custody Log")
    log_rows = st.session_state.get("log", [])
    if log_rows:
        flat_log = [
            {
                "time": item.get("event", {}).get("time", ""),
                "actor": item.get("event", {}).get("actor", ""),
                "action": item.get("event", {}).get("action", ""),
                "id": item.get("event", {}).get("id", ""),
                "details": item.get("event", {}).get("details", ""),
                "hash": item.get("hash", ""),
            }
            for item in log_rows
        ]
        st.dataframe(pd.DataFrame(flat_log), width="stretch", hide_index=True)
    else:
        st.info("No custody events recorded yet.")
