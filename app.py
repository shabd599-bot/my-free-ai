import csv
import hashlib
import io
import json
import math
import os
import re
import struct
import wave
from typing import Any

import pandas as pd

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
}

PHONE_RE = re.compile(r"(?:\+91[\-\s]?)?[6-9]\d{9}")
UPI_RE = re.compile(r"[a-zA-Z0-9.\-_]{2,}@[a-zA-Z]{2,}")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
AMOUNT_RE = re.compile(r"(?:Rs\.?|INR|₹)\s?[\d,]+(?:\.\d{1,2})?", flags=re.IGNORECASE)
WALLET_RE = re.compile(r"\b(?:T[A-Za-z1-9]{33}|0x[a-fA-F0-9]{40})\b")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _decode_bytes_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_from_tabular_or_json(text: str, ext: str) -> str:
    if ext == ".json":
        try:
            parsed = json.loads(text)
            return json.dumps(parsed, indent=2, ensure_ascii=False, default=str)
        except Exception:
            return text
    if ext == ".jsonl":
        lines = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                lines.append(json.dumps(json.loads(line), ensure_ascii=False, default=str))
            except Exception:
                lines.append(line)
        return "\n".join(lines)
    if ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        try:
            buf = io.StringIO(text)
            reader = csv.reader(buf, delimiter=delim)
            rows = [" | ".join(cell.strip() for cell in r if cell.strip()) for r in reader if any(r)]
            return "\n".join(rows) if rows else text
        except Exception:
            return text
    return text


def _extract_from_image(data: bytes) -> tuple[str, list[str]]:
    notes: list[str] = []
    if Image is None:
        return "", ["Pillow is not installed; image OCR skipped."]
    try:
        img = Image.open(io.BytesIO(data))
        notes.append(f"Image size: {img.width}x{img.height}, mode: {img.mode}")
        if pytesseract is None:
            notes.append("pytesseract not installed; image inspected without OCR text.")
            return "", notes
        ocr_text = pytesseract.image_to_string(img) or ""
        return ocr_text.strip(), notes
    except Exception as exc:
        return "", [f"Image parse error: {exc}"]


def _extract_from_audio(filename: str, data: bytes, whisper_dir: str = "models/whisper-small") -> tuple[str, list[str]]:
    notes: list[str] = []
    ext = os.path.splitext(filename.lower())[1]

    # Quick WAV duration/envelope check when WAV
    if ext == ".wav":
        try:
            with wave.open(io.BytesIO(data), "rb") as wf:
                frames = wf.getnframes()
                rate = max(1, wf.getframerate())
                dur = round(frames / rate, 2)
                notes.append(f"WAV duration: {dur}s, sample rate: {rate} Hz")
                raw = wf.readframes(frames)
                if wf.getsampwidth() == 2 and len(raw) >= 2:
                    n_s = len(raw) // 2
                    samples = struct.unpack(f"<{n_s}h", raw[: n_s * 2])
                    rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))
                    notes.append(f"Signal RMS: {rms:.1f}")
        except Exception as exc:
            notes.append(f"WAV header inspection note: {exc}")

    # Offline transcription via faster-whisper if local model directory exists
    if WhisperModel is not None and os.path.isdir(whisper_dir):
        tmp_path = os.path.join(os.environ.get("TEMP", "."), f"sakshya_tmp_{sha256_bytes(data)[:10]}{ext or '.bin'}")
        try:
            with open(tmp_path, "wb") as f:
                f.write(data)
            model = WhisperModel(whisper_dir, device="cpu", compute_type="int8")
            segments, _ = model.transcribe(tmp_path, beam_size=3)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            notes.append(f"Transcribed offline using {whisper_dir}")
            return transcript, notes
        except Exception as exc:
            notes.append(f"Offline transcription error: {exc}")
            return "", notes
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
    else:
        notes.append(f"Offline model folder '{whisper_dir}' not found or faster-whisper unavailable.")
        return "", notes


