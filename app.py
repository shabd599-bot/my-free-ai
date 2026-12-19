
        ("Leads reviewed by a human (accept / edit / reject)", 15,
         _frac(len([x for x in leads if x["status"] != "new"]), len(leads)) if n else 0.0,     # an empty case earns nothing
         "Review findings in the Intelligence tab."),
        ("Timeline has 5+ timestamped events", 5, 1.0 if n_events >= 5 else n_events / 5, "Analyse more evidence."),
    ]
    out = [{"item": a, "max": b, "earned": round(b * c, 1), "gap": "" if c >= 0.999 else d} for a, b, c, d in items]
    return round(sum(i["earned"] for i in out)), out
~~~~

### File 20: `sakshya/questions.py`

*Put it at:* `sakshya/questions.py`  -  *What it does:* M7: questions from templates (never from an AI).

~~~~python
"""M7  Question assistant: evidence-backed questions for the interrogation, built from templates
(so numbers, times and IDs can never be altered)."""
import pandas as pd

from . import db, engine


def generate(con):
    qs = []
    # 1. accounts that received money from several different payers
    tx = pd.read_sql_query("SELECT * FROM transactions WHERE amount IS NOT NULL AND payee IS NOT NULL", con)
    if not tx.empty:
        for payee, g in tx.groupby("payee"):
            if g["payer"].nunique() >= 2:
                srcs = "; ".join(db.cite(con, e, "payment screenshot") for e in g["evidence_id"])
                qs.append({"question": f"Account {payee} received \u20b9{g['amount'].sum():,.0f} from {g['payer'].nunique()} different "
                                       f"payers between {g['ts'].min()} and {g['ts'].max()}. Who operates this account and "
                                       "how do you know each of these payers?", "sources": srcs})
        relays = set(tx["payer"]) & set(tx["payee"])
        for r in sorted(relays):
            out = tx[tx["payer"] == r]
            srcs = "; ".join(db.cite(con, e, "payment screenshot") for e in out["evidence_id"])
            qs.append({"question": f"Account {r} received money and then sent \u20b9{out['amount'].sum():,.0f} onward to "
                                   f"{', '.join(sorted(set(out['payee'])))}. Why was the money forwarded?", "sources": srcs})
    # 2. identifiers shared between complaints
    for _, r in engine.shared_identifiers(con).head(6).iterrows():
        first = r["evidence"].split(", ")[0]
        qs.append({"question": f"The {r['type']} {r['identifier']} appears in {r['n_evidence']} evidence items "
                               f"({r['evidence']}). What is your connection to it?",
                   "sources": "; ".join(db.cite(con, e, "cross-evidence link") for e in r["evidence"].split(", "))})
    # 3. reviewed-or-new findings from audio and chat
    for f in con.execute("SELECT * FROM findings WHERE module IN ('M2','M3','M6') AND severity='lead' "
                         "AND status!='rejected' ORDER BY id").fetchall():
        if f["module"] == "M2":
            qs.append({"question": f"Recording {f['evidence_id']} shows a possible edit point ({f['title']}). "
                                   "Where is the original recording and which device made it?",
                       "sources": db.cite(con, f["evidence_id"], f["location"])})
        elif f["module"] == "M6":
            qs.append({"question": f"{f['detail']} Please explain.", "sources": db.cite(con, f["evidence_id"], f["location"])})
        elif f["title"].startswith("High-risk"):
            qs.append({"question": f"Explain this message ({f['location']}): \"{f['detail'][:160]}\"",
                       "sources": db.cite(con, f["evidence_id"], f["location"])})
    return qs
~~~~

### File 21: `sakshya/alibi.py`

*Put it at:* `sakshya/alibi.py`  -  *What it does:* M6: alibi cross-check.

~~~~python
"""M6  Alibi cross-check: a person says 'my phone was off / I was asleep 12:00-14:00'.
Find evidence events that the same person's identifiers INITIATED inside that window."""
import pandas as pd

from . import db, engine, timecheck


def add_alibi(con, person, identifiers, start_ts, end_ts, claim):
    con.execute("INSERT INTO alibis(person,identifiers,start_ts,end_ts,claim) VALUES (?,?,?,?,?)",
                (person, identifiers, start_ts, end_ts, claim))
    con.commit()


def check_alibis(con) -> pd.DataFrame:
    con.execute("DELETE FROM findings WHERE module='M6' AND status='new'")
    off = timecheck.offsets(con)
    rows = []
    for a in con.execute("SELECT * FROM alibis").fetchall():
        ids = [engine.normalize_ident(x) for x in a["identifiers"].split(",") if x.strip()]
        if not ids:
            continue
        q = "SELECT * FROM events WHERE who IN (%s) AND ts!='' ORDER BY ts" % ",".join("?" * len(ids))
        for e in con.execute(q, ids).fetchall():
            # same clock correction as the timeline (tab 8), so both tabs always agree
            when = pd.Timestamp(e["ts"]) + pd.Timedelta(minutes=timecheck.shift(off, e["evidence_id"]))
            if not pd.Timestamp(a["start_ts"]) <= when <= pd.Timestamp(a["end_ts"]):
                continue
            rows.append({"person": a["person"], "claim": a["claim"], "window": f"{a['start_ts']} to {a['end_ts']}",
                         "conflicting_event": e["description"], "time": str(when),
                         "source": db.cite(con, e["evidence_id"], e["location"])})
            db.add_finding(con, "M6", "lead", f"Possible alibi conflict: {a['person']}",
                           f"Claim: {a['claim']} ({a['start_ts']} to {a['end_ts']}). Evidence shows: "
                           f"{e['description']} at {when}. Could be explained by someone else using the device.",
                           e["evidence_id"], e["location"])
    con.commit()
    return pd.DataFrame(rows)
~~~~

**Check:** Tab 5: choose a finding -> original chat lines appear with an arrow on the exact line. Tab 8: slider + 'Time zones & timeline integrity' (clocks table). Tab 9: gauge (about 70). Tab 7: type person V Rathore, number 9000011144, 07/12/2026 12:00 to 14:00, then 'Add alibi claim' and 'Check alibis' -> conflict; 'Generate questions' -> 14 questions.

---

## Stage 8 - Test suite with known answers

**Timetable slot:** Day 2, 06:15-08:30 (before mentor round 2)

**Goal:** Labelled test files + the harness that measures what the tool found, missed and flagged wrongly.

### File 22: `make_test_suite.py`

*Put it at:* `make_test_suite.py`  -  *What it does:* Creates demo_data/test_suite/ with truth.json. Run: python make_test_suite.py

