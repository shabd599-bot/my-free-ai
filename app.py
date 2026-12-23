import csv
import hashlib
import io
import json
import math
import os
import re
import struct
import wave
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

st.set_page_config(
    page_title="SAKSHYA | Offline Forensic & Trail Workbench",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = timezone(timedelta(hours=5, minutes=30))
TWO_STEP_PASSCODE = "202608"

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

DEFAULT_STATE: dict[str, Any] = {
    "vault": [],
    "log": [],
    "entities": [],
    "bank_hops": [],
    "pins": [],
    "resolved_files": [],
    "two_step_verified": False,
    "verified_officer": "",
    "tamper_demo": False,
}

for key, default_val in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = [] if isinstance(default_val, list) else default_val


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


def _decode_bytes(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "utf-16", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_structured_text(raw_text: str, ext: str) -> str:
    if ext == ".json":
        try:
            return json.dumps(json.loads(raw_text), indent=2, ensure_ascii=False, default=str)
        except Exception:
            return raw_text
    if ext == ".jsonl":
        out = []
        for line in raw_text.splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                out.append(json.dumps(json.loads(s), ensure_ascii=False, default=str))
            except Exception:
                out.append(s)
        return "\n".join(out)
    if ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        try:
            reader = csv.reader(io.StringIO(raw_text), delimiter=delim)
            rows = [" | ".join(c.strip() for c in r if c.strip()) for r in reader if any(r)]
            return "\n".join(rows) if rows else raw_text
        except Exception:
            return raw_text
    return raw_text


def _extract_image_text(data: bytes) -> tuple[str, list[str]]:
    notes: list[str] = []
    if Image is None:
        return "", ["Pillow not installed; OCR skipped."]
    try:
        img = Image.open(io.BytesIO(data))
        notes.append(f"Image {img.width}x{img.height} ({img.mode})")
        if pytesseract is None:
            notes.append("pytesseract not installed; OCR skipped.")
            return "", notes
        return (pytesseract.image_to_string(img) or "").strip(), notes
    except Exception as exc:
        return "", [f"Image error: {exc}"]


def _extract_audio_text(filename: str, data: bytes, whisper_dir: str) -> tuple[str, list[str]]:
    notes: list[str] = []
    ext = os.path.splitext(filename.lower())[1]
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

    if WhisperModel is not None and os.path.isdir(whisper_dir):
        tmp_dir = os.environ.get("TEMP") or os.environ.get("TMP") or "."
        tmp_path = os.path.join(tmp_dir, f"sakshya_aud_{sha256_bytes(data)[:10]}{ext or '.bin'}")
        try:
            with open(tmp_path, "wb") as f:
                f.write(data)
            model = WhisperModel(whisper_dir, device="cpu", compute_type="int8")
            segments, _ = model.transcribe(tmp_path, beam_size=3)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
            notes.append(f"Transcribed offline ({whisper_dir})")
            return transcript, notes
        except Exception as exc:
            notes.append(f"Whisper error: {exc}")
            return "", notes
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
    notes.append(f"Whisper model '{whisper_dir}' unavailable; metadata only.")
    return "", notes


def resolve_any_file(filename: str, data: bytes, whisper_dir: str = "models/whisper-small") -> dict[str, Any]:
    clean_name = clean_str(filename, "unnamed_file")
    ext = os.path.splitext(clean_name.lower())[1]
    digest = sha256_bytes(data)
    size_bytes = len(data)
    notes: list[str] = [f"Size: {size_bytes:,} B", f"Ext: {ext or 'none'}"]
    category = "binary_or_other"
    extracted_text = ""

    decoded_preview = _decode_bytes(data)
    if ext in TEXT_EXTENSIONS or (not ext and decoded_preview.isprintable()):
        category = "chat_or_text_log"
        extracted_text = _extract_structured_text(decoded_preview, ext)
    elif ext in IMAGE_EXTENSIONS:
        category = "image_screenshot"
        extracted_text, img_notes = _extract_image_text(data)
        notes.extend(img_notes)
    elif ext in AUDIO_EXTENSIONS:
        category = "audio_recording"
        extracted_text, aud_notes = _extract_audio_text(clean_name, data, whisper_dir)
        notes.extend(aud_notes)
    else:
        printable_ratio = sum(1 for ch in decoded_preview if ch.isprintable() or ch in "\r\n\t") / max(1, len(decoded_preview))
        if printable_ratio > 0.85:
            category = "text_fallback"
            extracted_text = decoded_preview
            notes.append("Decoded as printable text")
        else:
            notes.append("Non-text binary preserved with SHA-256")

    phones = sorted(set(PHONE_RE.findall(extracted_text)))
    upis = sorted(set(u.lower() for u in UPI_RE.findall(extracted_text)))
    ifscs = sorted(set(IFSC_RE.findall(extracted_text.upper())))
    amounts = sorted(set(AMOUNT_RE.findall(extracted_text)))
    wallets = sorted(set(WALLET_RE.findall(extracted_text)))

    low = extracted_text.lower()
    matched_groups: list[str] = []
    hits_all: list[str] = []
    for grp, words in RISK_KEYWORDS.items():
        hits = [w for w in words if w in low]
        if hits:
            matched_groups.append(grp)
            hits_all.extend(hits)

    ind_count = len(phones) + len(upis) + len(ifscs) + len(amounts) + len(wallets)
    risk_score = min(100, len(matched_groups) * 28 + len(set(hits_all)) * 8 + min(24, ind_count * 6))

    if not extracted_text.strip() and category in {"audio_recording", "image_screenshot", "binary_or_other"}:
        decision = "UNREADABLE_MANUAL_CHECK"
        action = "No text/transcript recovered automatically; inspect raw file or check offline OCR/Whisper setup."
    elif risk_score >= 55 or (len(matched_groups) >= 2 and ind_count >= 1):
        decision = "HIGH_PRIORITY_REVIEW"
        action = "Escalate for fraud/financial correlation: multiple risk signals or indicators detected."
    elif risk_score >= 25 or ind_count >= 1:
        decision = "MODERATE_REVIEW"
        action = "Review extracted indicators and cross-check against case records."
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
        "phones": ", ".join(phones) if phones else "None",
        "upi_ids": ", ".join(upis) if upis else "None",
        "ifsc_codes": ", ".join(ifscs) if ifscs else "None",
        "amounts": ", ".join(amounts) if amounts else "None",
        "wallets": ", ".join(wallets) if wallets else "None",
        "notes": " | ".join(notes),
        "extracted_text": extracted_text,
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


# --- Sidebar ---
with st.sidebar:
    st.markdown("### SAKSHYA Offline Desk")
    if st.button("Load Sample Offline Data", width="stretch", type="primary"):
        load_sample_case()
        st.rerun()
    if st.button("Clear Workspace", width="stretch"):
        for k, v in DEFAULT_STATE.items():
            st.session_state[k] = [] if isinstance(v, list) else v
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


# --- Header Metrics ---
st.title("SAKSHYA Offline Forensic Workbench")
st.caption("Offline file resolver, money-trail flow, and coordinate distance calculation (no external map tiles).")

m1, m2, m3 = st.columns(3)
m1.metric("Resolved Files", len(st.session_state.get("resolved_files", [])))
m2.metric("Trail Records", len(st.session_state.get("bank_hops", [])))
m3.metric("Custody Blocks", len(st.session_state.get("log", [])))

tab_resolver, tab_trail_geo, tab_custody = st.tabs([
    "1. Universal File Resolver",
    "2. Money Trail & Offline Distance",
    "3. Custody Log",
])

# --- Tab 1: Universal File Resolver ---
with tab_resolver:
    st.subheader("Universal File Resolver & Triage Decision")
    whisper_path = st.text_input("Local Whisper Model Directory", value="models/whisper-small")
    files = st.file_uploader("Upload any file type (audio, chat, image, log, CSV, JSON, binary)", accept_multiple_files=True)

    if files:
        batch_results: list[dict[str, Any]] = []
        for f in files:
            res = resolve_any_file(f.name, f.getvalue(), whisper_dir=whisper_path)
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
                "File": r["file_name"],
                "Category": r["category"],
                "Decision": r["decision"],
                "Risk Score": r["risk_score"],
                "Phones": r["phones"],
                "UPIs": r["upi_ids"],
                "IFSCs": r["ifsc_codes"],
                "Amounts": r["amounts"],
                "Wallets": r["wallets"],
                "SHA-256": r["sha256"][:16] + "...",
            }
            for r in stored_files
        ])
        st.dataframe(sum_df, width="stretch", hide_index=True)

        pick_name = st.selectbox("Inspect Resolved File", options=[r["file_name"] for r in stored_files])
        chosen = next(r for r in stored_files if r["file_name"] == pick_name)
        st.write(f"**Decision:** `{chosen['decision']}` ({chosen['risk_score']}/100) — {chosen['recommended_action']}")
        st.caption(f"SHA-256: `{chosen['sha256']}` | {chosen['notes']}")
        st.text_area("Extracted Content", value=chosen["extracted_text"], height=200)
    else:
        st.info("Upload files above to extract indicators, compute SHA-256 hashes, and generate triage decisions.")

# --- Tab 2: Combined Money Trail & Offline Coordinate Distance ---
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

# --- Tab 3: Custody Log ---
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
