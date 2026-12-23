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

# Optional offline parsers (safe fallbacks if missing)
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


# Regex patterns for forensic & IT artifact extraction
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


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_magic_mismatch(ext: str, data: bytes) -> str:
    """Flag potential extension spoofing (a common forensic red flag)."""
    head = data[:8]
    for sig, expected in MAGIC_SIGNATURES.items():
        if head.startswith(sig):
            if expected == ".zip_or_office" and ext in {".zip", ".docx", ".xlsx", ".pptx"}:
                return ""
            if expected != ext and not (expected == ".jpg" and ext in {".jpg", ".jpeg"}):
                return f"Signature mismatch: header looks like {expected} but extension is {ext or 'none'}"
    return ""


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _fmt_ts(seconds: float) -> str:
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"


def transcribe_audio_offline(
    filename: str,
    data: bytes,
    whisper_dir: str = "models/whisper-small",
) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Transcribe audio offline with timestamped segments using faster-whisper."""
    notes: list[str] = []
    seg_rows: list[dict[str, Any]] = []
    ext = os.path.splitext(filename.lower())[1]

    if ext == ".wav":
        try:
            with wave.open(io.BytesIO(data), "rb") as wf:
                frames = wf.getnframes()
                rate = max(1, wf.getframerate())
                dur = round(frames / rate, 2)
                notes.append(f"WAV {dur}s @ {rate} Hz, {wf.getnchannels()} ch")
                raw = wf.readframes(frames)
                if wf.getsampwidth() == 2 and len(raw) >= 2:
                    n_s = len(raw) // 2
                    samples = struct.unpack(f"<{n_s}h", raw[: n_s * 2])
                    rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))
                    notes.append(f"Signal RMS: {rms:.1f}")
        except Exception as exc:
            notes.append(f"WAV header note: {exc}")

    if WhisperModel is None:
        notes.append("faster-whisper is not installed; install it or transcribe externally.")
        return "", seg_rows, notes

    if not os.path.isdir(whisper_dir):
        notes.append(f"Offline Whisper folder '{whisper_dir}' not found; place model files locally.")
        return "", seg_rows, notes

    tmp_dir = os.environ.get("TEMP") or os.environ.get("TMP") or "."
    tmp_path = os.path.join(tmp_dir, f"sakshya_aud_{sha256_bytes(data)[:12]}{ext or '.bin'}")
    try:
        with open(tmp_path, "wb") as f:
            f.write(data)
        model = WhisperModel(whisper_dir, device="cpu", compute_type="int8")
        segments, info = model.transcribe(tmp_path, beam_size=5, vad_filter=True)
        notes.append(f"Detected language: {info.language} (prob={info.language_probability:.2f})")

        lines: list[str] = []
        for seg in segments:
            text = seg.text.strip()
            if not text:
                continue
            stamp = f"[{_fmt_ts(seg.start)} - {_fmt_ts(seg.end)}]"
            lines.append(f"{stamp} {text}")
            seg_rows.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": text})
        return "\n".join(lines), seg_rows, notes
    except Exception as exc:
        notes.append(f"Offline transcription error: {exc}")
        return "", seg_rows, notes
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _extract_pdf_text(data: bytes) -> tuple[str, list[str]]:
    if PdfReader is None:
        return "", ["pypdf not installed; PDF text extraction skipped."]
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip(), [f"PDF pages read: {len(reader.pages)}"]
    except Exception as exc:
        return "", [f"PDF parse error: {exc}"]


def _extract_docx_text(data: bytes) -> tuple[str, list[str]]:
    if python_docx is None:
        return "", ["python-docx not installed; DOCX extraction skipped."]
    try:
        doc = python_docx.Document(io.BytesIO(data))
        paras = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paras), [f"DOCX paragraphs read: {len(paras)}"]
    except Exception as exc:
        return "", [f"DOCX parse error: {exc}"]


def _extract_xlsx_text(data: bytes) -> tuple[str, list[str]]:
    if openpyxl is None:
        return "", ["openpyxl not installed; XLSX extraction skipped."]
    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        lines: list[str] = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            lines.append(f"--- Sheet: {sheet_name} ---")
            for row in ws.iter_rows(values_only=True):
                vals = [str(c).strip() for c in row if c is not None and str(c).strip()]
                if vals:
                    lines.append(" | ".join(vals))
        wb.close()
        return "\n".join(lines), [f"XLSX sheets read: {len(wb.sheetnames)}"]
    except Exception as exc:
        return "", [f"XLSX parse error: {exc}"]


def _inspect_zip_safely(data: bytes) -> tuple[str, list[str]]:
    """List and hash entries inside a ZIP without extracting to disk (zip-slip safe)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            lines = []
            for info in infos[:200]:
                lines.append(f"{info.filename} ({info.file_size:,} B)")
            note = f"ZIP entries listed: {len(infos)} (read-only metadata inspection)"
            return "\n".join(lines), [note]
    except Exception as exc:
        return "", [f"ZIP inspection error: {exc}"]