~~~~python
"""Creates TEST data WITH KNOWN ANSWERS in demo_data/test_suite (all synthetic).
It deliberately contains normal inputs, noisy inputs, false alarms and cases the tool handles badly.
Run:  python make_test_suite.py"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path("demo_data/test_suite")
OUT.mkdir(parents=True, exist_ok=True)
SR = 8000

# ---------------------------------------------------------------- 1. labelled chat (known answers)
# (sender, message, truth, why-it-is-interesting)
CHAT = [
    ("+91 90000 11122", "Main CBI officer bol raha hoon, aapke naam par arrest warrant hai.", "scam", "normal scam"),
    ("+91 90000 11122", "Abhi turant safe account me paise transfer kijiye warna giraftari hogi.", "scam", "normal scam"),
    ("Mummy", "Beta, dinner ke liye kab aa rahe ho?", "benign", "normal chat"),
    ("+91 90000 11122", "Verification ke liye \u20b950,000 UPI se bhejiye, refundable hai.", "scam", "soft payment demand (expected MISS)"),
    ("+91 90000 11122", "\u0906\u092a\u0915\u0947 \u0928\u093e\u092e \u092a\u0930 \u0917\u093f\u0930\u092b\u094d\u0924\u093e\u0930\u0940 \u0935\u093e\u0930\u0902\u091f \u0939\u0948, \u0924\u0941\u0930\u0902\u0924 \u092a\u0948\u0938\u0947 \u091f\u094d\u0930\u093e\u0902\u0938\u092b\u0930 \u0915\u0930\u0947\u0902\u0964", "scam", "Devanagari script (expected MISS)"),
    ("Aunty", "Kal ek officer ne bola ki arrest ho jayega. Ye scam hai, kisi ko paise transfer mat karna.", "benign", "warning message (expected FALSE ALARM)"),
    ("+91 90000 11133", "Customs officer here. Your parcel has drugs. Transfer money immediately.", "scam", "English scam"),
    ("Office", "Meeting 5 baje hai, agenda bhej dena.", "benign", "normal chat"),
    ("Friend", "Passport police verification ke liye kal aana hai.", "benign", "genuine police mention (possible false alarm)"),
    ("SBI-ALERT", "SBI Alert: Rs. 12,000 transfer to your account is blocked pending verification. Visit branch urgent.", "benign", "genuine bank alert (expected FALSE ALARM)"),
    ("+91 90000 11133", "Sir, aapka case close ho jayega bas security deposit jama kijiye. Jaldi.", "scam", "normal scam"),
    ("Papa", "Haan main kal office aaunga, tum chinta mat karo.", "benign", "normal chat"),
    ("Friend", "Happy birthday! Party ke liye UPI se paise bhej dena.", "benign", "benign money talk"),
    ("+91 90000 11133", "Madam police station se bol raha hu, line par rahiye, disconnect mat kijiye.", "scam", "normal scam"),
    ("Teacher", "Exam ka result aaj hi aayega, deadline 5 baje hai.", "benign", "normal chat"),
]
lines = ["10/12/2026, 09:55 am - Messages and calls are end-to-end encrypted."]
truth_chat = []
for i, (who, msg, label, note) in enumerate(CHAT):
    lines.append(f"10/12/2026, 10:{i:02d} am - {who}: {msg}")
    truth_chat.append({"line": i + 2, "label": label, "note": note, "text": msg})
(OUT / "chat_labelled.txt").write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------- 2. UPI screenshots: clean / noisy / blurred / tiny
def font(size, bold=False):
    names = (["DejaVuSans-Bold.ttf", "arialbd.ttf"] if bold else ["DejaVuSans.ttf", "arial.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def upi_image(amount, payee, upi, payer, utr, when):
    img = Image.new("RGB", (1000, 1100), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 60), "Payment Successful", font=font(44, True), fill="black")
    d.text((60, 190), f"\u20b9 {amount}", font=font(84, True), fill="black")
    d.text((60, 340), f"Paid to: {payee}", font=font(36), fill="black")
    d.text((60, 410), f"To UPI ID: {upi}", font=font(36), fill="black")
    d.text((60, 500), f"From: {payer}", font=font(34), fill="black")
    d.text((60, 620), f"UPI Transaction ID: {utr}", font=font(34), fill="black")
    d.text((60, 700), when, font=font(36), fill="black")
    d.text((60, 780), "Status: Completed", font=font(36), fill="black")
    return img


rng = np.random.default_rng(5)
OCR_CASES = [  # file, amount, payee upi, utr, condition
    ("ocr_clean_1.png", "25,000", "rohit.store@okaxis", "712300000001", "clean"),
    ("ocr_clean_2.png", "1,80,000", "meena.ent@oksbi", "712300000002", "clean"),
    ("ocr_noisy.png", "62,500", "asha.traders@ybl", "712300000003", "noisy + tilted"),
    ("ocr_blurred.png", "48,000", "deepak.pay@okicici", "712300000004", "heavily blurred"),
    ("ocr_tiny.png", "9,999", "kiran.shop@paytm", "712300000005", "tiny low-resolution"),
]
truth_ocr = []
for fn, amt, upi, utr, cond in OCR_CASES:
    img = upi_image(amt, "TEST PAYEE", upi, "TEST PAYER (test.payer@oksbi)", utr, "10 Dec 2026, 11:15 AM")
    if cond.startswith("noisy"):
        arr = np.asarray(img.rotate(2.5, fillcolor="white"), dtype=float)
        arr = np.clip(arr + rng.normal(0, 38, arr.shape), 0, 255).astype("uint8")
        img = Image.fromarray(arr)
    elif cond.startswith("heavily"):
        img = img.filter(ImageFilter.GaussianBlur(9))
    elif cond.startswith("tiny"):
        img = img.resize((200, 220)).resize((1000, 1100))
    img.save(OUT / fn)
    truth_ocr.append({"file": fn, "amount": float(amt.replace(",", "")), "upi": upi, "utr": utr, "condition": cond})


# ---------------------------------------------------------------- 3. audio: clean / spliced / no hum
def segment(seconds, f_base, noise_level, seed, hum=True):
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    wander = np.cumsum(r.normal(0, 0.0004, n // 80 + 2))
    wander = np.interp(np.arange(n), np.arange(len(wander)) * 80, wander)
    wander = f_base + 0.04 * np.tanh(wander * 30)
    phase = 2 * np.pi * np.cumsum(wander) / SR
    mains = (0.02 * np.sin(phase) + 0.03 * np.sin(2 * phase)) if hum else 0
    noise = r.normal(0, noise_level, n)
    env = np.clip(np.sin(2 * np.pi * 0.35 * t + r.uniform(0, 6)), 0, None) ** 0.5
    voice = np.convolve(r.normal(0, 0.12, n) * env, np.ones(4) / 4, mode="same")
    return mains + noise + voice


sf.write(OUT / "audio_clean.wav", (segment(30, 50.0, 0.004, 11) * 0.9).astype(np.float32), SR)
sf.write(OUT / "audio_spliced.wav",
         (np.concatenate([segment(15, 50.0, 0.004, 11), segment(15, 50.25, 0.0008, 77)]) * 0.9).astype(np.float32), SR)
sf.write(OUT / "audio_no_hum.wav", (segment(30, 50.0, 0.004, 21, hum=False) * 0.9).astype(np.float32), SR)
truth_audio = [{"file": "audio_clean.wav", "expect": "clean"},
               {"file": "audio_spliced.wav", "expect": "edit"},
               {"file": "audio_no_hum.wav", "expect": "no_hum"}]

(OUT / "truth.json").write_text(json.dumps({"chat": truth_chat, "ocr": truth_ocr, "audio": truth_audio}, indent=1),
                                encoding="utf-8")
print("test suite created:", sorted(p.name for p in OUT.iterdir()))
~~~~

### File 23: `sakshya/evaluate.py`

*Put it at:* `sakshya/evaluate.py`  -  *What it does:* Runs the tests and computes honest numbers.

~~~~python
"""Test the tool against examples with KNOWN ANSWERS and report what it found, what it missed and what it flagged wrongly.
(The organisers ask for exactly this: normal inputs, noisy inputs, and at least one case handled poorly.)
Test data: python make_test_suite.py   ->  demo_data/test_suite/  (chat, screenshots, audio, truth.json)"""
import json
import os
import shutil
import stat
from contextlib import closing
from pathlib import Path

import pandas as pd

from . import audio_enf, chat, db, engine, ocr_money, pipeline, timecheck, vault

SUITE = Path("demo_data/test_suite")
FLAG_AT = 3            # a chat message counts as 'flagged' at this score (same rule the app uses for the timeline)
KNOWN_CASE = {         # the 11 synthetic files of the known-answer case: file -> (type, whose evidence, source)
    "complaint1_suman_chat.txt": ("chat", "Complaint-1 Suman Verma", "Exported from complainant's WhatsApp"),
    "complaint2_ramesh_chat.txt": ("chat", "Complaint-2 Ramesh Gupta", "Exported from complainant's WhatsApp"),
    "complaint3_neha_chat.txt": ("chat", "Complaint-3 Neha Kapoor", "Exported from complainant's WhatsApp"),
    "call_logs.csv": ("calls", "Telecom records (all)", "Provided by telecom operator"),
    "upi1_suman.png": ("upi", "Complaint-1 Suman Verma", "Screenshot from complainant's phone"),
    "upi2_ramesh.png": ("upi", "Complaint-2 Ramesh Gupta", "Screenshot from complainant's phone"),
    "upi3_neha.png": ("upi", "Complaint-3 Neha Kapoor", "Screenshot from complainant's phone"),
    "upi4_mule1_forward.png": ("upi", "Seized mule phone 1", "Screenshot from seized device"),
    "upi5_mule2_forward.png": ("upi", "Seized mule phone 2", "Screenshot from seized device"),
    "voicenote_original.wav": ("audio", "Complaint-1 Suman Verma", "Call recording from complainant's phone"),
    "voicenote_spliced.wav": ("audio", "Complaint-3 Neha Kapoor", "Call recording from complainant's phone"),
}
EXPECTED_LINKS = {     # links deliberately planted in the known-answer case (the answer key)
    "kaushal.trades@okaxis", "anil.ent@oksbi", "inspector vikram rathore", "+919000011122", "+919000011133",
    "+919000011144", "9000011144@ybl", "http://cbi-verify-india.example/case/7781"}


def _fresh(name):
    def force(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    shutil.rmtree(Path("data") / name, onerror=force) if (Path("data") / name).exists() else None
    return db.open_case(name)


def chat_rows(truth):
    scores = {m["line"]: chat.score_message(m["text"]) for m in chat.parse_chat(SUITE / "chat_labelled.txt")}
    rows = []
    for t in truth["chat"]:
        score, cats = scores[t["line"]]
        flagged, is_scam = score >= FLAG_AT, t["label"] == "scam"
        outcome = ("correct" if flagged == is_scam else "MISSED" if is_scam else "FALSE ALARM")
        rows.append(dict(test="Chat flagging", item=f"line {t['line']}", input=t["text"][:72], expected=t["label"],
                         got=f"score {score} ({', '.join(cats) or 'no match'})", outcome=outcome, note=t["note"]))
    return rows


def ocr_rows(truth):
    rows = []
    for t in truth["ocr"]:
        try:
            tx = ocr_money.parse_upi_text(ocr_money.ocr_image(str(SUITE / t["file"])))
        except Exception as e:                       # e.g. Tesseract missing
            tx = {"error": str(e)[:60]}
        pairs = [("amount", t["amount"], tx.get("amount")), ("payee UPI", t["upi"], (tx.get("payee") or "").lower()),
                 ("UTR", t["utr"], tx.get("utr"))]
        for field, exp, got in pairs:
            ok = (abs(float(got) - exp) < 0.5) if field == "amount" and got not in (None, "") else (got == exp)
            rows.append(dict(test="OCR fields", item=f"{t['file']} / {field}", input=t["condition"], expected=str(exp),
                             got=str(got) if got not in (None, "") else "(nothing read)",
                             outcome="correct" if ok else "WRONG", note=t["condition"]))
    return rows


def audio_rows(truth):
    names = {"clean": "no edit found", "edit": "edit point flagged", "no_hum": "no usable hum (inconclusive)"}
    rows = []
    for t in truth["audio"]:
        x, sr = audio_enf.load_mono(SUITE / t["file"])
        r = audio_enf.analyse_array(x, sr)
        got = "no_hum" if not r["hum_found"] else ("edit" if (r["jumps"] or r["noise_steps"]) else "clean")
        rows.append(dict(test="Audio ENF", item=t["file"], input="30 s recording", expected=names[t["expect"]],
                         got=names[got], outcome="correct" if got == t["expect"] else "WRONG", note=""))
    return rows


def seal_known_case(con, folder, actor):
    """Tests only (tab 12 and tests/): seal the 11 known-answer files.  Returns how many were new."""
    n = 0
    for name, (kind, owner, note) in KNOWN_CASE.items():
        n += vault.add_evidence(con, folder, name, (Path("demo_data") / name).read_bytes(), kind, owner, note, actor)[1]
    return n


def link_rows():
    con, folder = _fresh("_eval_link")
    with closing(con):                           # Windows cannot delete this test case on the next run while it is open
        seal_known_case(con, folder, "evaluator")
        pipeline.run_all(con, "evaluator")
        found = {str(v).lower() for v in engine.shared_identifiers(con)["identifier"]}
    rows = [dict(test="Cross-complaint links", item=link, input="planted link", expected="found",
                 got="found" if link in found else "not found", outcome="correct" if link in found else "MISSED",
                 note="") for link in sorted(EXPECTED_LINKS)]
    for extra in sorted(found - EXPECTED_LINKS):
        rows.append(dict(test="Cross-complaint links", item=extra, input="not planted", expected="not linked",
                         got="linked", outcome="FALSE ALARM", note="check by hand"))
    return rows


def timezone_rows():
    """A chat exported in UTC next to a payment screenshot in IST: the clash must be flagged, then vanish once the clock is set."""
    con, folder = _fresh("_eval_tz")
    demo = Path("demo_data")
    msgs = chat.parse_chat(demo / "complaint1_suman_chat.txt")
    text = "\n".join(f"{m['ts'] - pd.Timedelta(minutes=330):%d/%m/%Y, %I:%M %p} - {m['sender']}: {m['text']}" for m in msgs)
    with closing(con):
        cid, _ = vault.add_evidence(con, folder, "suman_chat_utc.txt", text.encode("utf-8"), "chat",
                                    "Complaint-1 Suman Verma", "export is in UTC", "evaluator")
        uid, _ = vault.add_evidence(con, folder, "upi1_suman.png", (demo / "upi1_suman.png").read_bytes(), "upi",
                                    "Complaint-1 Suman Verma", "screenshot (IST)", "evaluator")
        chat.analyse_chat(con, cid, "evaluator")
        ocr_money.analyse_upi(con, uid, "evaluator")
        before = int((timecheck.integrity(con)["check"] == "conflict").sum())
        timecheck.set_tz(con, cid, 0, "evaluator")
        after = int((timecheck.integrity(con)["check"] == "conflict").sum())
    return [dict(test="Time-zone alignment", item="chat in UTC + payment in IST", input="clock not set",
                 expected="1 conflict flagged", got=f"{before} conflict(s)", outcome="correct" if before == 1 else "WRONG", note=""),
            dict(test="Time-zone alignment", item="same data after clock set to UTC", input="clock set by team",
                 expected="0 conflicts", got=f"{after} conflict(s)", outcome="correct" if after == 0 else "WRONG", note="")]


def run_all():
    if not (SUITE / "truth.json").exists():
        raise FileNotFoundError("Run  python make_test_suite.py  first (it creates demo_data/test_suite).")
    truth = json.loads((SUITE / "truth.json").read_text(encoding="utf-8"))
    df = pd.DataFrame(chat_rows(truth) + ocr_rows(truth) + audio_rows(truth) + link_rows() + timezone_rows())
    return df, summarise(df, truth)


def summarise(df, truth):
    c = df[df["test"] == "Chat flagging"]
    exp_scam = c["expected"] == "scam"
    tp = int((exp_scam & (c["outcome"] == "correct")).sum())
    fn = int((exp_scam & (c["outcome"] == "MISSED")).sum())
    fp = int((c["outcome"] == "FALSE ALARM").sum())
    tn = int((~exp_scam & (c["outcome"] == "correct")).sum())
    o = df[df["test"] == "OCR fields"].copy()
    o["condition"] = o["note"]
    by_cond = (o.assign(ok=o["outcome"] == "correct").groupby("condition")["ok"].mean() * 100).round(0).to_dict()
    a = df[df["test"] == "Audio ENF"]
    l = df[df["test"] == "Cross-complaint links"]
    return {"chat": {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
                     "precision": round(100 * tp / max(tp + fp, 1)), "recall": round(100 * tp / max(tp + fn, 1))},
            "ocr_by_condition": by_cond, "ocr_overall": round(100 * (o["outcome"] == "correct").mean()),
            "audio": f"{int((a['outcome'] == 'correct').sum())}/{len(a)}",
            "links": f"{int((l['outcome'] == 'correct').sum())}/{len(EXPECTED_LINKS)} planted links found, "
                     f"{int((l['outcome'] == 'FALSE ALARM').sum())} extra",
            "time zone": "pass" if (df[df["test"] == "Time-zone alignment"]["outcome"] == "correct").all() else "FAIL"}
~~~~

**Check:** Tab 12 -> Run the test suite: chat precision 62%, recall 71%; OCR 73% (blurred 0%); audio 3/3; links 8/8; time-zone test pass.

---

## Stage 9 - Report and certificates

**Timetable slot:** Day 2, 10:30-13:30

**Goal:** Draft Section 63 BSA certificates and the case-package PDF.

### File 24: `sakshya/report.py`

*Put it at:* `sakshya/report.py`  -  *What it does:* Certificates + case package (PDF).

~~~~python
"""Export: Section 63 BSA certificate (DRAFT) per record, and the court-ready case package PDF."""
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import db, questions, readiness, replay

# The built-in PDF fonts have no rupee sign (it prints as a black box).  DejaVu Sans has one and comes with matplotlib.
pdfmetrics.registerFont(TTFont("DejaVu", str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf")))
ST = getSampleStyleSheet()
SMALL = ST["BodyText"].clone("small", fontName="DejaVu", fontSize=7, leading=9)


def _table(rows, widths, header=True):
    # escape(): evidence can contain < and >, which reportlab would read as tags and silently drop
    data = [[Paragraph(escape(str(c)), SMALL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef7")))
    t.setStyle(TableStyle(style))
    return t


def make_certificate(con, folder, ev_id, actor):
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    out = Path(folder) / "exports" / f"Section63_certificate_{ev_id}.pdf"
    out.parent.mkdir(exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm)
    s = [Paragraph("CERTIFICATE UNDER SECTION 63 OF THE BHARATIYA SAKSHYA ADHINIYAM, 2023", ST["Title"]),
         Paragraph("<b>DRAFT generated by SAKSHYA - final wording must follow the Schedule to the Act; "
                   "verify with a legal expert before use.</b>", ST["BodyText"]), Spacer(1, 6),
         Paragraph("<b>Part A - to be completed by the party / person in charge of the device</b>", ST["Heading3"]),
         _table([["Name & designation", "__________________________"],
                 ["Device / source", ev["source_note"] or "__________________________"],
                 ["Electronic record", f"{ev['filename']} ({ev['kind']}), {ev['size']} bytes"],
                 ["Evidence ID", ev["id"]], ["Sealed in SAKSHYA on", ev["added_at"]],
                 ["Hash algorithm", "SHA-256"], ["Hash value", ev["sha256"]]], [45 * mm, 120 * mm], header=False),
         Spacer(1, 8),
         Paragraph("I certify that the above electronic record was produced from the computer / communication device "
                   "described, that the device was in regular use and operating properly, and that the information "
                   "reproduced is derived from data stored in the ordinary course of activity.", ST["BodyText"]),
         Spacer(1, 18), Paragraph("Signature: ____________________     Date: ______________", ST["BodyText"]),
         Spacer(1, 14),
         Paragraph("<b>Part B - to be completed by the expert</b>", ST["Heading3"]),
         Paragraph("Name & qualification: ______________________________<br/><br/>"
                   "Hash recomputed and matches: Yes / No<br/><br/>Signature: ____________________     Date: ____________",
                   ST["BodyText"])]
    doc.build(s)
    con.execute("UPDATE evidence SET cert=1 WHERE id=?", (ev_id,))
    con.commit()
    db.log_custody(con, ev_id, "CERT_DRAFT_GENERATED", actor, out.name)
    return out


def _graph_png(con, path):
    tx = pd.read_sql_query("SELECT * FROM transactions WHERE payee IS NOT NULL", con)
    if tx.empty:
        return None
    g = nx.DiGraph()
    for _, r in tx.iterrows():
        g.add_edge(r["payer"], r["payee"], label=f"Rs {r['amount']:,.0f}" if pd.notna(r["amount"]) else "?")
    plt.figure(figsize=(8, 4.6))
    pos = nx.spring_layout(g, seed=3, k=1.2)
    nx.draw(g, pos, with_labels=True, node_size=1500, node_color="#cfe3ff", font_size=6, arrows=True)
    nx.draw_networkx_edge_labels(g, pos, nx.get_edge_attributes(g, "label"), font_size=6)
    plt.savefig(path, dpi=160)
    plt.close()
    return path


def make_case_package(con, folder, actor, case_name="Case"):
    out = Path(folder) / "exports" / f"{db.safe_name(case_name)}_case_package.pdf"
    out.parent.mkdir(exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm)
    s = [Paragraph(f"SAKSHYA - Case package: {escape(case_name)}", ST["Title"]),
         Paragraph(f"Generated {db.now()} by {escape(actor)}. Findings are investigative leads for human review, not verdicts. "
                   "Demo data is synthetic.", ST["BodyText"]), Spacer(1, 6)]
    score, items = readiness.compute(con)
    s += [Paragraph(f"Documentation readiness: {score}/100", ST["Heading2"]),
          _table([["Check", "Points", "Gap"]] + [[i["item"], f"{i['earned']}/{i['max']}", i["gap"]] for i in items],
                 [85 * mm, 20 * mm, 75 * mm])]
    ok, bad = db.verify_chain(con)
    s += [Spacer(1, 6), Paragraph("1. Evidence register", ST["Heading2"]),
          _table([["ID", "File", "Type", "Owner", "SHA-256", "Sealed"]] +
                 [[e["id"], e["filename"], e["kind"], e["owner"], e["sha256"], e["added_at"]]
                  for e in con.execute("SELECT * FROM evidence ORDER BY id")],
                 [14 * mm, 42 * mm, 12 * mm, 30 * mm, 62 * mm, 22 * mm]),
          Paragraph(f"Custody chain integrity: {'INTACT' if ok else 'BROKEN at entry ' + str(bad)}", ST["BodyText"])]
    s += [Paragraph("2. Findings (with reviewer decision)", ST["Heading2"]),
          _table([["Module", "Finding", "Detail", "Source", "Decision"]] +
                 [[f["module"], f["title"], f["detail"][:230], db.cite(con, f["evidence_id"], f["location"]),
                   f["status"] + (f" - {f['note']}" if f["note"] else "")]
                  for f in con.execute("SELECT * FROM findings ORDER BY id")],
                 [14 * mm, 38 * mm, 60 * mm, 45 * mm, 25 * mm])]
    png = _graph_png(con, Path(folder) / "exports" / "money_trail.png")
    s += [PageBreak(), Paragraph("3. Money trail", ST["Heading2"])]
    if png:
        s.append(Image(str(png), width=180 * mm, height=103 * mm))
    ev_df = replay.events_df(con)
    s += [Paragraph("4. Unified timeline", ST["Heading2"]),
          _table([["Time", "Type", "Event", "Source"]] +
                 [[r["ts"], r["kind"], r["description"], r["source"]] for _, r in ev_df.iterrows()],
                 [34 * mm, 14 * mm, 86 * mm, 48 * mm])]
    qs = questions.generate(con)
    s += [Paragraph("5. Suggested questions (evidence-backed)", ST["Heading2"]),
          _table([["#", "Question", "Evidence"]] + [[i + 1, q["question"], q["sources"]] for i, q in enumerate(qs)],
                 [8 * mm, 112 * mm, 62 * mm])]
    s += [Paragraph("6. Chain of custody log", ST["Heading2"]),
          _table([["Time", "Evidence", "Action", "Actor", "Entry hash"]] +
                 [[c["ts"], c["evidence_id"], c["action"], c["actor"], c["entry_hash"][:20]]
                  for c in con.execute("SELECT * FROM custody ORDER BY id")],
                 [32 * mm, 18 * mm, 45 * mm, 30 * mm, 57 * mm])]
    doc.build(s)
    db.log_custody(con, "CASE", "CASE_PACKAGE_EXPORTED", actor, out.name)
    return out
~~~~

**Check:** Tab 11: generate certificates, build the PDF, download it. Tab 9 readiness rises from about 70 to about 85.

---

## Stage 10 - Tests, documents, hand-off

**Timetable slot:** Day 2, 14:30-16:30 (final testing) - freeze code at 16:00

**Goal:** Automatic tests, README with setup steps, credits, one-click launcher.

### File 25: `tests/smoke_test.py`

*Put it at:* `tests/smoke_test.py`  -  *What it does:* Checks every backend module.

~~~~python
"""Run:  python tests/smoke_test.py   -> seals the known-answer case and checks every module works."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sakshya import (alibi, board, db, engine, evaluate, pipeline, qa, questions, readiness, replay, report, source_view,
                     timecheck, vault)

con, folder = evaluate._fresh("_test")          # deletes the old test case first (sealed files are read-only)
assert evaluate.seal_known_case(con, folder, "tester") == 11
problems = pipeline.run_all(con, "tester")
assert not problems, problems

assert db.verify_chain(con)[0], "custody chain broken"
res = vault.verify_all(con, "tester")
assert all(r["ok"] for r in res)
txs = con.execute("SELECT COUNT(*) FROM transactions WHERE amount IS NOT NULL AND payee IS NOT NULL").fetchone()[0]
assert txs == 5, f"expected 5 payments, got {txs}"
trail = {(r["payer"], r["payee"], int(r["amount"])) for r in con.execute("SELECT * FROM transactions")}
assert trail == {("suman.v@oksbi", "kaushal.trades@okaxis", 49000), ("ramesh.g@okicici", "anil.ent@oksbi", 75000),
                 ("neha.k@ybl", "kaushal.trades@okaxis", 120000), ("kaushal.trades@okaxis", "9000011144@ybl", 115000),
                 ("anil.ent@oksbi", "9000011144@ybl", 70000)}, f"wrong money trail: {trail}"
shared = engine.shared_identifiers(con)
print(shared[["type", "identifier", "n_evidence"]].to_string())
assert "+919000011122" in set(shared["identifier"]), "scammer phone should link chats and call log"
assert "inspector vikram rathore" in {v.lower() for v in shared["identifier"]}, "alias should link complaints"
audio = [dict(r) for r in con.execute("SELECT * FROM findings WHERE module='M2'")]
assert any("edit point" in a["title"] for a in audio), "spliced voice note should be flagged"
assert not any("edit point" in a["title"] and a["evidence_id"] == "EV-010" for a in audio), "original must not be flagged"

alibi.add_alibi(con, "V Rathore (suspect)", "9000011144", "2026-12-07 12:00:00", "2026-12-07 14:00:00",
                "Phone was switched off, I was at a hospital")
conf = alibi.check_alibis(con)
print(conf[["person", "conflicting_event", "time"]].to_string())
assert len(conf) >= 1

qs = questions.generate(con)
print(f"{len(qs)} questions; first: {qs[0]['question'][:120]}")
assert len(qs) >= 5

ans = qa.answer(con, "kitna paisa transfer karne ko kaha")
print(ans["mode"], "->", ans["sources"][0]["text"][:90], "|", ans["sources"][0]["cite"])
ans2 = qa.answer(con, "who received money from Neha Kapoor")
print(ans2["sources"][0]["text"][:100])

