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
from typing import Any

import streamlit as st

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


PHONE_RE = re.compile(r"(?:\+91[\-\s]?)?[6-9]\d{9}")
UPI_RE = re.compile(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
AMOUNT_RE = re.compile(r"(?:Rs\.?|INR|₹)\s?[\d,]+(?:\.\d{1,2})?", flags=re.IGNORECASE)
WALLET_RE = re.compile(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b")
IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
URL_RE = re.compile(r"https?://[^\s'\"<>]+", flags=re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b")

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

TEXT_EXTENSIONS = {
    ".txt", ".log", ".csv", ".tsv", ".json", ".jsonl", ".xml",
    ".md", ".eml", ".html", ".htm", ".yaml", ".yml",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".wma"}

FORENSIC_AUDIO_PROMPT = (
    "Investigation audio log. Terms: UPI, IFSC, UTR, OTP, account, transfer, "
    "warrant, customs, police, verification, refund."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fmt_mmss(seconds: float) -> str:
    total_sec = max(0, int(seconds))
    return f"{total_sec // 60:02d}:{total_sec % 60:02d}"


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _inspect_wav_header(data: bytes) -> str:
    try:
        with wave.open(io.BytesIO(data), "rb") as wf:
            frames = wf.getnframes()
            rate = max(1, wf.getframerate())
            channels = max(1, wf.getnchannels())
            dur = round(frames / rate, 2)
            raw = wf.readframes(frames)
            rms_note = ""
            if wf.getsampwidth() == 2 and len(raw) >= 2:
                n_shorts = len(raw) // 2
                samples = struct.unpack(f"<{n_shorts}h", raw[: n_shorts * 2])
                rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))
                rms_note = f", RMS={rms:.0f}"
            return f"WAV {dur}s @ {rate}Hz ({channels}ch{rms_note})"
    except Exception as exc:
        return f"WAV header note: {exc}"


@st.cache_resource(show_spinner=False)
def _load_whisper_model(whisper_dir: str, cpu_threads: int = 4) -> Any:
    if WhisperModel is None or not os.path.isdir(whisper_dir):
        return None
    return WhisperModel(
        whisper_dir,
        device="cpu",
        compute_type="int8",
        cpu_threads=max(1, int(cpu_threads)),
        num_workers=1,
    )


@st.cache_data(show_spinner=False)
def transcribe_audio_cached(
    file_hash: str,
    ext: str,
    data: bytes,
    whisper_dir: str = "models/whisper-small",
    language: str | None = None,
    cpu_threads: int = 4,
) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Transcribe audio offline with caching, VAD filtering, and timestamped segments."""
    _ = file_hash  # Included in cache key so distinct file hashes never collide
    notes: list[str] = []
    segments_list: list[dict[str, Any]] = []

    if ext == ".wav":
        notes.append(_inspect_wav_header(data))

    if WhisperModel is None:
        notes.append("faster-whisper not installed; audio transcription skipped.")
        return "", segments_list, notes

    if not os.path.isdir(whisper_dir):
        notes.append(f"Whisper model directory '{whisper_dir}' not found; metadata only.")
        return "", segments_list, notes

    model = _load_whisper_model(whisper_dir, cpu_threads=cpu_threads)
    if model is None:
        notes.append("Whisper model could not be initialized.")
        return "", segments_list, notes

    tmp_dir = os.environ.get("TEMP") or os.environ.get("TMP") or "."
    tmp_path = os.path.join(tmp_dir, f"sakshya_w_{file_hash[:12]}{ext or '.bin'}")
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
        notes.append(f"Lang={info.language} (p={info.language_probability:.2f})")

        lines: list[str] = []
        logprobs: list[float] = []
        for seg in raw_segments:
            txt = seg.text.strip()
            if not txt:
                continue
            lp = round(float(getattr(seg, "avg_logprob", 0.0)), 3)
            logprobs.append(lp)
            stamp = f"[{_fmt_mmss(seg.start)} - {_fmt_mmss(seg.end)}]"
            lines.append(f"{stamp} {txt}")
            segments_list.append({
                "start_sec": round(float(seg.start), 2),
                "end_sec": round(float(seg.end), 2),
                "avg_logprob": lp,
                "transcript": txt,
            })

        if logprobs:
            notes.append(f"Mean logprob={sum(logprobs)/len(logprobs):.2f}")
        return "\n".join(lines), segments_list, notes
    except Exception as exc:
        notes.append(f"Transcription error: {exc}")
        return "", segments_list, notes
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def detect_magic_mismatch(ext: str, data: bytes) -> str:
    head = data[:8]
    for sig, expected in MAGIC_SIGNATURES.items():
        if head.startswith(sig):
            if expected == ".zip_or_office" and ext in {".zip", ".docx", ".xlsx", ".pptx"}:
                return ""
            if expected != ext and not (expected == ".jpg" and ext in {".jpg", ".jpeg"}):
                return f"Header/extension mismatch ({expected} vs {ext or 'none'})"
    return ""


def _extract_doc_or_archive(ext: str, data: bytes) -> tuple[str, list[str]]:
    if ext == ".pdf":
        if PdfReader is None:
            return "", ["pypdf not installed; PDF skipped."]
        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(p.extract_text() or "" for p in reader.pages).strip()
            return text, [f"PDF pages={len(reader.pages)}"]
        except Exception as exc:
            return "", [f"PDF error: {exc}"]

    if ext == ".docx":
        if python_docx is None:
            return "", ["python-docx not installed; DOCX skipped."]
        try:
            doc = python_docx.Document(io.BytesIO(data))
            paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            return "\n".join(paras), [f"DOCX paragraphs={len(paras)}"]
        except Exception as exc:
            return "", [f"DOCX error: {exc}"]

    if ext == ".xlsx":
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
            return "\n".join(lines), [f"XLSX sheets={sheet_count}"]
        except Exception as exc:
            return "", [f"XLSX error: {exc}"]

    if ext == ".zip":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                infos = zf.infolist()
                lines = [f"{i.filename} ({i.file_size:,} B)" for i in infos[:200]]
                return "\n".join(lines), [f"ZIP entries={len(infos)} (read-only)"]
        except Exception as exc:
            return "", [f"ZIP error: {exc}"]

    return "", []


def resolve_forensic_file(
    filename: str,
    data: bytes,
    whisper_dir: str = "models/whisper-small",
    language: str | None = None,
    cpu_threads: int = 4,
) -> dict[str, Any]:
    clean_name = (filename or "unnamed_file").replace("'", "").strip()
    ext = os.path.splitext(clean_name.lower())[1]
    digest = sha256_bytes(data)
    notes: list[str] = [f"Size={len(data):,} B", f"Ext={ext or 'none'}"]

    spoof_alert = detect_magic_mismatch(ext, data)
    if spoof_alert:
        notes.append(spoof_alert)

    category = "binary_or_other"
    extracted_text = ""
    transcript_segments: list[dict[str, Any]] = []

    if ext in AUDIO_EXTENSIONS:
        category = "audio_recording"
        extracted_text, transcript_segments, aud_notes = transcribe_audio_cached(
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
                notes.append(f"Image {img.width}x{img.height}")
                extracted_text = (pytesseract.image_to_string(img) or "").strip()
            except Exception as exc:
                notes.append(f"OCR error: {exc}")
        else:
            notes.append("Pillow/pytesseract unavailable; OCR skipped.")
    elif ext in {".pdf", ".docx", ".xlsx", ".zip"}:
        category = f"{ext.lstrip('.')}_file"
        extracted_text, doc_notes = _extract_doc_or_archive(ext, data)
        notes.extend(doc_notes)
    elif ext in TEXT_EXTENSIONS:
        category = "text_chat_or_log"
        raw = _decode_text(data)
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
        raw = _decode_text(data)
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
    matched_terms: list[str] = []
    for grp, words in RISK_KEYWORDS.items():
        hits = [w for w in words if w in low]
        if hits:
            matched_groups.append(grp)
            matched_terms.extend(hits)

    fin_count = len(phones) + len(upis) + len(ifscs) + len(amounts) + len(wallets)
    it_count = len(ips) + len(urls) + len(emails)
    risk_score = min(
        100,
        (25 if spoof_alert else 0)
        + len(matched_groups) * 22
        + len(set(matched_terms)) * 6
        + min(20, fin_count * 5)
        + min(15, it_count * 5),
    )

    if not extracted_text.strip() and category in {
        "audio_recording", "image_screenshot", "pdf_file", "binary_or_other"
    }:
        verdict = "MANUAL_INSPECTION_REQUIRED"
        action = "No text/transcript recovered; verify offline model/OCR setup or inspect file in a controlled environment."
    elif spoof_alert or risk_score >= 60 or ("remote_access_it" in matched_groups and fin_count >= 1):
        verdict = "CRITICAL_ESCALATION"
        action = "Preserve read-only original, verify SHA-256 hash, and escalate extracted accounts, IPs, URLs, or call segments."
    elif risk_score >= 30 or fin_count >= 1 or it_count >= 1:
        verdict = "MODERATE_REVIEW"
        action = "Cross-check extracted identifiers against case evidence and corroborating records."
    else:
        verdict = "LOW_SIGNAL_ARCHIVE"
        action = "Archive with SHA-256 digest; low automated indicator density."

    return {
        "file_name": clean_name,
        "category": category,
        "sha256": digest,
        "verdict": verdict,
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