def analyze_file_as_forensic_expert(
    filename: str,
    data: bytes,
    whisper_dir: str = "models/whisper-small",
) -> dict[str, Any]:
    """Ingest any file, transcribe audio if applicable, extract artifacts, and issue a forensic triage decision."""
    clean_name = (filename or "unnamed_file").replace("'", "").strip()
    ext = os.path.splitext(clean_name.lower())[1]
    digest = sha256_bytes(data)
    notes: list[str] = [f"Size: {len(data):,} bytes", f"Extension: {ext or 'none'}"]

    spoof_alert = detect_magic_mismatch(ext, data)
    if spoof_alert:
        notes.append(spoof_alert)

    extracted_text = ""
    transcript_segments: list[dict[str, Any]] = []
    category = "unknown_or_binary"

    if ext in AUDIO_EXTENSIONS:
        category = "audio_recording"
        extracted_text, transcript_segments, aud_notes = transcribe_audio_offline(clean_name, data, whisper_dir)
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
            notes.append("Pillow/pytesseract unavailable; image OCR skipped.")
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
            notes.append("Decoded as printable text fallback")
        else:
            notes.append("Binary preserved with SHA-256 without guessing contents.")

    # Extract financial + IT artifacts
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
    score = min(
        100,
        (25 if spoof_alert else 0)
        + len(matched_groups) * 22
        + len(set(matched_terms)) * 6
        + min(20, fin_count * 5)
        + min(15, it_count * 5),
    )

    if not extracted_text.strip() and category in {"audio_recording", "image_screenshot", "pdf_document", "unknown_or_binary"}:
        verdict = "MANUAL_INSPECTION_REQUIRED"
        action = "Automated extraction returned no readable content; verify local parser/Whisper setup or inspect in a sandbox."
    elif spoof_alert or score >= 60 or ("remote_access_it" in matched_groups and fin_count >= 1):
        verdict = "CRITICAL_ESCALATION"
        action = "Preserve original copy read-only, log SHA-256 hash, correlate extracted accounts/IPs/URLs, and flag for senior IT/cybercell review."
    elif score >= 30 or fin_count >= 1 or it_count >= 1:
        verdict = "MODERATE_REVIEW"
        action = "Cross-check extracted phone numbers, handles, IFSC codes, IPs, and URLs against related case exhibits."
    else:
        verdict = "LOW_SIGNAL_ARCHIVE"
        action = "Archive with SHA-256 chain hash; no high-risk indicators detected by automated rules."

    return {
        "file_name": clean_name,
        "category": category,
        "sha256": digest,
        "verdict": verdict,
        "risk_score": score,
        "spoof_alert": spoof_alert or "None",
        "recommended_action": action,
        "risk_groups": ", ".join(matched_groups) if matched_groups else "None",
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