def resolve_any_file(
    filename: str,
    data: bytes,
    whisper_dir: str = "models/whisper-small",
) -> dict[str, Any]:
    """Resolve any uploaded/ingested file into extracted text, indicators, and a triage decision."""
    clean_name = (filename or "unnamed_file").replace("'", "").strip()
    ext = os.path.splitext(clean_name.lower())[1]
    digest = sha256_bytes(data)
    size_bytes = len(data)

    extracted_text = ""
    category = "other_file"
    notes: list[str] = [f"File size: {size_bytes:,} bytes", f"Extension: {ext or 'none'}"]

    if ext in TEXT_EXTENSIONS or (not ext and _decode_bytes_text(data).isprintable()):
        category = "chat_or_text_log"
        raw_txt = _decode_bytes_text(data)
        extracted_text = _extract_from_tabular_or_json(raw_txt, ext)
    elif ext in IMAGE_EXTENSIONS:
        category = "image_screenshot"
        extracted_text, img_notes = _extract_from_image(data)
        notes.extend(img_notes)
    elif ext in AUDIO_EXTENSIONS:
        category = "audio_recording"
        extracted_text, aud_notes = _extract_from_audio(clean_name, data, whisper_dir=whisper_dir)
        notes.extend(aud_notes)
    else:
        category = "unknown_or_binary"
        decoded = _decode_bytes_text(data)
        printable_ratio = sum(1 for ch in decoded if ch.isprintable() or ch in "\r\n\t") / max(1, len(decoded))
        if printable_ratio > 0.85:
            extracted_text = decoded
            notes.append("Decoded as printable text fallback")
        else:
            notes.append("Binary/unrecognized format; preserved raw hash without guessing content")

    # Extract indicators from whatever text was recovered
    phones = sorted(set(PHONE_RE.findall(extracted_text)))
    upis = sorted(set(u.lower() for u in UPI_RE.findall(extracted_text)))
    ifscs = sorted(set(IFSC_RE.findall(extracted_text.upper())))
    amounts = sorted(set(AMOUNT_RE.findall(extracted_text)))
    wallets = sorted(set(WALLET_RE.findall(extracted_text)))

    low_txt = extracted_text.lower()
    matched_groups: list[str] = []
    keyword_hits: list[str] = []
    for group_name, terms in RISK_KEYWORDS.items():
        hits = [t for t in terms if t in low_txt]
        if hits:
            matched_groups.append(group_name)
            keyword_hits.extend(hits)

    indicator_count = len(phones) + len(upis) + len(ifscs) + len(amounts) + len(wallets)
    risk_score = min(100, len(matched_groups) * 28 + len(set(keyword_hits)) * 8 + min(24, indicator_count * 6))

    # Clear, deterministic decision rule
    if not extracted_text.strip() and category in {"audio_recording", "image_screenshot", "unknown_or_binary"}:
        decision = "UNREADABLE_MANUAL_CHECK"
        action = "No text/transcript recovered automatically; inspect raw file or verify offline OCR/Whisper setup."
    elif risk_score >= 55 or (len(matched_groups) >= 2 and indicator_count >= 1):
        decision = "HIGH_PRIORITY_REVIEW"
        action = "Escalate for fraud/financial correlation: contains high-risk keywords and/or account/contact indicators."
    elif risk_score >= 25 or indicator_count >= 1:
        decision = "MODERATE_REVIEW"
        action = "Queue for analyst verification and cross-check extracted identifiers against case records."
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
        "recommended_action": action,
        "risk_groups": ", ".join(matched_groups) if matched_groups else "None",
        "phones": ", ".join(phones) if phones else "None",
        "upi_ids": ", ".join(upis) if upis else "None",
        "ifsc_codes": ", ".join(ifscs) if ifscs else "None",
        "amounts": ", ".join(amounts) if amounts else "None",
        "wallets": ", ".join(wallets) if wallets else "None",
        "notes": " | ".join(notes),
        "extracted_text": extracted_text,
    }
import pandas as pd
import streamlit as st

from ui.universal_resolver import resolve_any_file


def render_universal_resolver_tab() -> None:
    st.subheader("Universal Evidence Resolver (Audio, Chats, Images, Logs & Any File)")
    st.caption(
        "Ingests any file format offline, computes SHA-256, extracts text/transcripts/OCR when available, "
        "and assigns a triage decision without fabricating missing data."
    )

    whisper_dir = st.text_input("Offline Whisper Model Path", value="models/whisper-small")
    uploaded_files = st.file_uploader(
        "Upload one or more files (any format)",
        accept_multiple_files=True,
    )

    if not uploaded_files:
        st.info("Upload audio recordings, chat exports, screenshots, CSV/JSON/TXT logs, or any file to resolve.")
        return

    results = []
    for f in uploaded_files:
        raw_bytes = f.getvalue()
        res = resolve_any_file(filename=f.name, data=raw_bytes, whisper_dir=whisper_dir)
        results.append(res)

    summary_df = pd.DataFrame([
        {
            "File": r["file_name"],
            "Type": r["category"],
            "Decision": r["decision"],
            "Risk Score": r["risk_score"],
            "Phones": r["phones"],
            "UPI IDs": r["upi_ids"],
            "IFSC": r["ifsc_codes"],
            "Amounts": r["amounts"],
            "SHA-256": r["sha256"][:16] + "...",
        }
        for r in results
    ])
    st.dataframe(summary_df, width="stretch", hide_index=True)

    selected_name = st.selectbox("Inspect Resolved File Details", options=[r["file_name"] for r in results])
    chosen = next(r for r in results if r["file_name"] == selected_name)

    m1, m2, m3 = st.columns(3)
    m1.metric("Decision", chosen["decision"])
    m2.metric("Risk Score", f"{chosen['risk_score']} / 100")
    m3.metric("Category", chosen["category"])

    st.write(f"**Recommended Action:** {chosen['recommended_action']}")
    st.caption(f"Full SHA-256: `{chosen['sha256']}` | Details: {chosen['notes']}")
    st.text_area("Recovered Text / Transcript / OCR Output", value=chosen["extracted_text"], height=220)