df = replay.events_df(con)
assert len(df) >= 10 and replay.timeline_figure(df) is not None
html = board.build_board(con)
assert "vis-network" in html or "vis" in html and len(html) > 5000
integ = timecheck.integrity(con)
assert not (integ["check"] == "conflict").any(), "the known-answer case should have no time clashes"
ctx = source_view.context(con, "EV-001", "line 8")
assert ctx["kind"] == "chat" and len(ctx["rows"]) >= 4 and (ctx["rows"][""] == "\u25b6").sum() == 1
print("readiness before certs:", readiness.compute(con)[0])
for ev in vault.list_evidence(con):
    report.make_certificate(con, folder, ev["id"], "tester")
score, items = readiness.compute(con)
print("readiness after certs:", score)
pdf = report.make_case_package(con, folder, "tester", "Demo")
assert pdf.exists() and pdf.stat().st_size > 5000
# tamper test: edit a stored file -> must be caught
p = Path(con.execute("SELECT stored_path FROM evidence WHERE id='EV-001'").fetchone()[0])
p.chmod(0o644); p.write_text(p.read_text() + "x")
bad = [r for r in vault.verify_all(con, "tester") if not r["ok"]]
assert [b["id"] for b in bad] == ["EV-001"], bad
print("ALL CHECKS PASSED")
~~~~

### File 26: `tests/eval_test.py`

*Put it at:* `tests/eval_test.py`  -  *What it does:* Checks the known-answer results.

~~~~python
"""Run:  python tests/eval_test.py  -> runs the known-answer test suite and checks the headline results."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sakshya import evaluate

df, s = evaluate.run_all()
print(s)
assert s["audio"] == "3/3", s["audio"]
assert s["time zone"] == "pass"
assert s["links"].startswith("8/8"), s["links"]
assert s["ocr_by_condition"]["clean"] == 100.0, s["ocr_by_condition"]
assert s["chat"]["fp"] >= 1 and s["chat"]["fn"] >= 1, "the suite must contain a false alarm and a miss"
print("EVAL TEST PASSED")
~~~~

### File 27: `tests/app_test.py`

*Put it at:* `tests/app_test.py`  -  *What it does:* Clicks through the whole app without a browser.

~~~~python
"""Run:  python tests/app_test.py  -> clicks through the Streamlit app without a browser."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest

from sakshya import db, evaluate


def check(what):
    """Look for errors after EVERY click: the next click would hide them."""
    assert not at.exception, (what, [e.value for e in at.exception])
    assert not at.get("help_info"), f"{what}: Streamlit's own help text is printed on the page"


con, folder = evaluate._fresh("apptest")        # deletes the old test case first (sealed files are read-only)
evaluate.seal_known_case(con, folder, "tester")  # seal the 11 known-answer files
con.close()
at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=180).run()
at.text_input(key="case_name").set_value("apptest").run()
for key in ["analyse_all", "verify", "run_enf", "run_chat", "run_ocr", "save_tx", "rebuild", "save_review", "qa_ask",
            "check_alibi", "gen_q", "save_clocks", "make_certs", "make_pkg", "run_eval", "run_eval"]:
    at.button(key=key).click().run()
    check(key)
con, _ = db.open_case("apptest")
for (fid,) in con.execute("SELECT id FROM findings ORDER BY id").fetchall():      # the original record behind every finding must open
    at.selectbox(key="src_pick").set_value(fid).run()
    check(f"original record of finding {fid}")
assert len(at.tabs) == 12, len(at.tabs)
print("app ran clean; tabs:", len(at.tabs), "| metrics:",
      [(m.label, m.value) for m in at.metric if m.label.startswith(("Chat", "OCR", "Audio"))])
~~~~

### File 28: `README.md`

*Put it at:* `README.md`  -  *What it does:* Setup + run + limitations (the organisers want clear setup steps).

~~~~markdown
# SAKSHYA - offline AI workbench for digital evidence

**Team SAKSHYA - Dayalbagh Educational Institute - Surakshit Bharat Innovation Challenge**
User: a cyber-crime investigator or evidence reviewer. SAKSHYA gives *leads* that a human verifies; it never decides guilt.
Everything runs on one laptop, offline. All demo data is **synthetic**.

## Run it (Windows; Mac/Linux: use `source venv/bin/activate`)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python make_demo_data.py        # fake case: chats, UPI screenshots, call log, audio
python make_test_suite.py       # labelled test files with known answers
streamlit run app.py            # opens http://localhost:8501
```
You also need **Tesseract OCR** installed (reads text from screenshots). On Windows the app finds it in `C:\Program Files\Tesseract-OCR` by itself.
Optional: ffmpeg (only for .m4a and other rare audio formats), Ollama (local LLM).

- PowerShell says "running scripts is disabled"? Use the Command Prompt, or double-click `run_app.bat`.
- Start again with an empty app: close it, then run `rmdir /s /q data` in the Command Prompt. This deletes every case.

## Try it in 2 minutes
1. Type a case name in the sidebar. In tab 1, upload the files from `demo_data/` (or a test-case folder), fill in whose evidence they are, and click **Seal evidence**. Then click **Analyse everything** in the sidebar.
2. Tabs: 1 Vault, 3 Chats, 4 UPI, 5 Links, 10 Board, 6 Ask, 8 Replay, 12 Test results, 11 Export.

## Check that it works
```
python tests/smoke_test.py      # ends with ALL CHECKS PASSED
python tests/eval_test.py       # known-answer tests: EVAL TEST PASSED
python tests/app_test.py        # clicks through the app without a browser
```

## What is where
| Folder / file | Role |
|---|---|
| `app.py` | FRONTEND (Streamlit): 12 tabs |
| `sakshya/*.py` | BACKEND: vault, chat, OCR, audio, links, Q&A, timeline, tests, report |
| `data/<case>/` | created at run time: SQLite database + sealed read-only evidence copies |
| `demo_data/`, `demo_data/test_suite/` | synthetic inputs and labelled test inputs (`truth.json` = answer key) |
| `.streamlit/config.toml` | keeps the app private to this laptop and offline (no usage statistics) |
| `CREDITS.md` | libraries, tools and starter code we used |

## Known limitations (measured on our small synthetic suite - see tab 12)
- Chat flagging is a Hinglish keyword rulebook: it misses soft payment demands and Devanagari script, and raises false alarms on genuine warnings and bank alerts.
- OCR fails on heavily blurred or tiny screenshots. Payments are logged as `PAYMENT_READ_BY_OCR` until a person checks them in tab 4 (`PAYMENT_CONFIRMED`).
- Save forwarded screenshots as .png, or choose the type `upi` when sealing: .jpg files are treated as photos, and photos are stored but not analysed.
- Text in Hindi script shows as empty boxes in the PDF.
- Audio (ENF) check only works when the recording contains mains hum; otherwise it says "inconclusive".
- Section 63 BSA certificates are DRAFTS for a legal expert to validate.
~~~~

### File 29: `CREDITS.md`

*Put it at:* `CREDITS.md`  -  *What it does:* What you used and what you built (fill in the 'Starter code' line honestly).

~~~~markdown
# Credits - what we used and what we built

## What our team built (written for this challenge)
All code in `app.py`, `sakshya/`, `tests/`, `make_demo_data.py`, `make_test_suite.py`: evidence vault with hash-chained custody log,
Hinglish chat rulebook, UPI-screenshot parser, ENF (mains-hum) audio check, cross-evidence link engine, cited Q&A,
time-zone alignment and integrity checks, alibi check, question templates, readiness score, report/certificate generator, test harness.

## Libraries and tools (not written by us)
Python standard library (sqlite3, hashlib) - Streamlit (web UI) - pandas, NumPy, SciPy, soundfile (data and audio maths) -
scikit-learn (TF-IDF search) - Tesseract OCR with pytesseract and Pillow (text from images) - networkx, pyvis (evidence board) -
Plotly, matplotlib (charts) - reportlab (PDF) - requests.
Optional: Ollama with a local model (only phrases already-retrieved evidence; answers are fact-checked) and ffmpeg (audio conversion).
Please see each project's own licence.

## Data
No real case data. All chats, screenshots, call logs and audio are synthetic and generated by our scripts
(`make_demo_data.py`, `make_test_suite.py`). Names, numbers and UPI IDs are invented.

## Starter code
FILL IN HONESTLY BEFORE SUBMITTING: say whether any code was prepared before 22 Dec 09:00 and what you wrote during the event.

## External services
None. Nothing is uploaded anywhere.
~~~~

### File 30: `run_app.bat`

*Put it at:* `run_app.bat`  -  *What it does:* Double-click launcher for Windows.

~~~~text
@echo off
call venv\Scripts\activate
streamlit run app.py
~~~~

**Check:** python tests/smoke_test.py -> ALL CHECKS PASSED;  python tests/eval_test.py -> EVAL TEST PASSED;  python tests/app_test.py -> 'app ran clean; tabs: 12'.# SAKSHYA CODE BOOK (CVS Version) - every file, in build order

Team SAKSHYA - Surakshit Bharat Innovation Challenge, finale 22-23 Dec 2026.
This is the **complete, tested code** of the project (CVS Version, 19 Dec 2026: v2 plus all fixes, no demo loader, no example values, Clear all stored data in the sidebar). Each stage lists the files to create, **where to put them**, the code, and a check.
Copy a file's code into a new file with exactly the path shown (paths are relative to your project folder `sakshya/`).

> Check the organisers' rules before using pre-written code, and list it honestly in CREDITS.md.
> All demo data is synthetic. SAKSHYA gives leads for human review; it never decides guilt.

## Folder map

~~~~
sakshya/                     <- project folder (any name)
  app.py                     FRONTEND (Streamlit, 12 tabs)
  requirements.txt  README.md  CREDITS.md  run_app.bat
  .streamlit/config.toml     Streamlit settings: this laptop only, offline
  make_demo_data.py  make_test_suite.py
  demo_data/                 created by the two make_*.py scripts (synthetic inputs)
    test_suite/              labelled test inputs + truth.json (the answer key)
  data/<case>/               created at run time: sakshya.db + sealed evidence/
  tests/                     smoke_test.py  eval_test.py  app_test.py
  sakshya/                   BACKEND package (the inner folder)
    __init__.py  db.py  vault.py  engine.py  chat.py  calls.py  pipeline.py  ocr_money.py
    board.py  audio_enf.py  llm.py  qa.py  timecheck.py  source_view.py  replay.py
    readiness.py  questions.py  alibi.py  report.py  evaluate.py
~~~~


---

## Stage 0 - Setup

**Timetable slot:** Day 1, before 09:00 (install at home / during check-in)

**Goal:** Install Python 3.11+, VS Code, Tesseract. Create the project folder, the virtual environment and these two files.

### File 1: `requirements.txt`

*Put it at:* `requirements.txt`  -  *What it does:* Library list. Then run: pip install -r requirements.txt

~~~~text
streamlit>=1.68
pandas
numpy
scipy
soundfile
scikit-learn
pytesseract
Pillow
networkx
pyvis
plotly
reportlab
matplotlib
requests
~~~~

### File 2: `sakshya/__init__.py`

*Put it at:* `sakshya/__init__.py`  -  *What it does:* Makes the folder sakshya/ a Python package (the inner folder).

~~~~python
"""SAKSHYA - offline AI workbench for digital evidence (starter kit)."""
~~~~

### File 31: `.streamlit/config.toml`

*Put it at:* `.streamlit/config.toml` (a folder named `.streamlit`, with the dot)  -  *What it does:* Streamlit settings: private to this laptop, offline, no e-mail question.

~~~~toml
[server]
address = "localhost"          # only this laptop can open the app (the default lets everyone on the same Wi-Fi in)
showEmailPrompt = false        # do not stop at an "Email:" question on the first start

[browser]
gatherUsageStats = false       # send no usage statistics: the app stays offline
~~~~

**Check:** python -c "import streamlit, pytesseract; print(pytesseract.get_tesseract_version())"  -> prints a version number. If it says Tesseract is not in your PATH but `C:\Program Files\Tesseract-OCR\tesseract.exe` exists, carry on: the app finds it there.

---

## Stage 1 - Vault + frontend

**Timetable slot:** Day 1, 09:00-10:30 (build clock starts)

**Goal:** Backend: database + tamper-evident custody log + sealing files. Frontend: the whole app.py. It is built so that each tab switches itself on when its backend files exist.

### File 3: `sakshya/db.py`

*Put it at:* `sakshya/db.py`  -  *What it does:* Database (SQLite) and the hash-chained custody log.

~~~~python
"""Database + tamper-evident custody log.  Everything else in SAKSHYA stores its data here.

Why SQLite?  It is one single file, needs no server, works fully offline, and Python
has it built in (no install).
"""
import hashlib
import os
import re
import shutil
import sqlite3
import stat
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS evidence(
  id TEXT PRIMARY KEY, filename TEXT, stored_path TEXT, kind TEXT, owner TEXT,
  sha256 TEXT, size INTEGER, source_note TEXT, added_at TEXT,
  cert INTEGER DEFAULT 0, analysed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS custody(
  id INTEGER PRIMARY KEY AUTOINCREMENT, evidence_id TEXT, action TEXT, actor TEXT,
  detail TEXT, ts TEXT, prev_hash TEXT, entry_hash TEXT);
CREATE TABLE IF NOT EXISTS entities(
  id INTEGER PRIMARY KEY AUTOINCREMENT, etype TEXT, value TEXT, evidence_id TEXT,
  location TEXT, snippet TEXT);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, kind TEXT, who TEXT, actors TEXT,
  description TEXT, evidence_id TEXT, location TEXT);
CREATE TABLE IF NOT EXISTS transactions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, evidence_id TEXT, ts TEXT, payer TEXT,
  payee TEXT, amount REAL, utr TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS findings(
  id INTEGER PRIMARY KEY AUTOINCREMENT, module TEXT, severity TEXT, title TEXT,
  detail TEXT, evidence_id TEXT, location TEXT, status TEXT DEFAULT 'new', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS alibis(
  id INTEGER PRIMARY KEY AUTOINCREMENT, person TEXT, identifiers TEXT,
  start_ts TEXT, end_ts TEXT, claim TEXT);
CREATE TABLE IF NOT EXISTS board_links(
  id INTEGER PRIMARY KEY AUTOINCREMENT, a TEXT, b TEXT, label TEXT);
"""


def now():
    return datetime.now().isoformat(sep=" ", timespec="seconds")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def safe_name(case_name: str) -> str:
    """A case name that Windows accepts as a folder name: 'FIR 12/2026' -> 'FIR 12-2026'."""
    return re.sub(r'[\\/:*?"<>|]+', "-", case_name).strip(" .") or "untitled_case"


def open_case(case_name: str, root: str = "data"):
    """Create (or open) a case folder and return (connection, folder)."""
    folder = Path(root) / safe_name(case_name)
    (folder / "evidence").mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(folder / "sakshya.db", check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    OPEN.append(con)
    return con, folder


OPEN = []      # every case database opened, so that "Clear all stored data" can close them before deleting


def delete_all_cases(root: str = "data"):
    """Close every open case and delete the whole data folder: cases, sealed copies, logs and exports."""
    for c in OPEN:
        try:
            c.close()
        except Exception:
            pass
    OPEN.clear()

    def unlock(func, path, _):                  # sealed copies are read-only: unlock, then delete
        os.chmod(path, stat.S_IWRITE)
        func(path)
    if Path(root).exists():
        shutil.rmtree(root, onerror=unlock)


# ---------- evidence ids and citations ----------
def next_evidence_id(con) -> str:
    n = con.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
    return f"EV-{n + 1:03d}"


def hash8(con, evidence_id) -> str:
    r = con.execute("SELECT sha256 FROM evidence WHERE id=?", (evidence_id,)).fetchone()
    return r["sha256"][:8] if r else "????????"


def cite(con, evidence_id, location) -> str:
    """Every finding points back to its source: evidence id + hash prefix + location."""
    return f"{evidence_id} \u2022 #{hash8(con, evidence_id)} \u2022 {location}"


# ---------- custody chain (each row contains the hash of the row before it) ----------
def log_custody(con, evidence_id, action, actor, detail=""):
    row = con.execute("SELECT entry_hash FROM custody ORDER BY id DESC LIMIT 1").fetchone()
    prev = row["entry_hash"] if row else "GENESIS"
    ts = now()
    entry = sha256_text(f"{prev}|{evidence_id}|{action}|{actor}|{detail}|{ts}")
    con.execute(
        "INSERT INTO custody(evidence_id,action,actor,detail,ts,prev_hash,entry_hash) VALUES (?,?,?,?,?,?,?)",
        (evidence_id, action, actor, detail, ts, prev, entry))
    con.commit()


def verify_chain(con):
    """Re-compute the chain. Returns (True, None) or (False, id_of_first_bad_row)."""
    prev = "GENESIS"
    for r in con.execute("SELECT * FROM custody ORDER BY id"):
        expect = sha256_text(f"{prev}|{r['evidence_id']}|{r['action']}|{r['actor']}|{r['detail']}|{r['ts']}")
        if r["prev_hash"] != prev or r["entry_hash"] != expect:
            return False, r["id"]
        prev = r["entry_hash"]
    return True, None


# ---------- findings / events helpers ----------
def add_finding(con, module, severity, title, detail, evidence_id, location):
    dup = con.execute(
        "SELECT 1 FROM findings WHERE module=? AND title=? AND evidence_id=? AND location=?",
        (module, title, evidence_id, location)).fetchone()
    if dup:
        return
    con.execute(
        "INSERT INTO findings(module,severity,title,detail,evidence_id,location) VALUES (?,?,?,?,?,?)",
        (module, severity, title, detail, evidence_id, location))
    con.commit()


def add_event(con, ts, kind, who, actors, description, evidence_id, location):
    con.execute(
        "INSERT INTO events(ts,kind,who,actors,description,evidence_id,location) VALUES (?,?,?,?,?,?,?)",
        (ts, kind, who, actors, description, evidence_id, location))


def clear_evidence_rows(con, evidence_id, module=None):
    """Make analysis re-runnable: remove what an earlier run stored (reviewed findings are kept)."""
    con.execute("DELETE FROM entities WHERE evidence_id=?", (evidence_id,))
    con.execute("DELETE FROM events WHERE evidence_id=?", (evidence_id,))
    con.execute("DELETE FROM transactions WHERE evidence_id=?", (evidence_id,))
    con.execute("DELETE FROM findings WHERE evidence_id=? AND status='new' AND module!='M14'", (evidence_id,))
    con.commit()
~~~~

### File 4: `sakshya/vault.py`

*Put it at:* `sakshya/vault.py`  -  *What it does:* Seal evidence: hash it, store a read-only copy, log it, verify it later.

~~~~python
"""M1  Evidence Vault & Custody: hash every file the moment it arrives, keep a chain of custody."""
import os
from pathlib import Path

from . import db

KIND_BY_EXT = {".txt": "chat", ".csv": "calls", ".png": "upi", ".jpg": "photo", ".jpeg": "photo",
               ".wav": "audio", ".mp3": "audio", ".ogg": "audio", ".opus": "audio",
               ".m4a": "audio", ".flac": "audio"}
KINDS = ["chat", "calls", "upi", "audio", "photo", "other"]


def guess_kind(filename: str) -> str:
    return KIND_BY_EXT.get(Path(filename).suffix.lower(), "other")


def add_evidence(con, folder, filename, data: bytes, kind, owner, source_note, actor):
    """Seal one file. Returns (evidence_id, is_new)."""
    digest = db.sha256_bytes(data)
    dup = con.execute("SELECT id FROM evidence WHERE sha256=?", (digest,)).fetchone()
    if dup:                                   # same bytes already in the vault
        return dup["id"], False
    ev_id = db.next_evidence_id(con)
    dest = Path(folder) / "evidence" / f"{ev_id}_{Path(filename).name}"
    dest.write_bytes(data)
    try:
        os.chmod(dest, 0o444)                 # read-only copy; the original is never touched again
    except OSError:
        pass
    con.execute(
        "INSERT INTO evidence(id,filename,stored_path,kind,owner,sha256,size,source_note,added_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (ev_id, filename, str(dest), kind, owner, digest, len(data), source_note, db.now()))
    con.commit()
    db.log_custody(con, ev_id, "SEALED", actor, f"sha256={digest}; size={len(data)}; source={source_note}")
    return ev_id, True


def verify_all(con, actor):
    """Re-hash every stored file. A changed byte = TAMPER_ALERT in the custody log."""
    results = []
    for ev in con.execute("SELECT * FROM evidence ORDER BY id").fetchall():
        try:
            now_hash = db.sha256_bytes(Path(ev["stored_path"]).read_bytes())
        except FileNotFoundError:
            now_hash = "MISSING"
        ok = now_hash == ev["sha256"]
        db.log_custody(con, ev["id"], "VERIFIED_OK" if ok else "TAMPER_ALERT", actor,
                       f"recomputed={now_hash[:16]}")
        results.append({"id": ev["id"], "file": ev["filename"], "ok": ok})
    return results


def list_evidence(con, kind=None):
    if kind:
        return con.execute("SELECT * FROM evidence WHERE kind=? ORDER BY id", (kind,)).fetchall()
    return con.execute("SELECT * FROM evidence ORDER BY id").fetchall()
~~~~

### File 5: `app.py`

*Put it at:* `app.py`  -  *What it does:* FRONTEND: all 12 tabs. Paste it ONCE now; later tabs appear as you add backend files.

~~~~python
"""SAKSHYA - run with:  streamlit run app.py

This is the FRONTEND.  Each tab is one small function (tab_xxx) that calls the BACKEND files in sakshya/.
A tab switches itself on as soon as the backend files it needs exist, so you can build step by step."""
import importlib
from datetime import date, datetime, time

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from sakshya import db, vault                      # the two files every step needs

st.set_page_config(page_title="SAKSHYA", page_icon="\U0001F50E", layout="wide")

WHY = {}                                           # module name -> why it could not be loaded


def opt(name):
    """Load sakshya/<name>.py if it exists.  Returns None (and remembers why) if it does not yet."""
    try:
        return importlib.import_module(f"sakshya.{name}")
    except ModuleNotFoundError as e:
        WHY[name] = ("file not written yet" if e.name == f"sakshya.{name}"
                     else f"it needs {e.name!r}: install it with  pip install -r requirements.txt")
        return None


MODS = {n: opt(n) for n in ["engine", "pipeline", "chat", "calls", "ocr_money", "audio_enf", "board", "llm", "qa",
                            "readiness", "replay", "alibi", "questions", "report", "timecheck", "source_view",
                            "evaluate"]}
engine, pipeline, chat, calls, ocr_money, audio_enf, board, llm, qa, readiness, replay, alibi, questions, report, \
    timecheck, source_view, evaluate = MODS.values()


@st.cache_resource
def get_case(name):
    return db.open_case(name)


# ------------------------------------------------------------------ sidebar
st.sidebar.title("\U0001F50E SAKSHYA")
st.sidebar.caption("Offline AI workbench for digital evidence")
case_name = st.sidebar.text_input("Case name", "", placeholder="e.g. FIR 12/2026", key="case_name")
actor = st.sidebar.text_input("Your name (goes in the custody log)", "Investigator", key="actor")
con, folder = get_case(case_name)
if st.session_state.get("shown_case") != case_name:      # another case was opened: forget the results of the previous one
    for k in [k for k in st.session_state if k == "pkg" or k.startswith(("chat_EV", "enf_EV", "ocr_EV", "edit_EV"))]:
        del st.session_state[k]
    st.session_state["shown_case"] = case_name
if pipeline is not None:
    if st.sidebar.button("Analyse everything", key="analyse_all"):
        with st.spinner("Reading chats, OCR-ing screenshots, checking audio..."):
            problems = pipeline.run_all(con, actor)
        st.sidebar.success("Done")
        for p in problems:
            st.sidebar.warning(p)
n_ev = con.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
st.sidebar.metric("Evidence items", n_ev)
st.sidebar.caption("SAKSHYA gives investigative LEADS for human review. It never decides guilt.")
with st.sidebar.expander("Clear all stored data"):
    st.caption("Deletes every case on this laptop: sealed copies, findings, custody logs and exports. "
               "Your original files are not touched. This cannot be undone.")
    sure = st.checkbox("I understand, delete everything", key="wipe_sure")
    if st.button("Delete all cases", key="wipe", disabled=not sure):
        get_case.clear()
        db.delete_all_cases()
        st.session_state.clear()
        st.rerun()


def show_html(html, height):
    """st.iframe is the new name of components.html (falls back for older Streamlit)."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height, scrolling=True)


def pick(kind, key):
    items = vault.list_evidence(con, kind)
    if not items:
        st.info(f"No '{kind}' evidence yet - add it in the Vault tab.")
        return None
    labels = {e["id"]: f"{e['id']} - {e['filename']}" for e in items}
    return st.selectbox("Evidence item", list(labels), format_func=labels.get, key=key)


def run_tab(container, fn, *needs):
    """Show the tab if every backend file it needs exists, otherwise explain what to build."""
    with container:
        missing = [n for n in needs if MODS.get(n) is None]
        if missing:
            st.info("This tab switches on when these backend files work: "
                    + ", ".join(f"sakshya/{n}.py ({WHY.get(n, '')})" for n in missing))
        else:
            try:
                fn()
            except Exception as e:             # show the error in this tab only: the tabs after it still work
                st.exception(e)


tabs = st.tabs(["1 Vault", "2 Audio", "3 Chats", "4 UPI & money", "5 Links & review", "6 Ask the case",
                "7 Alibi & questions", "8 Replay & time", "9 Readiness", "10 Board", "11 Export", "12 Test results"])

# ------------------------------------------------------------------ M1 vault
def tab_vault():
    st.subheader("M1 \u00b7 Evidence Vault & Custody")
    files = st.file_uploader("Add evidence files", accept_multiple_files=True, key="uploader")
    c1, c2, c3 = st.columns(3)
    owner = c1.text_input("Whose evidence? (e.g. Complaint-1)", key="owner")
    note = c2.text_input("Where did the file come from?", key="note")
    kind_choice = c3.selectbox("Type", ["auto-detect"] + vault.KINDS, key="kind_choice")
    if st.button("Seal evidence (hash + log)", key="seal") and files:
        for f in files:
            kind = vault.guess_kind(f.name) if kind_choice == "auto-detect" else kind_choice
            ev_id, new = vault.add_evidence(con, folder, f.name, f.getvalue(), kind, owner, note, actor)
            if new:                            # a normal if/else: Streamlit prints the value of a bare "a if x else b" line
                st.success(f"{f.name} -> {ev_id}")
            else:
                st.warning(f"{f.name} already in vault as {ev_id}")
    ev_df = pd.read_sql_query("SELECT id, filename, kind, owner, sha256, size, added_at, source_note FROM evidence", con)
    st.dataframe(ev_df, width="stretch", hide_index=True)
    if st.button("Verify all hashes", key="verify"):
        res = vault.verify_all(con, actor)
        bad = [r for r in res if not r["ok"]]
        if bad:
            st.error(f"TAMPER ALERT: {bad}")
        else:
            st.success(f"All {len(res)} files match their sealed hash")
    ok, bad_id = db.verify_chain(con)
    if ok:
        st.success("Custody chain intact")
    else:
        st.error(f"Custody log was altered at entry {bad_id}")
    st.dataframe(pd.read_sql_query(
        "SELECT ts, evidence_id, action, actor, substr(detail,1,80) AS detail, substr(entry_hash,1,12) AS hash "
        "FROM custody ORDER BY id DESC LIMIT 100", con), width="stretch", hide_index=True)

# ------------------------------------------------------------------ M2 audio
def tab_audio():
    st.subheader("M2 \u00b7 Audio authenticity (mains-hum / ENF)")
    st.caption("Tracks the 50 Hz electrical hum in a recording. A sudden jump can mean two recordings were joined. "
               "A flag is a lead for an expert, not proof.")
    ev_id = pick("audio", "audio_pick")
    if ev_id:
        ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
        st.audio(open(ev["stored_path"], "rb").read())
        if st.button("Run ENF analysis", key="run_enf"):
            st.session_state[f"enf_{ev_id}"] = audio_enf.analyse_audio(con, ev_id, actor)
        res = st.session_state.get(f"enf_{ev_id}")
        if res:
            if not res["hum_found"]:
                st.warning("No usable mains hum in this file (common for WhatsApp / compressed audio).")
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Hum strength", f"{res['snr_db']:.0f} dB")
                c2.metric("Duration", f"{res['duration_s']:.0f} s")
                c3.metric("Possible edit points", len(res["jumps"]))
                fig = go.Figure(go.Scatter(x=res["times"], y=res["enf"], mode="lines", name="hum frequency"))
                for t, d in res["jumps"]:
                    fig.add_vline(x=t, line_color="red", line_dash="dash", annotation_text=f"jump {d:+.2f} Hz")
                fig.update_layout(height=320, xaxis_title="seconds", yaxis_title="Hz", margin=dict(t=10))
                st.plotly_chart(fig, width="stretch")
            for f in con.execute("SELECT * FROM findings WHERE module='M2' AND evidence_id=?", (ev_id,)):
                st.info(f"**{f['title']}** - {f['detail']}")

# ------------------------------------------------------------------ M3 chats
def tab_chats():
    st.subheader("M3 \u00b7 Hinglish chat analysis")
    ev_id = pick("chat", "chat_pick")
    if ev_id and st.button("Analyse chat", key="run_chat"):
        st.session_state[f"chat_{ev_id}"] = chat.analyse_chat(con, ev_id, actor)
    if ev_id and f"chat_{ev_id}" in st.session_state:
        df = st.session_state[f"chat_{ev_id}"]
        st.dataframe(df, width="stretch", hide_index=True)
        st.markdown("**Identifiers found**")
        st.dataframe(pd.read_sql_query(
            "SELECT etype AS type, value, location FROM entities WHERE evidence_id=? ORDER BY etype", con,
            params=(ev_id,)), width="stretch", hide_index=True)

# ------------------------------------------------------------------ M4 UPI
def tab_upi():
    st.subheader("M4 \u00b7 OCR & money-trail")
    ev_id = pick("upi", "upi_pick")
    if ev_id:
        ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
        st.image(ev["stored_path"], width=260)
        if st.button("Read screenshot (OCR)", key="run_ocr"):
            text = ocr_money.ocr_image(ev["stored_path"])
            st.session_state[f"ocr_{ev_id}"] = (text, ocr_money.parse_upi_text(text))
        if f"ocr_{ev_id}" in st.session_state:
            text, tx = st.session_state[f"ocr_{ev_id}"]
            with st.expander("Raw OCR text"):
                st.code(text)
            st.caption("Check the values - OCR can make mistakes. Fix them, then confirm.")
            edited = st.data_editor(pd.DataFrame([tx]), key=f"edit_{ev_id}", hide_index=True, width="stretch")
            if st.button("Confirm & save payment", key="save_tx"):
                row = edited.iloc[0].to_dict()
                typed = {k: "" if pd.isna(row[k]) else str(row[k]).strip() for k in ("amount", "ts")}
                row["amount"], row["ts"] = ocr_money.clean_amount(typed["amount"]), ocr_money.clean_time(typed["ts"])
                bad = [f"'{v}'" for k, v in typed.items() if v and not row[k]]
                if bad:
                    st.error(f"Not saved: cannot read {' and '.join(bad)}. Type an amount like 48000 and a time like 07/12/2026 12:05")
                else:
                    ocr_money.save_transaction(con, ev_id, row, actor)
                    st.success("Saved")
    st.markdown("**All payments**")
    tx_df = pd.read_sql_query("SELECT evidence_id, ts, payer, payee, amount, utr FROM transactions ORDER BY ts", con)
    st.dataframe(tx_df, width="stretch", hide_index=True)
    if not tx_df.empty:
        st.markdown("**Money received per account**")
        st.dataframe(tx_df.groupby("payee")["amount"].agg(["count", "sum"]).rename(columns={"count": "payments", "sum": "total \u20b9"}))

# ------------------------------------------------------------------ M14 links + review
def tab_links():
    st.subheader("M14 \u00b7 Evidence Intelligence Engine - links & human review")
    if st.button("Rebuild links", key="rebuild"):
        engine.link_findings(con)
    st.markdown("**Identifiers shared between evidence items**")
    st.dataframe(engine.shared_identifiers(con), width="stretch", hide_index=True)
    st.markdown("**Findings - accept, edit or reject each lead (every decision is logged)**")
    fdf = pd.read_sql_query("SELECT id, module, severity, title, detail, evidence_id, location, status, note FROM findings ORDER BY id", con)
    if fdf.empty:
        st.info("No findings yet. Click 'Analyse everything' in the sidebar.")
    else:
        fdf["source"] = [db.cite(con, e, l) for e, l in zip(fdf["evidence_id"], fdf["location"])]
        shown = fdf[["id", "module", "title", "detail", "source", "status", "note"]]
        edited = st.data_editor(
            shown, key="findings_editor", hide_index=True, width="stretch",
            disabled=["id", "module", "title", "detail", "source"],
            column_config={"status": st.column_config.SelectboxColumn("status", options=["new", "accepted", "edited", "rejected"])})
        if st.button("Save review decisions", key="save_review"):
            for old, new in zip(shown.itertuples(), edited.itertuples()):
                if old.status != new.status or (old.note or "") != (new.note or ""):
                    con.execute("UPDATE findings SET status=?, note=? WHERE id=?", (new.status, new.note or "", new.id))
                    ev = fdf.loc[fdf["id"] == new.id, "evidence_id"].iloc[0]
                    db.log_custody(con, ev, f"REVIEW_{new.status.upper()}", actor, f"finding {new.id}: {new.title[:60]}")
            con.commit()
            st.success("Decisions saved and logged")

        if source_view is not None:
            st.markdown("**Original record - inspect the source behind any finding**")
            labels = {int(r.id): f"#{r.id}  {r.title[:70]}" for r in fdf.itertuples()}
            pid = st.selectbox("Finding", list(labels), format_func=labels.get, key="src_pick")
            row = fdf[fdf["id"] == pid].iloc[0]
            ctx = source_view.context(con, row["evidence_id"], row["location"])
            st.caption(f"Source: {row['source']}   (\u25b6 marks the exact line)")
            if ctx["kind"] in ("chat", "calls"):
                st.dataframe(ctx["rows"], width="stretch", hide_index=True)
            elif ctx["kind"] == "upi":
                st.image(ctx["path"], width=320)
            elif ctx["kind"] == "audio":
                st.audio(open(ctx["path"], "rb").read(), start_time=ctx["start"])

# ------------------------------------------------------------------ M5 Q&A
def tab_ask():
    st.subheader("M5 \u00b7 Ask the case (every answer cites its source)")
    q = st.text_input("Question (English or Hinglish)", "", placeholder="e.g. paise kisko transfer karne ko kaha?", key="qa_q")
    c1, c2 = st.columns([1, 2])
    use_llm = c1.checkbox("Use local LLM (Ollama) to phrase the answer", key="qa_llm")
    model = c2.text_input("Ollama model", llm.DEFAULT_MODEL, key="qa_model")
    c1.caption("Ollama running: " + ("yes" if llm.available() else "no (extractive mode works fine)"))
    if st.button("Ask", key="qa_ask") and q:
        a = qa.answer(con, q, use_llm, model)
        st.caption(f"Mode: {a['mode']}")
        if a["warning"]:
            st.warning(a["warning"])
        st.write(a["text"])
        for h in a["sources"]:
            st.markdown(f"- **[{h['n']}]** `{h['cite']}` - {h['text'][:160]}")

# ------------------------------------------------------------------ M6 + M7
def tab_alibi():
    st.subheader("M6 \u00b7 Alibi cross-check  &  M7 \u00b7 Question assistant")
    with st.form("alibi_form"):
        a1, a2 = st.columns(2)
        person = a1.text_input("Person")
        idents = a2.text_input("Their phone numbers / UPI IDs (comma separated)")
        b1, b2, b3, b4 = st.columns(4)
        d1 = b1.date_input("From date", date.today())
        t1 = b2.time_input("From time", time(0, 0))
        d2 = b3.date_input("To date", date.today())
        t2 = b4.time_input("To time", time(23, 59))
        claim = st.text_input("What did they claim?")
        if st.form_submit_button("Add alibi claim"):
            if person.strip() and idents.strip():
                alibi.add_alibi(con, person, idents, f"{d1} {t1}", f"{d2} {t2}", claim)
            else:
                st.warning("Fill in the person and at least one phone number or UPI ID.")
    st.dataframe(pd.read_sql_query("SELECT person, identifiers, start_ts, end_ts, claim FROM alibis", con),
                 width="stretch", hide_index=True)
    if st.button("Check alibis against the evidence", key="check_alibi"):
        res = alibi.check_alibis(con)
        if len(res):
            st.dataframe(res, width="stretch", hide_index=True)
        else:
            st.success("No conflicts found")
    st.markdown("---")
    if st.button("Generate questions for the interrogation", key="gen_q"):
        for i, item in enumerate(questions.generate(con), 1):
            st.markdown(f"**{i}.** {item['question']}")
            st.caption(f"Evidence: {item['sources']}")

# ------------------------------------------------------------------ M8 replay
def tab_replay():
    st.subheader("M8 \u00b7 Case reconstruction replay")
    ev_all = replay.events_df(con)
    if ev_all.empty:
        st.info("No timeline yet - analyse evidence first.")
    else:
        stamps = [t.to_pydatetime() for t in ev_all["ts"]]
        upto = st.select_slider("Replay up to", options=stamps, value=stamps[-1], key="replay_slider",
                                format_func=lambda d: d.strftime("%d %b %H:%M"))
        st.plotly_chart(replay.timeline_figure(ev_all, upto), width="stretch")
        st.dataframe(ev_all[ev_all["ts"] <= upto][["ts", "kind", "description", "source", "source clock"]],
                     width="stretch", hide_index=True)
    if timecheck is not None:
        st.markdown("---")
        st.markdown("**Time zones & timeline integrity** - how the timestamps were aligned")
        st.caption("Each source file can come from a device with a different clock. Set the clock of each file and every "
                   "event is moved to IST (UTC+05:30). Missing or clashing times are listed for manual review.")
        ct = timecheck.clock_table(con)
        if not ct.empty:
            edited_ct = st.data_editor(ct, key="clock_editor", hide_index=True, width="stretch",
                                       disabled=["id", "file", "kind", "set by team"],
                                       column_config={"clock": st.column_config.SelectboxColumn("clock", options=list(timecheck.CLOCKS))})
            if st.button("Save clocks", key="save_clocks"):
                for old_r, new_r in zip(ct.itertuples(), edited_ct.itertuples()):
                    if old_r.clock != new_r.clock:
                        timecheck.set_tz(con, new_r.id, timecheck.CLOCKS[new_r.clock], actor)
                st.rerun()
        integ = timecheck.integrity(con)
        if len(integ):
            st.dataframe(integ, width="stretch", hide_index=True)
        else:
            st.success("No missing times or clashes found")

# ------------------------------------------------------------------ M9 readiness
def tab_readiness():
    st.subheader("M9 \u00b7 Documentation readiness")
    score, items = readiness.compute(con)
    fig = go.Figure(go.Indicator(mode="gauge+number", value=score, gauge={"axis": {"range": [0, 100]}}))
    fig.update_layout(height=260, margin=dict(t=20, b=0))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(pd.DataFrame(items), width="stretch", hide_index=True)

# ------------------------------------------------------------------ M10 board
def tab_board():
    st.subheader("M10 \u00b7 Detective evidence board (drag the nodes!)")
    show_html(board.build_board(con), 660)
    with st.form("link_form"):
        l1, l2, l3 = st.columns(3)
        la, lb, ll = l1.text_input("Node A"), l2.text_input("Node B"), l3.text_input("Label", "suspected link")
        if st.form_submit_button("Draw my own link") and la and lb:
            con.execute("INSERT INTO board_links(a,b,label) VALUES (?,?,?)", (la.strip(), lb.strip(), ll))
            con.commit()
            st.rerun()

# ------------------------------------------------------------------ export
def tab_export():
    st.subheader("Export")
    if st.button("Generate Section 63 BSA certificate drafts for all records", key="make_certs"):
        for ev in vault.list_evidence(con):
            report.make_certificate(con, folder, ev["id"], actor)
        st.success("Certificates saved in the case folder / exports")
    if st.button("Build court-ready case package (PDF)", key="make_pkg"):
        out = report.make_case_package(con, folder, actor, case_name)
        st.session_state["pkg"] = out.read_bytes()
        st.success("Case package ready")
    if "pkg" in st.session_state:
        st.download_button("Download case package PDF", st.session_state["pkg"], f"{case_name}_case_package.pdf", key="dl_pkg")
    st.caption("Certificate text is a DRAFT - validate the legal format with a qualified expert.")


def tab_tests():
    st.subheader("Test results - examples with known answers")
    st.caption("Measured on a SMALL synthetic suite: 15 labelled chat messages, 5 UPI screenshots (clean, noisy, blurred, tiny), "
               "3 audio files, the planted links of the known-answer case and a time-zone check. These are test results, not promises for real cases.")
    if st.button("Run the test suite", key="run_eval"):
        try:
            with st.spinner("Running tests (about 10 seconds)..."):
                st.session_state["eval"] = evaluate.run_all()
        except FileNotFoundError as e:
            st.error(str(e))
    if "eval" in st.session_state:
        df, s = st.session_state["eval"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Chat precision", f"{s['chat']['precision']}%")
        c2.metric("Chat recall", f"{s['chat']['recall']}%")
        c3.metric("OCR fields right", f"{s['ocr_overall']}%")
        c4.metric("Audio verdicts right", s["audio"])
        ch = s["chat"]
        st.write(f"**Chat:** caught {ch['tp']} scam messages, missed {ch['fn']}, raised {ch['fp']} false alarms, "
                 f"correctly ignored {ch['tn']}.")
        st.write("**OCR accuracy by image quality:** " + ", ".join(f"{k}: {int(v)}%" for k, v in s["ocr_by_condition"].items()))
        st.write(f"**Cross-complaint links:** {s['links']}.   **Time-zone alignment test:** {s['time zone']}.")
        st.markdown("**What the tool got wrong (known limitations)**")
        st.dataframe(df[df["outcome"] != "correct"][["test", "item", "expected", "got", "outcome", "note"]],
                     width="stretch", hide_index=True)
        with st.expander("All test cases"):
            st.dataframe(df, width="stretch", hide_index=True)
        st.download_button("Download results (CSV)", df.to_csv(index=False).encode("utf-8"),
                           "sakshya_test_results.csv", key="dl_eval")


# ------------------------------------------------------------------ switch the tabs on
run_tab(tabs[0], tab_vault)
run_tab(tabs[1], tab_audio, 'audio_enf')
run_tab(tabs[2], tab_chats, 'chat')
run_tab(tabs[3], tab_upi, 'ocr_money')
run_tab(tabs[4], tab_links, 'engine')
run_tab(tabs[5], tab_ask, 'qa', 'llm')
run_tab(tabs[6], tab_alibi, 'alibi', 'questions')
run_tab(tabs[7], tab_replay, 'replay')
run_tab(tabs[8], tab_readiness, 'readiness')
run_tab(tabs[9], tab_board, 'board')
run_tab(tabs[10], tab_export, 'report')
run_tab(tabs[11], tab_tests, 'evaluate')
~~~~

**Check:** streamlit run app.py -> tab '1 Vault': upload any file, press Seal -> EV-001 with a 64-character hash; press Verify all hashes -> green. Other tabs say which file they are waiting for.

---

## Stage 2 - First complete workflow (do this before lunch)

**Timetable slot:** Day 1, 10:30-13:30

**Goal:** Input -> analysis -> review: fake demo data, Hinglish chat analysis, identifier finder, call log, and the glue that runs everything.

### File 6: `make_demo_data.py`

*Put it at:* `make_demo_data.py`  -  *What it does:* Creates the synthetic case in demo_data/. Run: python make_demo_data.py

~~~~python
"""Creates a SYNTHETIC 'digital arrest' case in ./demo_data (all names/numbers are made up).
Run:  python make_demo_data.py
"""
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

OUT = Path("demo_data")
OUT.mkdir(exist_ok=True)
SCAMMER1, SCAMMER2, BOSS = "+91 90000 11122", "+91 90000 11133", "9000011144"


# ------------------------------------------------------------------ chats (WhatsApp Android format)
def chat(name, victim, lines):
    body = ["05/12/2026, 09:58 am - Messages and calls are end-to-end encrypted."]
    for date, time, who, msg in lines:
        body.append(f"{date}, {time} - {who}: {msg}")
    (OUT / name).write_text("\n".join(body), encoding="utf-8", newline="\n")      # same bytes, same hash on every computer


chat("complaint1_suman_chat.txt", "Suman Verma", [
    ("05/12/2026", "10:05 am", SCAMMER1, "Namaste. Main Inspector Vikram Rathore bol raha hoon, CBI Mumbai se."),
    ("05/12/2026", "10:06 am", SCAMMER1, "Aapke Aadhaar se ek parcel pakda gaya hai jisme drugs mile hain. Aapke naam par FIR darj hui hai."),
    ("05/12/2026", "10:07 am", "Suman Verma", "Sir mera iss se koi lena dena nahi hai"),
    ("05/12/2026", "10:09 am", SCAMMER1, "Warrant jari ho chuka hai. Aapko digital arrest mein rehna hoga. Camera on rakhiye aur kisi ko mat batana."),
    ("05/12/2026", "10:30 am", SCAMMER1, "Phone disconnect mat kijiye. Line pe rahiye warna giraftar kar liya jayega."),
    ("05/12/2026", "11:40 am", SCAMMER1, "Verification ke liye RBI safe account mein \u20b949,000 abhi transfer kijiye. Refundable hai. UPI: kaushal.trades@okaxis"),
    ("05/12/2026", "11:52 am", "Suman Verma", "Sir transfer kar diya"),
    ("05/12/2026", "11:53 am", SCAMMER1, "Screenshot bhejiye. Aur kisi ko mat batana, case confidential hai."),
])
chat("complaint2_ramesh_chat.txt", "Ramesh Gupta", [
    ("06/12/2026", "02:10 pm", SCAMMER2, "Hello sir, Inspector Vikram Rathore, CBI cyber cell. Your SIM is used in money laundering."),
    ("06/12/2026", "02:12 pm", SCAMMER2, "Warrant is issued. Do not disconnect the call. Check case file here: http://cbi-verify-india.example/case/7781"),
    ("06/12/2026", "02:40 pm", "Ramesh Gupta", "Sir please help, I am retired. What should I do?"),
    ("06/12/2026", "03:05 pm", SCAMMER2, "Immediately send \u20b975,000 verification amount to our RBI safe account anil.ent@oksbi, otherwise arrest today."),
    ("06/12/2026", "03:21 pm", "Ramesh Gupta", "Done sir, paid on Google Pay"),
])
chat("complaint3_neha_chat.txt", "Neha Kapoor", [
    ("07/12/2026", "11:15 am", SCAMMER1, "Madam, Inspector Vikram Rathore here. Aapke account se hawala transaction hua hai, jail ho sakti hai."),
    ("07/12/2026", "11:18 am", SCAMMER1, "Case details: http://cbi-verify-india.example/case/7781  Abhi video call on rakhiye."),
    ("07/12/2026", "11:50 am", SCAMMER1, "Safe account mein \u20b91,20,000 transfer karna hoga turant. kaushal.trades@okaxis"),
    ("07/12/2026", "12:06 pm", "Neha Kapoor", "Payment kar di hai"),
])

# ------------------------------------------------------------------ call log
rows = ["timestamp,from,to,duration_sec,direction",
        "05/12/2026 10:04,9000011122,9811100001,2310,outgoing",
        "06/12/2026 14:09,9000011133,9811100002,3120,outgoing",
        "07/12/2026 11:14,9000011122,9811100003,2800,outgoing",
        "06/12/2026 17:35,9000011122,9000011144,240,outgoing",
        "07/12/2026 12:38,9000011144,9000011122,260,outgoing",
        "07/12/2026 13:20,9000011122,9000011144,180,outgoing"]
(OUT / "call_logs.csv").write_text("\n".join(rows), encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ UPI screenshots (PNG)
def font(size, bold=False):
    names = (["DejaVuSans-Bold.ttf", "arialbd.ttf", "segoeuib.ttf"] if bold else
             ["DejaVuSans.ttf", "arial.ttf", "segoeui.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def upi_png(name, amount, payee_name, payee_upi, payer_line, utr, when):
    img = Image.new("RGB", (1000, 1100), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 60), "Payment Successful", font=font(44, True), fill="black")
    d.text((60, 190), f"\u20b9 {amount}", font=font(84, True), fill="black")
    d.text((60, 340), f"Paid to: {payee_name}", font=font(36), fill="black")
    d.text((60, 410), f"To UPI ID: {payee_upi}", font=font(36), fill="black")
    d.text((60, 500), f"From: {payer_line}", font=font(34), fill="black")
    d.text((60, 620), f"UPI Transaction ID: {utr}", font=font(34), fill="black")
    d.text((60, 700), when, font=font(36), fill="black")
    d.text((60, 780), "Status: Completed", font=font(36), fill="black")
    img.save(OUT / name)


upi_png("upi1_suman.png", "49,000", "KAUSHAL TRADERS", "kaushal.trades@okaxis",
        "SUMAN VERMA (suman.v@oksbi)", "612345678901", "05 Dec 2026, 11:51 AM")
upi_png("upi2_ramesh.png", "75,000", "ANIL ENTERPRISES", "anil.ent@oksbi",
        "RAMESH GUPTA (ramesh.g@okicici)", "412345678902", "06 Dec 2026, 03:20 PM")
upi_png("upi3_neha.png", "1,20,000", "KAUSHAL TRADERS", "kaushal.trades@okaxis",
        "NEHA KAPOOR (neha.k@ybl)", "512345678903", "07 Dec 2026, 12:05 PM")
upi_png("upi4_mule1_forward.png", "1,15,000", "V RATHORE", "9000011144@ybl",
        "KAUSHAL TRADERS (kaushal.trades@okaxis)", "312345678904", "07 Dec 2026, 01:12 PM")
upi_png("upi5_mule2_forward.png", "70,000", "V RATHORE", "9000011144@ybl",
        "ANIL ENTERPRISES (anil.ent@oksbi)", "212345678905", "06 Dec 2026, 05:40 PM")


# ------------------------------------------------------------------ voice notes with a 50 Hz mains hum
SR = 8000
rng = np.random.default_rng(7)


def segment(seconds, f_base, noise_level, seed):
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    wander = np.cumsum(r.normal(0, 0.0004, n // 80 + 2))            # slow natural wobble of the grid
    wander = np.interp(np.arange(n), np.arange(len(wander)) * 80, wander)
    wander = f_base + 0.04 * np.tanh(wander * 30)
    phase = 2 * np.pi * np.cumsum(wander) / SR
    hum = 0.02 * np.sin(phase) + 0.03 * np.sin(2 * phase)
    noise = r.normal(0, noise_level, n)
    env = np.clip(np.sin(2 * np.pi * 0.35 * t + r.uniform(0, 6)), 0, None) ** 0.5   # speech-like bursts
    voice = r.normal(0, 0.12, n) * env
    voice = np.convolve(voice, np.ones(4) / 4, mode="same")
    return hum + noise + voice


original = segment(40, 50.00, 0.004, 1)
sf.write(OUT / "voicenote_original.wav", (original * 0.9).astype(np.float32), SR)
# spliced: second half comes from a DIFFERENT recording (different hum frequency + quieter room)
spliced = np.concatenate([segment(20, 50.00, 0.004, 1), segment(20, 50.28, 0.0008, 99)])
sf.write(OUT / "voicenote_spliced.wav", (spliced * 0.9).astype(np.float32), SR)
print("demo_data created:", sorted(p.name for p in OUT.iterdir()))
~~~~

### File 7: `sakshya/engine.py`

*Put it at:* `sakshya/engine.py`  -  *What it does:* Finds phone numbers, UPI IDs, links, amounts; links identical ones across evidence.

~~~~python
"""M14  Evidence Intelligence Engine: pull phone numbers / UPI IDs / links out of every evidence
item, store them, and find the ones that appear in more than one place."""
import re

import pandas as pd

from . import db

# ---- the regexes (regular expressions) that recognise Indian digital-evidence identifiers ----
UPI_OR_EMAIL_RE = re.compile(r"(?<![\w.\-+])[\w.\-+]{2,64}@[A-Za-z][\w\-]*(?:\.[\w\-]+)*")
URL_RE = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.I)
PHONE_RE = re.compile(r"(?<![\d@])(?:\+?91[\s\-]?)?([6-9]\d{4}[\s\-]?\d{5})(?![\d@])")
ALIAS_RE = re.compile(r"\b(?:Sub[- ]Inspector|Inspector|Officer|DCP|ACP|Commissioner)\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+)?")
AMOUNT_RE = re.compile(r"(?:\u20b9|Rs\.?|INR)\s?([\d,]+(?:\.\d{1,2})?)", re.I)


def normalize_phone(raw: str) -> str:
    return "+91" + re.sub(r"\D", "", raw)[-10:]


def normalize_ident(raw: str) -> str:
    """Make '+91 90000 11122', '9000011122' and '+919000011122' compare equal."""
    s = raw.strip()
    if "@" in s:
        return s.lower()
    digits = re.sub(r"\D", "", s)
    if len(digits) >= 10 and re.fullmatch(r"(91)?[6-9]\d{9}", digits[-12:] if len(digits) >= 12 else digits):
        return normalize_phone(digits)
    return s.lower()


def extract_entities(text: str):
    """Return a de-duplicated list of (type, value) found in free text."""
    found = []
    for m in UPI_OR_EMAIL_RE.finditer(text):
        v = m.group(0).rstrip(".,").lower()
        local, _, dom = v.partition("@")
        if "." in dom:
            found.append(("email", v))
        else:
            found.append(("upi", v))
            if re.fullmatch(r"[6-9]\d{9}", local):        # UPI id that is really a phone number
                found.append(("phone", "+91" + local))
    work = UPI_OR_EMAIL_RE.sub(" ", text)
    for m in URL_RE.finditer(work):
        found.append(("url", m.group(0).rstrip(".,)").lower()))
    work = URL_RE.sub(" ", work)
    for m in PHONE_RE.finditer(work):
        found.append(("phone", normalize_phone(m.group(1))))
    for m in ALIAS_RE.finditer(text):
        found.append(("alias", m.group(0).title()))
    seen, out = set(), []
    for item in found:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def save_entities(con, evidence_id, location, text):
    for etype, value in extract_entities(text):
        con.execute("INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
                    (etype, value, evidence_id, location, text[:140]))


def shared_identifiers(con) -> pd.DataFrame:
    """Identifiers that appear in 2+ different evidence items = the links between complaints."""
    df = pd.read_sql_query(
        "SELECT e.etype, e.value, e.evidence_id, v.owner FROM entities e "
        "JOIN evidence v ON v.id=e.evidence_id", con)
    if df.empty:
        return pd.DataFrame(columns=["type", "identifier", "n_evidence", "evidence", "complaints"])
    rows = []
    for (etype, value), g in df.groupby(["etype", "value"]):
        evs = sorted(set(g["evidence_id"]))
        if len(evs) >= 2:
            owners = sorted({o for o in g["owner"] if o and not o.lower().startswith(("telecom", "all"))})
            rows.append({"type": etype, "identifier": value, "n_evidence": len(evs),
                         "evidence": ", ".join(evs), "complaints": ", ".join(owners)})
    out = pd.DataFrame(rows, columns=["type", "identifier", "n_evidence", "evidence", "complaints"])
    return out.sort_values("n_evidence", ascending=False).reset_index(drop=True)


def link_findings(con):
    """Turn shared identifiers into reviewable findings (leads, never verdicts)."""
    con.execute("DELETE FROM findings WHERE module='M14' AND status='new'")
    for _, r in shared_identifiers(con).iterrows():
        first = r["evidence"].split(", ")[0]
        where = con.execute("SELECT location FROM entities WHERE etype=? AND value=? AND evidence_id=? ORDER BY id",
                            (r["type"], r["identifier"], first)).fetchone()[0]      # exact line, for the source viewer
        db.add_finding(
            con, "M14", "lead", f"Shared {r['type']}: {r['identifier']}",
            f"Appears in {r['n_evidence']} evidence items ({r['evidence']})"
            + (f"; complaints: {r['complaints']}" if r["complaints"] else ""),
            first, f"{where}, cross-evidence link")
    con.commit()
~~~~

### File 8: `sakshya/chat.py`

*Put it at:* `sakshya/chat.py`  -  *What it does:* M3: Hinglish scam-language rulebook and WhatsApp parser.

~~~~python
"""M3  Hinglish chat analysis (rule-based, runs offline, no model needed).

Reads a WhatsApp 'Export chat' .txt file, then flags messages that contain scam language
(authority claims, threats, urgency, isolation, payment demands) in English AND Roman-script Hindi.
"""
import re
from datetime import datetime

import pandas as pd

from . import db, engine

LINE_RE = re.compile(
    r"^\[?(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}),?\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?)\]?\s*(?:-\s*)?([^:]+?):\s(.*)$")
FORMATS = ["%d/%m/%Y %I:%M %p", "%d/%m/%y %I:%M %p", "%d/%m/%Y %H:%M", "%d/%m/%y %H:%M",
           "%d/%m/%Y %I:%M:%S %p", "%d/%m/%y %I:%M:%S %p", "%d/%m/%Y %H:%M:%S", "%d/%m/%y %H:%M:%S"]

# category -> (phrases, weight).  Add your own Hinglish words here - this is the "model".
LEXICON = {
    "authority": (["cbi", "police", "inspector", "warrant", "fir ", "court", "crime branch", "narcotics",
                   "customs", "trai", "enforcement directorate", "cyber cell", "officer", "rbi"], 1),
    "threat": (["arrest", "giraftar", "jail", "case darj", "legal action", "seize", "freeze", "blocked",
                "digital arrest", "money laundering", "drugs", "parcel"], 2),
    "urgency": (["abhi", "turant", "jaldi", "immediately", "urgent", "right now", "aaj hi", "deadline",
                 "within 1 hour"], 1),
    "isolation": (["kisi ko mat", "mat batana", "do not tell", "don't tell", "camera on", "video call on",
                   "disconnect mat", "do not disconnect", "phone mat kat", "line pe rahiye", "line par rahiye",
                   "stay on call"], 2),
    "payment": (["transfer", "paise", "paisa", "rupees", "\u20b9", "rs.", "upi", "safe account",
                 "verification", "security deposit", "bhej", "send money", "gpay", "phonepe", "paytm",
                 "refundable"], 2),
}


def parse_ts(date_s, time_s):
    s = f"{date_s.replace('.', '/').replace('-', '/')} {time_s.replace(chr(0x202f), ' ').upper()}"
    for f in FORMATS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            pass
    return None


def parse_chat(path):
    """-> list of dicts {line, ts, sender, text}.  Multi-line messages are joined."""
    msgs = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for n, raw in enumerate(fh, 1):
            raw = raw.rstrip("\n").replace("\u200e", "")
            m = LINE_RE.match(raw)
            if m:
                msgs.append({"line": n, "ts": parse_ts(m.group(1), m.group(2)),
                             "sender": m.group(3).strip(), "text": m.group(4)})
            elif msgs and raw.strip():
                msgs[-1]["text"] += " " + raw.strip()
    return msgs


def score_message(text):
    low = text.lower()
    cats, score = [], 0
    for cat, (words, weight) in LEXICON.items():
        if any(w in low for w in words):
            cats.append(cat)
            score += weight
    return score, cats


def analyse_chat(con, ev_id, actor):
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    msgs = parse_chat(ev["stored_path"])
    db.clear_evidence_rows(con, ev_id)
    rows, per_sender = [], {}
    for i, m in enumerate(msgs):
        loc = f"line {m['line']}"
        engine.save_entities(con, ev_id, loc, m["text"])
        who = engine.normalize_ident(m["sender"])
        if re.search(r"\d{5}", m["sender"]):                         # sender shown as a phone number
            con.execute("INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
                        ("phone", engine.normalize_phone(m["sender"]), ev_id, loc, "sender"))
        score, cats = score_message(m["text"])
        if score or i == 0:
            rows.append({"line": m["line"], "time": m["ts"], "sender": m["sender"],
                         "score": score, "categories": ", ".join(cats), "message": m["text"]})
        if score >= 3 and m["ts"]:
            db.add_event(con, m["ts"].strftime("%Y-%m-%d %H:%M:%S"), "chat", who, who,
                         f"{m['sender']}: {m['text'][:110]}", ev_id, loc)
        if score >= 3:
            s = per_sender.setdefault(m["sender"], {"n": 0, "cats": set(), "first": loc})
            s["n"] += 1
            s["cats"].update(cats)
        if score >= 5:
            db.add_finding(con, "M3", "lead", f"High-risk message ({', '.join(cats)})",
                           f"{m['sender']}: {m['text'][:200]}", ev_id, loc)
    for sender, s in per_sender.items():
        db.add_finding(con, "M3", "lead", f"{sender}: {s['n']} scam-pattern messages",
                       f"Categories seen: {', '.join(sorted(s['cats']))}. Review the conversation; "
                       "pattern matches indicate a lead, not a conclusion.", ev_id, s["first"])
    con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
    con.commit()
    db.log_custody(con, ev_id, "ANALYSED_CHAT", actor, f"messages={len(msgs)}; flagged={len(rows)}")
    return pd.DataFrame(rows)
~~~~

### File 9: `sakshya/calls.py`

*Put it at:* `sakshya/calls.py`  -  *What it does:* Call-log CSV reader.

~~~~python
"""Call-log ingestion.  CSV columns: timestamp, from, to, duration_sec, direction"""
import pandas as pd

from . import db, engine


def ingest_calls(con, ev_id, actor):
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    df = pd.read_csv(ev["stored_path"], dtype=str)
    missing = [c for c in ("timestamp", "from", "to") if c not in df.columns]
    if missing:
        raise ValueError(f"the call log has no column named {', '.join(missing)}. Rename the columns in a copy, then seal that copy")
    df[["from", "to"]] = df[["from", "to"]].fillna("unknown")        # blank or withheld numbers
    db.clear_evidence_rows(con, ev_id)
    for i, r in df.iterrows():
        a, b = engine.normalize_ident(r["from"]), engine.normalize_ident(r["to"])
        loc = f"row {i + 2}"
        for etype, v in (("phone", a), ("phone", b)):
            if v == "unknown":                             # two withheld numbers are not a link
                continue
            con.execute("INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
                        (etype, v, ev_id, loc, f"{a} -> {b}"))
        ts = pd.to_datetime(r["timestamp"], dayfirst=True, errors="coerce")
        if pd.notna(ts):                                   # rows with no readable time are listed by timecheck.integrity
            db.add_event(con, ts.strftime("%Y-%m-%d %H:%M:%S"), "call", a, f"{a}|{b}",
                         f"Call {a} \u2192 {b} ({r.get('duration_sec', '?')} s)", ev_id, loc)
    con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
    con.commit()
    db.log_custody(con, ev_id, "ANALYSED_CALLS", actor, f"rows={len(df)}")
    return df
~~~~

### File 10: `sakshya/pipeline.py`

*Put it at:* `sakshya/pipeline.py`  -  *What it does:* Runs the right analyser on every file.

~~~~python
"""Glue: run every analyser on every evidence item."""
import importlib

from . import db, vault

def _mod(name):
    """Import sakshya/<name>.py, or None if you have not written it yet (so you can build step by step)."""
    try:
        return importlib.import_module(f"sakshya.{name}")
    except ModuleNotFoundError as e:
        if e.name == f"sakshya.{name}":
            return None
        raise


PLAN = {"chat": ("chat", "analyse_chat"), "calls": ("calls", "ingest_calls"),
        "upi": ("ocr_money", "analyse_upi"), "audio": ("audio_enf", "analyse_audio")}


def analyse_one(con, ev, actor):
    kind = ev["kind"]
    if kind in PLAN:
        mod = _mod(PLAN[kind][0])
        if mod is None:
            return f"skipped: sakshya/{PLAN[kind][0]}.py is not written yet"
        getattr(mod, PLAN[kind][1])(con, ev["id"], actor)
    else:
        con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev["id"],))
        con.commit()
    return "ok"


def run_all(con, actor):
    """Analyse every file.  One bad file must not stop the rest.  Returns a list of problems (empty = all fine)."""
    problems = {}
    for ev in vault.list_evidence(con):
        con.execute("DELETE FROM findings WHERE module='FILE' AND evidence_id=? AND status='new'", (ev["id"],))
        try:
            analyse_one(con, ev, actor)
        except Exception as e:
            con.rollback()
            problems.setdefault(str(e), []).append(ev["id"])
            db.add_finding(con, "FILE", "info", "File could not be analysed", str(e), ev["id"], "whole file")
    engine = _mod("engine")
    if engine is not None:
        engine.link_findings(con)
    return [f"{', '.join(ids)} could not be analysed: {err}" for err, ids in problems.items()]
~~~~

**Check:** Tab 1: upload the 11 files from demo_data/, fill in whose evidence they are, Seal evidence (11 sealed) -> sidebar: Analyse everything. Tab 3: pick a chat, Analyse chat -> flagged lines (the best one scores 5+). Tab 5: shared identifiers, e.g. alias 'Inspector Vikram Rathore' in 3 evidence items; findings table.

---

## Stage 3 - OCR and money trail

**Timetable slot:** Day 1, 14:30-16:00

**Goal:** Read UPI screenshots with Tesseract, parse amount / UPI IDs / UTR / time, a human confirms.

### File 11: `sakshya/ocr_money.py`

*Put it at:* `sakshya/ocr_money.py`  -  *What it does:* M4: OCR + parser + saving payments.

~~~~python
"""M4  OCR & Money-Trail Graph: read UPI payment screenshots with Tesseract and store the payments."""
import difflib
import re
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytesseract
from PIL import Image, ImageOps

from . import db, engine

# Windows: the Tesseract installer does not add itself to PATH, so also look in its usual folder.
# Installed somewhere else?  Change this path.
WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if shutil.which("tesseract") is None and Path(WINDOWS_TESSERACT).exists():
    pytesseract.pytesseract.tesseract_cmd = WINDOWS_TESSERACT


def ocr_image(path) -> str:
    img = Image.open(path).convert("L")
    img = img.resize((img.width * 2, img.height * 2))          # bigger text = better OCR
    img = ImageOps.autocontrast(img)
    return pytesseract.image_to_string(img, config="--psm 6")


DATE_RES = [(r"(\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4}),?\s+(\d{1,2}:\d{2}\s*[APap][Mm])", ["%d %b %Y %I:%M %p", "%d %B %Y %I:%M %p"]),
            (r"(\d{1,2}/\d{1,2}/\d{4}),?\s+(\d{1,2}:\d{2}\s*[APap][Mm]?)", ["%d/%m/%Y %I:%M %p"])]


KNOWN_HANDLES = ["ybl", "okaxis", "oksbi", "okicici", "okhdfcbank", "paytm", "ibl", "axl", "upi", "apl",
                 "sbi", "icici", "hdfcbank", "axisbank", "pnb", "boi", "kotak", "aubank", "fbl", "ikwik"]


def fix_upi(upi: str) -> str:
    """OCR often garbles the bank handle (ybl -> ypbl).  Snap it to the nearest known handle."""
    if "@" not in upi:
        return upi
    local, handle = upi.rsplit("@", 1)
    if handle in KNOWN_HANDLES:
        return upi
    close = difflib.get_close_matches(handle, KNOWN_HANDLES, n=1, cutoff=0.8)
    return f"{local}@{close[0]}" if close else upi


def parse_upi_text(text: str) -> dict:
    """Pull amount, payer, payee, UTR, time out of OCR text.  Always shown to a human to confirm."""
    out = {"amount": None, "payee": "", "payer": "", "utr": "", "ts": "", "status": ""}
    text = re.sub(r"[ \t]*@[ \t]*", "@", text)                  # OCR sometimes reads "9000011144 @ybl" with a space
    m = engine.AMOUNT_RE.search(text)
    if m:
        out["amount"] = float(m.group(1).replace(",", ""))
    else:                                                       # OCR often misreads the rupee sign
        for line in text.splitlines():
            m2 = re.match(r"^[^\d\n]{0,3}(\d[\d,]{2,}(?:\.\d\d)?)\s*$", line.strip())
            if m2:
                out["amount"] = float(m2.group(1).replace(",", ""))
                break
    m = re.search(r"(?:UTR|Ref(?:erence)?(?:\s*No\.?)?|Transaction\s*ID)\D{0,20}(\d{12})", text, re.I)
    if m:
        out["utr"] = m.group(1)
    for pat, key in ((r"(?:To|Paid to)[^\n]*?UPI ID[:\s]+(\S+@\S+)", "payee"),
                     (r"To UPI ID[:\s]+(\S+@\S+)", "payee"),
                     (r"From[^\n]*?\(([^)\s]+@[^)\s]+)\)?", "payer"),
                     (r"From[:\s]+(\S+@\S+)", "payer")):
        mm = re.search(pat, text, re.I)
        if mm and not out[key]:
            out[key] = mm.group(1).strip(".,)").lower()
    out["payee"], out["payer"] = fix_upi(out["payee"]), fix_upi(out["payer"])
    if not out["payee"]:                                        # fall back: first UPI id in text that is NOT the payer
        ids = [fix_upi(v) for t, v in engine.extract_entities(text) if t == "upi"]
        ids = [v for v in ids if v != out["payer"]]
        if ids:
            out["payee"] = ids[0]
    for pat, fmts in DATE_RES:
        mm = re.search(pat, text)
        if mm:
            s = f"{mm.group(1).replace(',', '').replace('.', '')} {mm.group(2).upper().replace('  ', ' ')}"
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
    """'\u20b91,20,000' -> 120000.0.  Nothing readable -> None."""
    digits = re.sub(r"[^\d.]", "", "" if pd.isna(typed) else str(typed)).strip(".")
    return float(digits) if re.fullmatch(r"\d+(\.\d*)?", digits) else None


def clean_time(typed) -> str:
    """'07 Dec 2026, 12:05 PM' or '07/12/2026 12:05' (day first) -> '2026-12-07 12:05:00'.  Nothing readable -> ''."""
    s = "" if pd.isna(typed) else str(typed).strip()
    if not re.search(r"\d{4}", s):                            # no year: do not guess the date
        return ""
    t = pd.to_datetime(s, errors="coerce", dayfirst=not re.match(r"\d{4}-", s))
    return "" if pd.isna(t) else t.strftime("%Y-%m-%d %H:%M:%S")


def save_transaction(con, ev_id, tx: dict, actor, confirmed=True):
    """Store one payment and make timeline events from it.  confirmed=False: read by OCR, no person has checked it yet."""
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    payer = tx.get("payer") or f"payer of {ev['owner'] or ev_id}".lower()
    con.execute("DELETE FROM transactions WHERE evidence_id=?", (ev_id,))
    con.execute("DELETE FROM events WHERE evidence_id=?", (ev_id,))
    con.execute("DELETE FROM entities WHERE evidence_id=?", (ev_id,))
    con.execute("INSERT INTO transactions(evidence_id,ts,payer,payee,amount,utr,status) VALUES (?,?,?,?,?,?,?)",
                (ev_id, tx.get("ts"), payer, tx.get("payee") or None, tx.get("amount"), tx.get("utr"), tx.get("status")))
    for etype, v in engine.extract_entities(f"{tx.get('payer', '')} {tx.get('payee', '')}"):
        con.execute("INSERT INTO entities(etype,value,evidence_id,location,snippet) VALUES (?,?,?,?,?)",
                    (etype, v, ev_id, "payment screenshot", f"{payer} -> {tx.get('payee')}"))
    if tx.get("ts"):
        amt = f"\u20b9{tx['amount']:,.0f}" if tx.get("amount") else "payment"
        db.add_event(con, tx["ts"], "upi", payer, f"{payer}|{tx.get('payee')}",
                     f"UPI {amt}: {payer} \u2192 {tx.get('payee')}", ev_id, "payment screenshot")
    con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
    con.commit()
    db.log_custody(con, ev_id, "PAYMENT_CONFIRMED" if confirmed else "PAYMENT_READ_BY_OCR", actor,
                   f"amount={tx.get('amount')}; payee={tx.get('payee')}; utr={tx.get('utr')}")


def analyse_upi(con, ev_id, actor):
    """OCR + parse + save in one go (used by 'Analyse everything'; the UI lets a human correct it)."""
    if con.execute("SELECT 1 FROM custody WHERE evidence_id=? AND action='PAYMENT_CONFIRMED'", (ev_id,)).fetchone():
        return "", {}                                           # a person already checked this payment: keep their values
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    text = ocr_image(ev["stored_path"])
    tx = parse_upi_text(text)
    save_transaction(con, ev_id, tx, actor, confirmed=False)
    if not (tx["amount"] and tx["payee"] and tx["ts"]):
        db.add_finding(con, "M4", "info", "OCR incomplete - please check this payment manually",
                       f"Parsed: {tx}", ev_id, "payment screenshot")
    return text, tx
~~~~

**Check:** Tab 4: Read screenshot (OCR) on upi3_neha.png -> amount 120000.0, payee kaushal.trades@okaxis, payer neha.k@ybl, utr 512345678903. After Analyse everything: 5 payments; tab 5 top row = upi kaushal.trades@okaxis in 5 evidence items.

---

## Stage 4 - Evidence board

**Timetable slot:** Day 1, 16:00-16:30 then prepare mentor round 1

**Goal:** Draggable graph of money flows and shared identifiers (works offline).

### File 12: `sakshya/board.py`

*Put it at:* `sakshya/board.py`  -  *What it does:* M10: pyvis graph.

~~~~python
"""M10  Detective Evidence Board: an interactive, draggable graph (pyvis = vis-network in Python)."""
import re

import pandas as pd
from pyvis.network import Network

from . import engine

def _clean(x) -> str:
    """Evidence comes from scammers - never let '<script>' inside a name or OCR text reach the page."""
    return re.sub(r"[<>&\"']", "", str(x))


COLORS = {"payer": "#3fb950", "collector": "#f85149", "relay": "#f0883e", "phone": "#58a6ff",
          "alias": "#bc8cff", "url": "#8b949e", "complaint": "#dbe7f5"}

# The board is drawn while its tab is still hidden (size 0), so fit it to the window when the tab is opened.
FIT = """<script>
new ResizeObserver(() => network.fit()).observe(document.getElementById("mynetwork"));
network.once("stabilized", () => network.fit());
</script></body>"""


def build_board(con, height="620px") -> str:
    net = Network(height=height, width="100%", bgcolor="#f8fafc", font_color="#1f2937",
                  directed=True, cdn_resources="in_line")
    net.barnes_hut(gravity=-6000, spring_length=160)
    added = set()

    def node(nid, label, color, shape="dot", title=""):
        nid, label, title = _clean(nid), _clean(label), _clean(title)
        if nid not in added:
            net.add_node(nid, label=label, color=color, shape=shape, title=title or label, size=20)
            added.add(nid)

    def edge(a, b, **kw):
        kw = {k: (_clean(v) if isinstance(v, str) and k in ("label", "title") else v) for k, v in kw.items()}
        net.add_edge(_clean(a), _clean(b), **kw)

    tx = pd.read_sql_query("SELECT * FROM transactions WHERE payee IS NOT NULL", con)
    payers, payees = set(tx["payer"]) if not tx.empty else set(), set(tx["payee"]) if not tx.empty else set()
    for _, r in tx.iterrows():
        for acc in (r["payer"], r["payee"]):
            role = "relay" if (acc in payers and acc in payees) else ("collector" if acc in payees else "payer")
            node(acc, acc, COLORS[role], title=f"{acc} ({role})")
        amt = f"\u20b9{r['amount']:,.0f}" if pd.notna(r["amount"]) else "?"
        edge(r["payer"], r["payee"], label=amt, color="#f0883e", width=2,
                     title=f"{r['ts']} \u2022 UTR {r['utr']} \u2022 {r['evidence_id']}")
        # a UPI id made of a phone number is the same identity as that phone
        local = str(r["payee"]).split("@")[0]
        if local.isdigit() and len(local) == 10:
            node("+91" + local, "+91" + local, COLORS["phone"])
            edge(str(r["payee"]), "+91" + local, label="same number", dashes=True, color="#58a6ff")

    calls = pd.read_sql_query("SELECT who, actors FROM events WHERE kind='call'", con)
    if not calls.empty:
        calls["other"] = calls["actors"].str.split("|").str[1]
        for (a, b), g in calls.groupby(["who", "other"]):
            node(a, a, COLORS["phone"], title=a)
            node(b, b, COLORS["phone"], title=b)
            edge(a, b, label=f"{len(g)} call(s)", dashes=True, color="#58a6ff")

    shared = engine.shared_identifiers(con)
    for _, r in shared.iterrows():
        if r["type"] in ("phone", "alias", "url"):
            node(r["identifier"], r["identifier"], COLORS[r["type"]], "diamond", f"shared {r['type']} in {r['evidence']}")
            for owner in [o for o in r["complaints"].split(", ") if o]:
                node(owner, owner, COLORS["complaint"], "box")
                edge(owner, r["identifier"], label="appears in", color="#8b949e", dashes=True)

    for l in con.execute("SELECT * FROM board_links").fetchall():           # links the investigator drew
        node(l["a"], l["a"], "#d29922")
        node(l["b"], l["b"], "#d29922")
        edge(l["a"], l["b"], label=l["label"], color="#d29922", width=3)

    if not added:
        return "<p style='color:#999'>Nothing to draw yet - analyse some evidence first.</p>"
    for n in net.nodes:                          # large text: still readable when the whole board is in view
        n["font"] = {"size": 32, "color": "#1f2937"}
    for e in net.edges:
        e["font"] = {"size": 26, "color": "#374151"}
    html = net.generate_html()
    # pyvis also links Bootstrap from a website.  The board does not need it, and SAKSHYA must stay offline.
    html = re.sub(r"<(?:link|script)[^>]*https?://[^>]*>(?:\s*</script>)?", "", html)
    return html.replace("</body>", FIT)
~~~~

**Check:** Tab 10: coloured nodes, arrows with rupee amounts; drag them.

---

## Stage 5 - Audio authenticity (ENF)

**Timetable slot:** Day 1, 19:00-20:30 (after mentor feedback)

**Goal:** Track the 50 Hz mains hum in a recording; a sudden jump can mean two recordings were joined.

### File 13: `sakshya/audio_enf.py`

*Put it at:* `sakshya/audio_enf.py`  -  *What it does:* M2: ENF analysis.

~~~~python
"""M2  Audio Authenticity (ENF).

Idea: mains electricity in India hums at 50 Hz, and the exact frequency wobbles slightly (a few
hundredths of a Hz) from second to second.  A recording made near mains power picks up this hum.
If someone cuts and joins two recordings, the wobble pattern jumps.  We track the hum frequency
over time and flag sudden jumps.  A flag is a LEAD for an expert, never proof.
"""
import os
import shutil
import subprocess
import tempfile
from math import gcd

import numpy as np
import soundfile as sf
from scipy import signal

from . import db

NOMINAL = 50.0      # India mains frequency (Hz)
TARGET_SR = 8000


def load_mono(path, target_sr=TARGET_SR):
    """Read an audio file as mono at 8 kHz.  wav, mp3, ogg and opus are read directly; others (m4a) need ffmpeg."""
    try:
        data, sr = sf.read(str(path), always_2d=True)
        data = data.mean(axis=1)
    except Exception:
        if shutil.which("ffmpeg") is None:
            raise ValueError("this audio file needs ffmpeg, which is not installed. Convert it to .wav, then seal that copy") from None
        tmp = tempfile.mktemp(suffix=".wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path),
                        "-ac", "1", "-ar", str(target_sr), tmp], check=True)
        data, sr = sf.read(tmp)
        os.remove(tmp)
    if sr != target_sr:
        g = gcd(int(sr), target_sr)
        data = signal.resample_poly(data, target_sr // g, int(sr) // g)
    return data.astype(np.float64), target_sr


def enf_trace(x, sr, harmonic, win_s=4.0, hop_s=0.5):
    """Frequency of the mains hum (divided back to the 50 Hz scale) for every half second."""
    f0 = NOMINAL * harmonic
    nper, hop = int(win_s * sr), int(hop_s * sr)
    nfft = 1 << int(np.ceil(np.log2(nper * 8)))          # zero-padding = finer frequency grid
    win = np.hanning(nper)
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    band = (freqs >= f0 - harmonic) & (freqs <= f0 + harmonic)
    wide = (freqs >= f0 - 10 * harmonic) & (freqs <= f0 + 10 * harmonic) & ~(
        (freqs >= f0 - 2 * harmonic) & (freqs <= f0 + 2 * harmonic))
    times, f_est, snr = [], [], []
    for start in range(0, len(x) - nper + 1, hop):
        spec = np.abs(np.fft.rfft(x[start:start + nper] * win, nfft)) ** 2
        sub = spec[band]
        k = int(np.argmax(sub))
        if 0 < k < len(sub) - 1:                           # parabolic interpolation around the peak
            a, b, c = np.log(sub[k - 1] + 1e-20), np.log(sub[k] + 1e-20), np.log(sub[k + 1] + 1e-20)
            k = k + 0.5 * (a - c) / (a - 2 * b + c + 1e-20)
        step = freqs[1] - freqs[0]
        f_peak = freqs[band][0] + k * step
        f_est.append(f_peak / harmonic)
        snr.append(10 * np.log10(sub.max() / (np.median(spec[wide]) + 1e-20) + 1e-20))
        times.append((start + nper / 2) / sr)
    return np.array(times), np.array(f_est), np.array(snr)


def noise_floor_steps(x, sr, jump_db=10.0):
    """Secondary check: does the quiet background level change suddenly between 2-second blocks?"""
    block = int(2 * sr)
    floors = []
    for s in range(0, len(x) - block + 1, block):
        seg = x[s:s + block]
        frame = int(0.05 * sr)
        rms = [np.sqrt(np.mean(seg[i:i + frame] ** 2) + 1e-12) for i in range(0, len(seg) - frame, frame)]
        floors.append(20 * np.log10(np.percentile(rms, 10) + 1e-12))
    steps = []
    for i in range(1, len(floors)):
        if abs(floors[i] - floors[i - 1]) >= jump_db:
            steps.append((i * 2.0, floors[i] - floors[i - 1]))
    return steps


def analyse_array(x, sr):
    """Pure-maths part (easy to test).  Returns a dict with the trace and any flags."""
    best = None
    for h in (1, 2):                                       # 50 Hz and 100 Hz; phones often keep only 100 Hz
        t, f, snr = enf_trace(x, sr, h)
        if len(t) and (best is None or np.median(snr) > np.median(best[2])):
            best = (t, f, snr, h)
    if best is None:
        return {"hum_found": False, "reason": "recording shorter than 4 seconds", "jumps": [], "noise_steps": []}
    t, f, snr, h = best
    hum = bool(np.median(snr) >= 12)
    d = np.diff(f)
    mad = 1.4826 * np.median(np.abs(d - np.median(d)))
    thr = max(0.06, 8 * mad)
    jumps = [(float(t[i] + 0.25), float(d[i])) for i in range(len(d)) if abs(d[i]) > thr] if hum else []
    # neighbouring frames of one splice both show the jump; keep the first of each cluster
    merged = []
    for tt, dd in jumps:
        if not merged or tt - merged[-1][0] > 4.5:
            merged.append((tt, dd))
    return {"hum_found": hum, "harmonic": h, "snr_db": float(np.median(snr)), "times": t, "enf": f,
            "threshold_hz": float(thr), "jumps": merged, "noise_steps": noise_floor_steps(x, sr)}


def analyse_audio(con, ev_id, actor):
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    x, sr = load_mono(ev["stored_path"])
    res = analyse_array(x, sr)
    res["duration_s"] = len(x) / sr
    db.clear_evidence_rows(con, ev_id)
    if not res["hum_found"]:
        db.add_finding(con, "M2", "info", "No usable mains hum found",
                       "ENF check not possible on this file (many phone/WhatsApp recordings remove the hum). "
                       "Use other authenticity checks.", ev_id, "whole file")
    for t, d in res["jumps"]:
        db.add_finding(con, "M2", "lead", f"Possible edit point near {t:.1f} s",
                       f"Mains-hum frequency jumped by {d:+.2f} Hz (threshold {res['threshold_hz']:.2f} Hz). "
                       "Consistent with two recordings being joined, but can also be caused by noise. "
                       "Refer to a forensic audio expert.", ev_id, f"t={t:.1f}s")
    for t, d in res["noise_steps"]:
        db.add_finding(con, "M2", "lead", f"Background-noise step near {t:.0f} s",
                       f"Background level changed by {d:+.0f} dB between adjacent 2-second blocks.",
                       ev_id, f"t={t:.0f}s")
    con.execute("UPDATE evidence SET analysed=1 WHERE id=?", (ev_id,))
    con.commit()
    db.log_custody(con, ev_id, "ANALYSED_AUDIO_ENF", actor,
                   f"hum={res['hum_found']}; jumps={len(res['jumps'])}")
    return res
~~~~

**Check:** Tab 2: voicenote_spliced.wav -> 'Possible edit point near 20.2 s' (red dashed line). voicenote_original.wav -> none.

---

## Stage 6 - Cited case Q&A

**Timetable slot:** Day 1, 21:30-00:00 (night shift 1)

**Goal:** Ask in English/Hinglish; every answer cites evidence ID + hash + line. Optional local LLM through Ollama.

### File 14: `sakshya/llm.py`

*Put it at:* `sakshya/llm.py`  -  *What it does:* Optional local LLM + fact gate.

~~~~python
"""Optional local LLM through Ollama (http://localhost:11434).  Everything works WITHOUT it.
The LLM is only allowed to rephrase what the evidence says - and we reject answers that change facts."""
import re

import requests

from . import engine

OLLAMA = "http://localhost:11434"
DEFAULT_MODEL = "llama3.2:3b"


def available() -> bool:
    try:
        return requests.get(f"{OLLAMA}/api/tags", timeout=1.0).status_code == 200
    except requests.RequestException:
        return False


def ask(prompt: str, model: str = DEFAULT_MODEL, timeout: int = 180) -> str:
    r = requests.post(f"{OLLAMA}/api/generate", timeout=timeout,
                      json={"model": model, "prompt": prompt, "stream": False,
                            "options": {"temperature": 0.1}})
    r.raise_for_status()
    return r.json()["response"].strip()


def is_grounded(answer: str, context: str) -> bool:
    """Reject the answer if it contains any number, phone, UPI id or link that is not in the evidence."""
    clean = re.sub(r"\[\d+\]", " ", answer)
    ctx_nums = set(re.findall(r"\d+(?:\.\d+)?", context.replace(",", "")))
    for tok in re.findall(r"\d[\d,]*(?:\.\d+)?", clean):
        tok = tok.replace(",", "")
        if len(tok) >= 2 and tok not in ctx_nums and tok not in context.replace(",", ""):
            return False
    ctx_low = context.lower()
    for _, value in engine.extract_entities(clean):
        if value.lower() not in ctx_low and value.replace("+91", "") not in ctx_low.replace(" ", ""):
            return False
    return True
~~~~

### File 15: `sakshya/qa.py`

*Put it at:* `sakshya/qa.py`  -  *What it does:* M5: retrieval and answers with citations.

~~~~python
"""M5  Cited Case Q&A.  Search the case with TF-IDF (offline, no model download), answer with citations.
If a local LLM is running it may phrase the answer - but only after a fact-check (llm.is_grounded)."""
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from . import chat, db, llm


def build_chunks(con):
    chunks = []
    for ev in con.execute("SELECT * FROM evidence WHERE kind='chat'").fetchall():
        for m in chat.parse_chat(ev["stored_path"]):
            when = m["ts"].strftime("%d %b %Y %H:%M") if m["ts"] else ""
            chunks.append({"text": f"{when} {m['sender']}: {m['text']}", "ev": ev["id"], "loc": f"line {m['line']}"})
    for r in con.execute("SELECT * FROM events WHERE kind='call'").fetchall():
        chunks.append({"text": f"{r['ts']} {r['description']}", "ev": r["evidence_id"], "loc": r["location"]})
    for r in con.execute("SELECT * FROM transactions").fetchall():
        to = r["payee"] or "(not read)"
        text = (f"UPI payment of Rs {r['amount']:,.0f} paid from {r['payer']} to {to} on {r['ts']} UTR {r['utr']}"
                if r["amount"] else f"UPI payment {r['payer']} to {to}")
        # "paise" helps Hinglish questions find payments, but it must not appear on screen next to a rupee amount
        chunks.append({"text": text, "search": text.replace(" paid from", " paise paid from"),
                       "ev": r["evidence_id"], "loc": "payment screenshot"})
    for r in con.execute("SELECT * FROM findings").fetchall():
        chunks.append({"text": f"Finding: {r['title']}. {r['detail']}", "ev": r["evidence_id"], "loc": r["location"]})
    return chunks


def retrieve(query, chunks, k=5):
    if not chunks:
        return []
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=True, sublinear_tf=True)
    mat = vec.fit_transform([c.get("search", c["text"]) for c in chunks] + [query])
    sims = cosine_similarity(mat[-1], mat[:-1]).ravel()
    order = sims.argsort()[::-1][:k]
    return [dict(chunks[i], score=float(sims[i])) for i in order if sims[i] > 0.05]


def answer(con, query, use_llm=False, model=llm.DEFAULT_MODEL, k=5):
    hits = retrieve(query, build_chunks(con), k)
    for n, h in enumerate(hits, 1):
        h["n"], h["cite"] = n, db.cite(con, h["ev"], h["loc"])
    if not hits:
        return {"mode": "none", "text": "Not found in the evidence.", "sources": [], "warning": ""}
    context = "\n".join(f"[{h['n']}] {h['text']}" for h in hits)
    warning = ""
    if use_llm:
        if llm.available():
            prompt = ("You assist an investigator. Answer the question using ONLY the numbered evidence "
                      "snippets. Cite snippets like [1]. Do not add facts. If the answer is not in the "
                      f"snippets, say 'Not found in the evidence.'\n\nEVIDENCE:\n{context}\n\nQUESTION: {query}\nANSWER:")
            try:
                text = llm.ask(prompt, model)
                if llm.is_grounded(text, context) and "[" in text:
                    return {"mode": f"local LLM ({model}) - fact-checked", "text": text, "sources": hits, "warning": ""}
                warning = "The language model changed or invented a fact, so its answer was rejected. Showing the evidence itself."
            except Exception as exc:                       # model not pulled, timeout, ...
                warning = f"Local LLM failed ({exc}). Showing the evidence itself."
        else:
            warning = "Ollama is not running - showing the evidence itself."
    lines = [f"[{h['n']}] {h['text']}" for h in hits]
    return {"mode": "extractive (no LLM)", "text": "Most relevant evidence:\n\n" + "\n\n".join(lines),
            "sources": hits, "warning": warning}
~~~~

**Check:** Tab 6: type 'paise kisko transfer karne ko kaha?' and press Ask -> mode 'extractive (no LLM)', top hit 'Sir transfer kar diya' with citation EV-001 - #1f2dab49 - line 8.

---

## Stage 7 - Timeline, review and reasoning

**Timetable slot:** Day 2, 00:00-06:00 (night shift 2)

**Goal:** Time-zone alignment and integrity checks, source viewer next to every finding, replay, readiness score, alibi check, interrogation questions.

### File 16: `sakshya/timecheck.py`

*Put it at:* `sakshya/timecheck.py`  -  *What it does:* Source clocks, missing timestamps, clashes.

~~~~python
"""M8+  Timeline integrity: which clock does each source use, which entries have no time, which clash.

Every source file may come from a device with a different time zone.  We store the clock of each
source (default: IST) and move every event to IST, so the timeline lines up.  Then we flag:
  * entries with no readable timestamp,
  * 'payment done' chat messages that do not fit the payment record (usually a time-zone mistake)."""
import re

import pandas as pd

from . import chat, db

IST = 330   # minutes ahead of UTC
PAID_RE = re.compile(r"(kar diya|kar di hai|kar di\b|bhej diya|bhej di\b|\bpaid\b|\bdone\b|\bsent\b|ho gaya|payment kar)", re.I)
CLOCKS = {"UTC+05:30 (IST)": 330, "UTC+00:00 (UTC)": 0, "UTC+04:00 (Gulf)": 240, "UTC-05:00 (US East)": -300,
          "UTC+01:00 (Europe)": 60}


def ensure(con):
    con.execute("CREATE TABLE IF NOT EXISTS source_tz(evidence_id TEXT PRIMARY KEY, utc_offset_min INTEGER)")
    con.commit()


def offsets(con):
    ensure(con)
    return {r[0]: r[1] for r in con.execute("SELECT evidence_id, utc_offset_min FROM source_tz")}


def set_tz(con, ev_id, offset_min, actor):
    ensure(con)
    con.execute("INSERT OR REPLACE INTO source_tz VALUES (?,?)", (ev_id, int(offset_min)))
    con.commit()
    db.log_custody(con, ev_id, "TZ_SET", actor, f"source clock is UTC{int(offset_min):+d} min")


def shift(off, ev_id):
    """Minutes to ADD to a source timestamp to express it in IST."""
    return IST - off.get(ev_id, IST)


def label(off, ev_id):
    if ev_id not in off:
        return "assumed IST"
    m = off[ev_id]
    return f"UTC{'+' if m >= 0 else '-'}{abs(m) // 60:02d}:{abs(m) % 60:02d}"


def align(con, df):
    """df has 'ts' (datetime) and 'evidence_id'.  Returns it with ts in IST and a 'source clock' column."""
    off = offsets(con)
    df = df.copy()
    df["ts"] = [t + pd.Timedelta(minutes=shift(off, e)) for t, e in zip(df["ts"], df["evidence_id"])]
    df["source clock"] = [label(off, e) for e in df["evidence_id"]]
    return df


def clock_table(con):
    off = offsets(con)
    names = {v: k for k, v in CLOCKS.items()}
    rows = [{"id": e["id"], "file": e["filename"], "kind": e["kind"],
             "clock": names.get(off.get(e["id"], IST), "UTC+05:30 (IST)"), "set by team": e["id"] in off}
            for e in con.execute("SELECT * FROM evidence ORDER BY id")]
    return pd.DataFrame(rows)


def integrity(con):
    """-> DataFrame(check, evidence, detail).  'check' is 'missing time', 'conflict' or 'assumption'."""
    off = offsets(con)
    out = []
    evs = con.execute("SELECT * FROM evidence ORDER BY id").fetchall()
    for ev in evs:
        if ev["kind"] == "chat":
            bad = [m["line"] for m in chat.parse_chat(ev["stored_path"]) if m["ts"] is None]
            if bad:
                out.append(("missing time", ev["id"], f"{len(bad)} message(s) have no readable timestamp (lines {', '.join(map(str, bad[:8]))}): review by hand"))
        elif ev["kind"] == "calls":
            df = pd.read_csv(ev["stored_path"], dtype=str)
            if "timestamp" not in df.columns:
                out.append(("missing time", ev["id"], "the call log has no column named timestamp: its calls are not on the timeline"))
                continue
            bad = [i + 2 for i, v in enumerate(pd.to_datetime(df["timestamp"], dayfirst=True, errors="coerce")) if pd.isna(v)]
            if bad:
                out.append(("missing time", ev["id"], f"{len(bad)} call row(s) have no readable time (rows {', '.join(map(str, bad[:8]))}): review by hand"))
    for t in con.execute("SELECT * FROM transactions WHERE ts IS NULL OR ts=''"):
        out.append(("missing time", t["evidence_id"], "payment screenshot: OCR could not read the time, confirm it by hand"))
    # conflicts: the complainant's 'payment done' message should sit close to the payment record
    pays = con.execute("SELECT t.*, e.owner FROM transactions t JOIN evidence e ON e.id=t.evidence_id "
                       "WHERE t.ts IS NOT NULL AND t.ts!=''").fetchall()
    for p in pays:
        pts = pd.Timestamp(p["ts"]) + pd.Timedelta(minutes=shift(off, p["evidence_id"]))
        for c in (e for e in evs if e["kind"] == "chat" and e["owner"] == p["owner"]):
            paid = [(pd.Timestamp(m["ts"]) + pd.Timedelta(minutes=shift(off, c["id"])), m)
                    for m in chat.parse_chat(c["stored_path"])
                    if m["ts"] and PAID_RE.search(m["text"]) and not re.search(r"\d{5}", m["sender"])]
            if not paid:
                continue
            ts, m = min(paid, key=lambda x: abs((x[0] - pts).total_seconds()))
            gap = (ts - pts).total_seconds() / 60
            if gap < -10 or gap > 120:
                out.append(("conflict", c["id"],
                            f"{p['owner']}: chat line {m['line']} says 'paid' at {ts:%d %b %H:%M} but payment {p['evidence_id']} "
                            f"shows {pts:%d %b %H:%M} ({gap:+.0f} min). Check the source clocks."))
    n_assumed = sum(1 for e in evs if e["kind"] in ("chat", "calls", "upi") and e["id"] not in off)
    if n_assumed:
        out.append(("assumption", "-", f"{n_assumed} source(s) have no time zone set: IST (UTC+05:30) was assumed. Confirm with the device owner."))
    return pd.DataFrame(out, columns=["check", "evidence", "detail"])
~~~~

### File 17: `sakshya/source_view.py`

*Put it at:* `sakshya/source_view.py`  -  *What it does:* Shows the original record behind any finding.

~~~~python
"""Show the ORIGINAL record next to any finding, so a reviewer can verify it (or reject it)."""
import re

import pandas as pd

from . import chat


def context(con, ev_id, location, radius=3):
    ev = con.execute("SELECT * FROM evidence WHERE id=?", (ev_id,)).fetchone()
    kind, loc = ev["kind"], location or ""
    num = re.search(r"\d+", loc)
    if kind == "chat":                           # no line number known: show the whole chat, without an arrow
        msgs = chat.parse_chat(ev["stored_path"])
        idx = next((i for i, m in enumerate(msgs) if num and m["line"] == int(num.group())), None)
        rows = [{"": "\u25b6" if i == idx else "", "line": m["line"], "time": m["ts"], "sender": m["sender"],
                 "message": m["text"]} for i, m in enumerate(msgs) if idx is None or abs(i - idx) <= radius]
        return {"kind": "chat", "rows": pd.DataFrame(rows)}
    if kind == "calls":
        df = pd.read_csv(ev["stored_path"], dtype=str)
        i = int(num.group()) - 2 if num else None
        sub = df.copy() if i is None else df.iloc[max(0, i - radius): i + radius + 1].copy()
        sub.insert(0, "", ["\u25b6" if j == i else "" for j in sub.index])
        return {"kind": "calls", "rows": sub}
    if kind == "audio":
        t = re.search(r"t=([0-9.]+)", loc)
        return {"kind": "audio", "path": ev["stored_path"], "start": int(float(t.group(1))) if t else 0}
    return {"kind": kind, "path": ev["stored_path"]}
~~~~

### File 18: `sakshya/replay.py`

*Put it at:* `sakshya/replay.py`  -  *What it does:* M8: unified timeline + replay slider.

~~~~python
"""M8  Case Reconstruction Replay: one unified timeline of every event, with a replay slider."""
import pandas as pd
import plotly.express as px

from . import db, timecheck


def events_df(con) -> pd.DataFrame:
    df = pd.read_sql_query("SELECT * FROM events WHERE ts IS NOT NULL AND ts!='' ORDER BY ts", con)
    if df.empty:
        return df
    df["ts"] = pd.to_datetime(df["ts"])
    df = timecheck.align(con, df)                    # every source clock -> IST
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)      # a clock change can change the order
    df["source"] = [db.cite(con, e, l) for e, l in zip(df["evidence_id"], df["location"])]
    return df


def timeline_figure(df, upto=None):
    if df.empty:
        return None
    full_min, full_max = df["ts"].min(), df["ts"].max()
    shown = df if upto is None else df[df["ts"] <= upto]
    fig = px.scatter(shown, x="ts", y="kind", color="kind", hover_name="description",
                     hover_data={"source": True, "source clock": True, "kind": False, "ts": True},
                     category_orders={"kind": ["chat", "call", "upi", "audio"]})
    fig.update_traces(marker=dict(size=15, line=dict(width=1, color="white")))
    pad = (full_max - full_min) * 0.05 + pd.Timedelta(minutes=30)
    fig.update_xaxes(range=[full_min - pad, full_max + pad], title="")
    fig.update_yaxes(title="")
    fig.update_layout(height=380, showlegend=False, margin=dict(l=10, r=10, t=10, b=10))
    return fig
~~~~

### File 19: `sakshya/readiness.py`

*Put it at:* `sakshya/readiness.py`  -  *What it does:* M9: documentation readiness score.

~~~~python
"""M9  Documentation Readiness Meter: how complete is the paperwork?  (a checklist, not a verdict)"""


def _frac(n, d):
    return 1.0 if d == 0 else n / d


def compute(con):
    from . import db
    evs = con.execute("SELECT * FROM evidence").fetchall()
    n = len(evs)
    verified = {r["evidence_id"] for r in con.execute("SELECT evidence_id FROM custody WHERE action='VERIFIED_OK'")}
    tampered = {r["evidence_id"] for r in con.execute("SELECT evidence_id FROM custody WHERE action='TAMPER_ALERT'")}
    chain_ok, _ = db.verify_chain(con)
    leads = con.execute("SELECT status FROM findings WHERE severity='lead'").fetchall()
    n_events = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    items = [
        ("Every file sealed with a SHA-256 hash", 15, 1.0 if n else 0.0, "Add evidence in the Vault tab."),
        ("Hashes re-verified, none tampered", 15,
         _frac(len([e for e in evs if e["id"] in verified and e["id"] not in tampered]), n) if n else 0.0,
         "Press 'Verify all hashes' in the Vault tab."),
        ("Custody chain intact", 15, 1.0 if (chain_ok and n) else 0.0, "Custody log was edited - investigate."),
        ("Section 63 BSA certificate drafted for each record", 15, _frac(sum(e["cert"] for e in evs), n) if n else 0.0,
         "Export tab -> generate certificates."),
        ("Source / provenance note recorded", 10, _frac(len([e for e in evs if (e["source_note"] or "").strip()]), n) if n else 0.0,
         "Fill the 'where did this file come from' note when sealing."),
        ("All evidence analysed", 10, _frac(sum(e["analysed"] for e in evs), n) if n else 0.0, "Run 'Analyse everything'."),
