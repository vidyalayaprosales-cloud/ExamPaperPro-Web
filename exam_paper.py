# -*- coding: utf-8 -*-
"""
VidyalayaPro - Exam Paper Module (V3 - School Style + Mock AI)
==============================================================
Scan (photo -> questions) -> Question Bank -> Generate Paper -> Review -> Approve -> Print/PDF

V3 Features:
  * School logo + header (Mahadev Pd. Singh Jr. High School style)
  * Instructions box
  * Section-wise marks distribution
  * Professional A4 print layout
  * Answer key alag layout
  * Footer "All The Best"
  * Mock AI (demo ke liye) + Real AI (production ke liye) dono

app.py mein sirf ye 2 line jodni hain:
    from exam_paper import exam_bp, init_exam_db
    init_exam_db(); app.register_blueprint(exam_bp)

AI Setup:
  Demo (Mock AI):    Kuch set karne ki zaroorat nahi. Default mock chalega.
  Real AI (Testing): set EXAMPAPER_USE_REAL_AI=1
                     set ANTHROPIC_API_KEY=sk-ant-...
  Real AI (Prod):    set EXAMPAPER_USE_REAL_AI=1
                     set EXAMPAPER_AI_PROXY_URL=https://<server>/api/ai/scan
                     set EXAMPAPER_AI_PROXY_TOKEN=<license token>
"""
import base64
import io
import json
import os
import random
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
import hashlib
import hmac

from flask import Blueprint, abort, redirect, render_template_string, request, jsonify
from markupsafe import Markup

exam_bp = Blueprint("exam_paper", __name__, url_prefix="/papers")


# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
def _base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DB_PATH = os.environ.get("EXAMPAPER_DB") or os.path.join(_base_dir(), "exam_paper.db")
AI_MODEL = os.environ.get("EXAMPAPER_MODEL", "claude-sonnet-4-5")
AI_PROXY_URL = os.environ.get("EXAMPAPER_AI_PROXY_URL", "")
AI_PROXY_TOKEN = os.environ.get("EXAMPAPER_AI_PROXY_TOKEN", "")
USE_REAL_AI = os.environ.get("EXAMPAPER_USE_REAL_AI", "0") == "1"
ALLOW_MOCK = os.environ.get("EXAMPAPER_ALLOW_MOCK", "0") == "1"

# School defaults (Mahadev Pd. Singh Jr. High School, Gorakhpur)
DEFAULT_SCHOOL_NAME = os.environ.get("EXAMPAPER_SCHOOL_NAME", "MAHADEV Pd. SINGH Jr. HIGH SCHOOL")
DEFAULT_SCHOOL_LOGO = os.environ.get("EXAMPAPER_SCHOOL_LOGO", "/static/papers/school_logo.png")
DEFAULT_SCHOOL_CODE = os.environ.get("EXAMPAPER_SCHOOL_CODE", "")
DEFAULT_ACADEMIC_YEAR = os.environ.get("EXAMPAPER_ACADEMIC_YEAR", "2026-27")
DEFAULT_SCHOOL_ADDRESS = os.environ.get("EXAMPAPER_SCHOOL_ADDRESS", "GORAKHPUR, UTTAR PRADESH")
DEFAULT_SCHOOL_MOTTO = os.environ.get("EXAMPAPER_SCHOOL_MOTTO", "असतो मां सद्गमय, तमसो मां ज्योतिर्गमय")


def _ai_check():
    """ONLINE: plan ke hisaab se AI allowed nahi to RuntimeError (message user ko dikhta hai). PC me kuch nahi."""
    try:
        import account_db as _ad
    except ImportError:
        return
    _ad.ai_check()


def _ai_consume():
    try:
        import account_db as _ad
    except ImportError:
        return
    _ad.ai_consume()


def _papers_limit_msg():
    try:
        import account_db as _ad
    except ImportError:
        return ""
    return _ad.papers_limit_msg()


def _plan_flags():
    try:
        import account_db as _ad
        if _ad.online():
            return _ad.plan_info()
    except ImportError:
        pass
    return {"watermark": False, "word_ok": True}


def _locked_school():
    """EXE me full/grace license ho to license wala school naam (badla nahi ja sakta); warna None."""
    try:
        import paper_license as _pl
        return _pl.locked_school()
    except Exception:
        return None


def _max_class():
    """License ki max class (5/8/12). Trial / dev / purana license = 12."""
    try:
        import paper_license as _pl
        return _pl.max_class()
    except Exception:
        return 12


def _class_block_msg(cls):
    mc = _max_class()
    if cls > mc:
        return "Aapke license me Nursery se Class %d tak ke paper bante hain. Upar ki class ke liye license upgrade karein." % mc
    return ""


def school_info():
    """School ka naam/pata/motto/logo/session. ONLINE mode me us account ka apna; warna purane DEFAULT_* (PC version jaisa hi)."""
    try:
        import account_db as _ad
        if _ad.online():
            return _ad.school_info()
    except ImportError:
        pass
    info = {"name": DEFAULT_SCHOOL_NAME, "code": DEFAULT_SCHOOL_CODE, "address": DEFAULT_SCHOOL_ADDRESS,
            "motto": DEFAULT_SCHOOL_MOTTO, "year": DEFAULT_ACADEMIC_YEAR, "logo": DEFAULT_SCHOOL_LOGO}
    _ln = _locked_school()
    if _ln:
        info["name"] = _ln
    return info

QTYPES = ["MCQ", "Fill", "True/False", "Short", "Long"]
QTYPE_LABEL = {
    "MCQ": "बहुविकल्पीय प्रश्न (Multiple Choice Questions)",
    "Fill": "रिक्त स्थान भरिए (Fill in the blanks)",
    "True/False": "सही / गलत लिखिए (True / False)",
    "Short": "लघु उत्तरीय प्रश्न (Short Answer Questions)",
    "Long": "दीर्घ उत्तरीय प्रश्न (Long Answer Questions)",
}


LAN_PIN = os.environ.get("EXAMPAPER_LAN_PIN", "").strip()
LAN_COOKIE = "exam_lan_ok"


def _is_localhost():
    addr = (request.remote_addr or "")
    return addr in ("127.0.0.1", "::1", "localhost")


def _pin_signature():
    return hmac.new(LAN_PIN.encode("utf-8"), b"lan-ok", hashlib.sha256).hexdigest()[:24]


def _pin_ok():
    if not LAN_PIN:
        return True
    if _is_localhost():
        return True
    val = request.cookies.get(LAN_COOKIE) or ""
    return hmac.compare_digest(val, _pin_signature())


def check_lan_pin():
    if _pin_ok():
        return None
    if request.endpoint == "exam_paper.lan_login":
        return None
    if request.path.startswith("/papers/api/") or request.path.startswith("/api/"):
        return jsonify({"error": "PIN required"}), 401
    return redirect("%s/lan-login?next=%s" % (exam_bp.url_prefix, urllib.parse.quote(request.path)))


@exam_bp.before_request
def _guard():
    return check_lan_pin()


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS scans(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_level INTEGER, subject TEXT, total_marks INTEGER,
    pattern_json TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS questions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_level INTEGER NOT NULL, subject TEXT NOT NULL, chapter TEXT,
    qtype TEXT, marks INTEGER, text TEXT NOT NULL, answer TEXT,
    source TEXT DEFAULT 'scanned', scan_id INTEGER,
    times_used INTEGER DEFAULT 0, last_used_at TEXT, created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_q_lookup ON questions(class_level, subject, qtype);
CREATE TABLE IF NOT EXISTS papers(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school_name TEXT, school_logo TEXT, school_code TEXT, academic_year TEXT,
    class_level INTEGER, subject TEXT, exam_name TEXT,
    duration_minutes INTEGER, status TEXT DEFAULT 'draft',
    created_at TEXT, approved_at TEXT
);
CREATE TABLE IF NOT EXISTS paper_questions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
    section TEXT, qtype TEXT, marks INTEGER, sort_order INTEGER,
    text_override TEXT
);
CREATE INDEX IF NOT EXISTS idx_pq_paper ON paper_questions(paper_id);
"""


def _init_new_account_db(con):
    """ONLINE mode: naye account ka khali database banata hai (init_exam_db jaisa hi)."""
    con.executescript(SCHEMA)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(papers)").fetchall()}
        for col, ddl in [("school_logo", "TEXT"), ("school_code", "TEXT"), ("academic_year", "TEXT")]:
            if col not in cols:
                con.execute("ALTER TABLE papers ADD COLUMN %s %s" % (col, ddl))
        cols_pq = {r[1] for r in con.execute("PRAGMA table_info(paper_questions)").fetchall()}
        if "text_override" not in cols_pq:
            con.execute("ALTER TABLE paper_questions ADD COLUMN text_override TEXT")
    except Exception:
        pass
    con.commit()


def db():
    path = DB_PATH
    try:
        import account_db as _ad
        if _ad.online():
            path = _ad.db_path_for_request()  # sirf apne account ka DB; login na ho to error
    except ImportError:
        pass
    is_new = not os.path.exists(path)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    if is_new and path != DB_PATH:
        _init_new_account_db(con)
    return con


def init_exam_db():
    try:
        import account_db as _ad
        if _ad.online() and not _ad.has_account():
            return  # ONLINE mode: startup par koi shared DB nahi; har account ka DB pehli baar khulne par banta hai
    except ImportError:
        pass
    con = db()
    con.executescript(SCHEMA)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(papers)").fetchall()}
        for col, ddl in [("school_logo", "TEXT"), ("school_code", "TEXT"), ("academic_year", "TEXT")]:
            if col not in cols:
                con.execute("ALTER TABLE papers ADD COLUMN %s %s" % (col, ddl))
        cols_pq = {r[1] for r in con.execute("PRAGMA table_info(paper_questions)").fetchall()}
        if "text_override" not in cols_pq:
            con.execute("ALTER TABLE paper_questions ADD COLUMN text_override TEXT")
    except Exception:
        pass
    con.commit()
    con.close()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _norm(text):
    return re.sub(r"\s+", " ", (text or "")).strip().lower()


def _int(v, default=0):
    try:
        return int(float(str(v).strip()))
    except (ValueError, TypeError):
        return default


# --------------------------------------------------------------------------
# AI SCAN — Prompt + Image prep + JSON parse
# --------------------------------------------------------------------------
EXTRACT_PROMPT = """Ye ek school exam/test paper ki photo(s) hai (printed ya handwritten, Hindi/English/mixed).
Isme se saare questions nikalo. Sirf wahi likho jo paper mein hai, apni taraf se kuch mat jodo.
Agar koi shabd padha na jaye to [?] likho. Hindi ko Devanagari mein hi rakho.
MCQ ke options question_text ke andar hi naye line par (A) (B) (C) (D) ke saath rakho.
Sub-parts (i), (ii), (iii) ko bhi usi question ke andar rakho.

Sirf valid JSON lautao, koi explanation ya markdown nahi:
{
  "class": <int ya null>,
  "subject": "<subject ya khali>",
  "total_marks": <int ya null>,
  "sections": [
    {"name": "A",
     "questions": [
        {"no": 1, "text": "<question>", "marks": <int>,
         "type": "MCQ|Fill|True/False|Short|Long", "answer": "<agar paper mein diya ho warna khali>"}
     ]}
  ]
}
Agar sections nahi dikhte to ek section "A" rakho. Marks na dikhein to section ke marks ya 1 maan lo."""


def _prep_image(raw, mime):
    """Phone ki badi photo ko chhota karta hai (Pillow ho to)."""
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((2000, 2000))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=85)
        return buf.getvalue(), "image/jpeg"
    except ImportError:
        if len(raw) > 5 * 1024 * 1024:
            raise ValueError("Photo 5MB se badi hai. Chhoti photo lein ya Pillow install karein.")
        return raw, (mime if mime in ("image/jpeg", "image/png", "image/webp", "image/gif") else "image/jpeg")
    except Exception:
        raise ValueError("Ye file image jaisi nahi lag rahi. JPG/PNG photo upload karein.")


def _parse_json(text):
    text = (text or "").strip()
    a, b = text.find("{"), text.rfind("}")
    if a == -1 or b == -1 or b <= a:
        raise ValueError("AI ka jawab samajh nahi aaya. Dobara try karein ya photo saaf lein.")
    try:
        return json.loads(text[a:b + 1])
    except ValueError:
        raise ValueError("AI ka jawab adhoora aaya (shayad paper bada hai). Dobara try karein ya kam page lein.")


# ==========================================================================
# MOCK AI — Demo ke liye (Real AI ke bina)
# ==========================================================================
def _mock_ai_response(images):
    """Fake AI response — demo ke liye. Real Anthropic jaisa JSON return karta hai."""
    time.sleep(2)

    return {
        "class": 6,
        "subject": "Mathematics",
        "total_marks": 30,
        "sections": [
            {"name": "A", "questions": [
                {"no": 1, "text": "24 और 36 का महत्तम समापवर्तक (HCF) क्या है?\n(A) 6\n(B) 12\n(C) 24\n(D) 72",
                 "marks": 1, "type": "MCQ", "answer": "(B) 12"},
                {"no": 2, "text": "एक आयत की लंबाई 8 सेमी और चौड़ाई 5 सेमी है। उसका परिमाप क्या है?\n(A) 13 सेमी\n(B) 26 सेमी\n(C) 40 सेमी\n(D) 20 सेमी",
                 "marks": 1, "type": "MCQ", "answer": "(B) 26 सेमी"},
                {"no": 3, "text": "निम्न में से कौन-सी संख्या अभाज्य है?\n(A) 9\n(B) 15\n(C) 17\n(D) 21",
                 "marks": 1, "type": "MCQ", "answer": "(C) 17"},
                {"no": 4, "text": "3/4 + 1/4 का मान क्या है?\n(A) 1/2\n(B) 1\n(C) 4/8\n(D) 3/16",
                 "marks": 1, "type": "MCQ", "answer": "(B) 1"},
                {"no": 5, "text": "0.5 को भिन्न के रूप में लिखने पर क्या मिलता है?\n(A) 1/5\n(B) 1/2\n(C) 5/100\n(D) 2/5",
                 "marks": 1, "type": "MCQ", "answer": "(B) 1/2"},
            ]},
            {"name": "B", "questions": [
                {"no": 6, "text": "12 और 18 का लघुत्तम समापवर्त्य (LCM) ______ है।",
                 "marks": 1, "type": "Fill", "answer": "36"},
                {"no": 7, "text": "1 किलोमीटर = ______ मीटर।",
                 "marks": 1, "type": "Fill", "answer": "1000"},
                {"no": 8, "text": "त्रिभुज के तीनों कोणों का योग ______ अंश होता है।",
                 "marks": 1, "type": "Fill", "answer": "180"},
            ]},
            {"name": "C", "questions": [
                {"no": 9, "text": "0 एक धन पूर्णांक है। (सही / गलत)",
                 "marks": 1, "type": "True/False", "answer": "गलत (0 न धन है न ऋण)"},
                {"no": 10, "text": "प्रत्येक वर्ग एक आयत भी होता है। (सही / गलत)",
                 "marks": 1, "type": "True/False", "answer": "सही"},
            ]},
            {"name": "D", "questions": [
                {"no": 11, "text": "36 के अभाज्य गुणनखंड ज्ञात कीजिए।",
                 "marks": 3, "type": "Short", "answer": "36 = 2 × 2 × 3 × 3"},
                {"no": 12, "text": "एक आयत की लंबाई 12 सेमी और चौड़ाई 7 सेमी है। उसका क्षेत्रफल और परिमाप ज्ञात कीजिए।",
                 "marks": 3, "type": "Short", "answer": "क्षेत्रफल = 84 वर्ग सेमी, परिमाप = 38 सेमी"},
                {"no": 13, "text": "₹ 250 में से ₹ 85 खर्च हो गए। कितने रुपये शेष बचे?",
                 "marks": 3, "type": "Short", "answer": "250 − 85 = ₹ 165"},
                {"no": 14, "text": "18, 24 और 30 का LCM ज्ञात कीजिए।",
                 "marks": 3, "type": "Short", "answer": "LCM = 360"},
            ]},
            {"name": "E", "questions": [
                {"no": 15, "text": "एक खेत की लंबाई 40 मीटर और चौड़ाई 25 मीटर है। (क) खेत का क्षेत्रफल ज्ञात कीजिए। (ख) चारों ओर बाड़ लगाने के लिए कितने मीटर तार चाहिए?",
                 "marks": 4, "type": "Long", "answer": "(क) 1000 वर्ग मीटर (ख) 130 मीटर"},
                {"no": 16, "text": "रमेश के पास ₹ 500 थे। उसने ₹ 45 प्रति कॉपी के हिसाब से 3 कॉपियाँ और ₹ 20 प्रति पेन के हिसाब से 2 पेन खरीदे। उसके पास कितने रुपये बचे?",
                 "marks": 4, "type": "Long", "answer": "₹ 325"},
            ]},
        ]
    }


# ==========================================================================
# REAL AI — Anthropic API ke saath
# ==========================================================================
def _real_ai_response(images):
    """Real AI — Anthropic Claude API se questions nikalta hai."""
    content = []
    for raw, mime in images:
        content.append({"type": "image", "source": {
            "type": "base64", "media_type": mime, "data": base64.b64encode(raw).decode()}})
    content.append({"type": "text", "text": EXTRACT_PROMPT})
    body = {"model": AI_MODEL, "max_tokens": 8000,
            "messages": [{"role": "user", "content": content}]}

    if AI_PROXY_URL:
        url = AI_PROXY_URL
        headers = {"content-type": "application/json", "authorization": "Bearer " + AI_PROXY_TOKEN}
    else:
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise RuntimeError("AI setup baaki hai: ANTHROPIC_API_KEY ya EXAMPAPER_AI_PROXY_URL set karein.")
        url = "https://api.anthropic.com/v1/messages"
        headers = {"content-type": "application/json", "x-api-key": key,
                   "anthropic-version": "2023-06-01"}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError("AI server ne error diya (%s). License/credits check karein." % e.code)
    except urllib.error.URLError:
        raise RuntimeError("Internet nahi chal raha. Scan ke liye internet zaroori hai.")
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    return _parse_json(text)


# ==========================================================================
# MAIN DISPATCHER — Mock ya Real AI
# ==========================================================================
def _call_proxy_server(images):
    """Aapke server.py se baat karo (jo Gemini use karta hai)."""
    import urllib.request
    import urllib.error
    import uuid
    
    proxy_url = os.environ.get("EXAMPAPER_PROXY_URL", "http://127.0.0.1:5100/api/scan")
    
    boundary = "----WebKitFormBoundary" + uuid.uuid4().hex
    body_parts = []
    for i, (raw, mime) in enumerate(images):
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            mime = "image/jpeg"
        body_parts.append(("--" + boundary + "\r\n").encode())
        body_parts.append(("Content-Disposition: form-data; name=\"images\"; filename=\"image%d.jpg\"\r\n" % i).encode())
        body_parts.append(("Content-Type: " + mime + "\r\n\r\n").encode())
        body_parts.append(raw)
        body_parts.append(b"\r\n")
    body_parts.append(("--" + boundary + "--\r\n").encode())
    body = b"".join(body_parts)
    
    req = urllib.request.Request(
        proxy_url, data=body,
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode("utf-8"))
            raise RuntimeError("Proxy error %s: %s" % (e.code, err.get("error", "unknown")))
        except (ValueError, json.JSONDecodeError):
            raise RuntimeError("Proxy server error %s" % e.code)
    except urllib.error.URLError:
        raise RuntimeError("Proxy server nahi chal raha. 'python server.py' chalao.")
    if "error" in data:
        raise RuntimeError("AI error: " + str(data["error"]))
    return data


def _call_ai(images):
    """
    Pehle proxy server try karta hai (Gemini).
    Agar proxy nahi chala, to purana Anthropic/mock use karta hai.
    """
    try:
        return _call_proxy_server(images)
    except RuntimeError as e:
        if "Proxy server nahi chal raha" not in str(e):
            raise
    
    if USE_REAL_AI:
        return _real_ai_response(images)

    if ALLOW_MOCK:
        return _mock_ai_response(images)

    raise RuntimeError(
        "AI server nahi chal raha (port 5100).\n"
        "server.py chalao ya ANTHROPIC_API_KEY set karein.\n"
        "Demo ke liye: set EXAMPAPER_ALLOW_MOCK=1"
    )

# --------------------------------------------------------------------------
# Type detection + flatten
# --------------------------------------------------------------------------
def _norm_type(t, marks):
    s = (t or "").strip().lower()
    if "mcq" in s or "multiple" in s or "बहु" in s:
        return "MCQ"
    if "fill" in s or "blank" in s or "रिक्त" in s:
        return "Fill"
    if "true" in s or "false" in s or "सत्य" in s:
        return "True/False"
    if "long" in s or "दीर्घ" in s:
        return "Long"
    if "short" in s or "लघु" in s:
        return "Short"
    return "Short" if marks <= 3 else "Long"


def _flatten(result):
    rows = []
    for sec in result.get("sections") or []:
        name = str(sec.get("name") or "A")[:10]
        for q in sec.get("questions") or []:
            text = str(q.get("text") or "").strip()
            if not text:
                continue
            marks = _int(q.get("marks"), 1)
            rows.append({"section": name, "text": text, "marks": marks,
                         "type": _norm_type(q.get("type"), marks),
                         "answer": str(q.get("answer") or "").strip()})
    return rows


# --------------------------------------------------------------------------
# Base Template (web UI)
# --------------------------------------------------------------------------
BASE = """<!doctype html>
<html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} - Exam Papers</title>
<style>
:root{--ink:#1d2433;--bg:#f7f6f2;--card:#fff;--line:#d9d6cc;--accent:#1b5e5a;--accent2:#0f3f3c;--muted:#667085}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 "Noto Sans Devanagari","Nirmala UI","Mangal","Segoe UI",system-ui,sans-serif}
nav{background:var(--accent2);display:flex;gap:4px;padding:0 12px;flex-wrap:wrap;align-items:center}
nav a{color:#e6f2f1;text-decoration:none;padding:12px 14px;font-weight:600}
nav a:hover{background:rgba(255,255,255,.12)}
nav .brand{margin-right:auto;font-weight:700;color:#fff}

.ep-banner{margin:0;background:linear-gradient(135deg,#0f3f3c,#1b5e5a 50%,#2d7a75);color:#fff;padding:14px 18px;display:flex;align-items:center;gap:16px;flex-wrap:wrap;box-shadow:inset 0 -3px 0 rgba(0,0,0,.15)}
.ep-banner img.ep-logo{height:56px;width:auto;border-radius:8px;background:#fff;padding:4px;flex:0 0 auto}
.ep-banner .ep-txt{flex:1 1 240px;min-width:200px}
.ep-banner .ep-txt h2{margin:0;font-size:1.1rem;color:#fff;letter-spacing:.3px}
.ep-banner .ep-txt p{margin:3px 0 0;font-size:.85rem;color:#d5eeeb}
.ep-banner .ep-feats{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.ep-banner .ep-feats span{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28);border-radius:999px;padding:3px 11px;font-size:.78rem;font-weight:600}
.ep-banner .ep-wa{display:inline-flex;align-items:center;gap:6px;background:#25d366;color:#fff !important;padding:8px 14px;border-radius:999px;font-weight:700;text-decoration:none;font-size:.85rem;box-shadow:0 3px 10px rgba(0,0,0,.25);white-space:nowrap}
.ep-banner .ep-wa:hover{background:#1ebe5b}
.ep-banner .ep-wa svg{width:16px;height:16px;flex:0 0 auto}
.ep-wa-float{position:fixed;right:18px;bottom:18px;z-index:9000;background:#25d366;color:#fff !important;border-radius:50%;width:54px;height:54px;display:flex;align-items:center;justify-content:center;box-shadow:0 6px 18px rgba(0,0,0,.35);text-decoration:none;transition:transform .15s}
.ep-wa-float:hover{background:#1ebe5b;transform:scale(1.05)}
.ep-wa-float svg{width:28px;height:28px}
@media(max-width:640px){.ep-banner{padding:10px 12px;gap:10px}.ep-banner img.ep-logo{height:42px}.ep-banner .ep-txt h2{font-size:1rem}.ep-wa-float{width:48px;height:48px;right:12px;bottom:12px}}

main{max-width:1080px;margin:0 auto;padding:18px 14px 60px}
h1{font-size:1.5rem;margin:.2em 0 .6em}h2{font-size:1.15rem;margin:1.2em 0 .5em}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px;margin-bottom:16px}
.row{display:flex;gap:12px;flex-wrap:wrap}.row>*{flex:1 1 160px}
label{display:block;font-size:.85rem;color:var(--muted);margin:8px 0 3px}
input,select,textarea{width:100%;padding:9px 10px;border:1px solid #bdb9ad;border-radius:6px;font:inherit;background:#fff}
textarea{min-height:70px;resize:vertical}
button,.btn{display:inline-block;background:var(--accent);color:#fff;border:0;border-radius:6px;padding:10px 18px;font:inherit;font-weight:600;cursor:pointer;text-decoration:none}
button:hover,.btn:hover{background:var(--accent2)}
.btn.ghost{background:transparent;color:var(--accent);border:1px solid var(--accent)}
.btn.danger,button.danger{background:#fff;color:#b42318;border:1px solid #e4b4ae}
.btn.small,button.small{padding:5px 10px;font-size:.85rem}
table{width:100%;border-collapse:collapse}
th,td{border-bottom:1px solid var(--line);padding:8px 6px;text-align:left;vertical-align:top}
th{font-size:.82rem;color:var(--muted);font-weight:600}
.msg{background:#fff7e6;border:1px solid #f2d492;padding:10px 14px;border-radius:6px;margin-bottom:14px;white-space:pre-line}
.err{background:#fdecea;border-color:#f0b3ac}
.ok{background:#e7f7ec;border-color:#a8d8b9}
.muted{color:var(--muted);font-size:.9rem}
.tag{display:inline-block;background:#e8f1f0;color:var(--accent2);border-radius:4px;padding:1px 8px;font-size:.8rem}
.tag.draft{background:#fff1d6;color:#8a5a00}
.stat{font-size:1.8rem;font-weight:700}
.pre{white-space:pre-line}
.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.actions form{margin:0}
</style></head><body>
<nav><span class="brand">Exam Papers</span>
<a href="{{ url_for('exam_paper.home') }}">Home</a>
<a href="{{ url_for('exam_paper.scan') }}">Scan Paper</a>
<a href="{{ url_for('exam_paper.bank') }}">Question Bank</a>
<a href="{{ url_for('exam_paper.generate') }}">Naya Paper</a></nav>
<div class="ep-banner">
  <img class="ep-logo" src="/static/papers/banner.png" alt="" onerror="this.style.display='none'">
  <div class="ep-txt">
    <h2>Exam Paper Pro</h2>
    <p>Photo se paper &bull; Question Bank &bull; Print/PDF &bull; Phone par bhi</p>
    <div class="ep-feats">
      <span>AI Paper</span><span>Hindi + English</span><span>School Style Print</span><span>LAN/Phone</span>
    </div>
  </div>
  <a class="ep-wa" href="https://wa.me/917007472441?text=Paper%20software%20ke%20baare%20mein%20jaankari%20chahiye" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.5 14.4c-.3-.1-1.7-.8-2-.9-.3-.1-.5-.1-.6.1-.2.3-.7.9-.9 1-.2.2-.3.2-.6.1-.3-.1-1.3-.5-2.5-1.5-.9-.8-1.5-1.8-1.7-2.1-.2-.3 0-.4.1-.6.1-.1.3-.3.4-.5.1-.2.2-.3.2-.5.1-.2 0-.4 0-.5 0-.1-.6-1.4-.8-1.9-.2-.5-.4-.4-.6-.4h-.5c-.2 0-.5.1-.7.3-.2.2-.9.9-.9 2.2 0 1.3.9 2.5 1.1 2.7.1.2 1.9 2.9 4.6 4 .6.3 1.1.4 1.5.5.6.2 1.2.2 1.6.1.5-.1 1.7-.7 1.9-1.3.2-.7.2-1.2.2-1.3 0-.1-.2-.2-.4-.3zM12 2C6.5 2 2 6.5 2 12c0 1.8.5 3.5 1.3 4.9L2 22l5.2-1.3c1.4.8 3 1.3 4.8 1.3 5.5 0 10-4.5 10-10S17.5 2 12 2zm0 18.2c-1.6 0-3.1-.4-4.4-1.2l-.3-.2-3.1.8.8-3-.2-.3c-.8-1.4-1.2-2.9-1.2-4.5C3.6 7.4 7.4 3.6 12 3.6s8.4 3.8 8.4 8.4-3.8 8.2-8.4 8.2z"/></svg> Paper Software Enquiry</a>
  <a class="ep-wa" href="https://wa.me/917007472441?text=Main%20software%20ke%20baare%20mein%20jaankari%20chahiye" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.5 14.4c-.3-.1-1.7-.8-2-.9-.3-.1-.5-.1-.6.1-.2.3-.7.9-.9 1-.2.2-.3.2-.6.1-.3-.1-1.3-.5-2.5-1.5-.9-.8-1.5-1.8-1.7-2.1-.2-.3 0-.4.1-.6.1-.1.3-.3.4-.5.1-.2.2-.3.2-.5.1-.2 0-.4 0-.5 0-.1-.6-1.4-.8-1.9-.2-.5-.4-.4-.6-.4h-.5c-.2 0-.5.1-.7.3-.2.2-.9.9-.9 2.2 0 1.3.9 2.5 1.1 2.7.1.2 1.9 2.9 4.6 4 .6.3 1.1.4 1.5.5.6.2 1.2.2 1.6.1.5-.1 1.7-.7 1.9-1.3.2-.7.2-1.2.2-1.3 0-.1-.2-.2-.4-.3zM12 2C6.5 2 2 6.5 2 12c0 1.8.5 3.5 1.3 4.9L2 22l5.2-1.3c1.4.8 3 1.3 4.8 1.3 5.5 0 10-4.5 10-10S17.5 2 12 2zm0 18.2c-1.6 0-3.1-.4-4.4-1.2l-.3-.2-3.1.8.8-3-.2-.3c-.8-1.4-1.2-2.9-1.2-4.5C3.6 7.4 7.4 3.6 12 3.6s8.4 3.8 8.4 8.4-3.8 8.2-8.4 8.2z"/></svg> Main Software Enquiry</a>
</div>
<a class="ep-wa-float" href="https://wa.me/917007472441?text=Enquiry" target="_blank" rel="noopener" title="WhatsApp par enquiry"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.5 14.4c-.3-.1-1.7-.8-2-.9-.3-.1-.5-.1-.6.1-.2.3-.7.9-.9 1-.2.2-.3.2-.6.1-.3-.1-1.3-.5-2.5-1.5-.9-.8-1.5-1.8-1.7-2.1-.2-.3 0-.4.1-.6.1-.1.3-.3.4-.5.1-.2.2-.3.2-.5.1-.2 0-.4 0-.5 0-.1-.6-1.4-.8-1.9-.2-.5-.4-.4-.6-.4h-.5c-.2 0-.5.1-.7.3-.2.2-.9.9-.9 2.2 0 1.3.9 2.5 1.1 2.7.1.2 1.9 2.9 4.6 4 .6.3 1.1.4 1.5.5.6.2 1.2.2 1.6.1.5-.1 1.7-.7 1.9-1.3.2-.7.2-1.2.2-1.3 0-.1-.2-.2-.4-.3zM12 2C6.5 2 2 6.5 2 12c0 1.8.5 3.5 1.3 4.9L2 22l5.2-1.3c1.4.8 3 1.3 4.8 1.3 5.5 0 10-4.5 10-10S17.5 2 12 2zm0 18.2c-1.6 0-3.1-.4-4.4-1.2l-.3-.2-3.1.8.8-3-.2-.3c-.8-1.4-1.2-2.9-1.2-4.5C3.6 7.4 7.4 3.6 12 3.6s8.4 3.8 8.4 8.4-3.8 8.2-8.4 8.2z"/></svg></a>
<main>
{% if msg %}<div class="msg {{ 'err' if err else ('ok' if ok else '') }}">{{ msg }}</div>{% endif %}
{{ body }}
</main></body></html>"""


def page(title, body_tpl, msg=None, err=False, ok=False, **ctx):
    ctx.setdefault("maxc", _max_class())
    body = render_template_string(body_tpl, **ctx)
    return render_template_string(BASE, title=title, body=Markup(body),
                                  msg=msg if msg is not None else request.args.get("msg"),
                                  err=err or bool(request.args.get("err")),
                                  ok=ok or bool(request.args.get("ok")))


# --------------------------------------------------------------------------
# Page Templates
# --------------------------------------------------------------------------
HOME_T = """
<h1>Exam Paper Studio</h1>
{% if mock_mode %}
<div class="msg ok"><b>Demo Mode:</b> Mock AI active hai. Real papers scan karne ke liye <code>EXAMPAPER_USE_REAL_AI=1</code> aur <code>ANTHROPIC_API_KEY</code> set karein.</div>
{% endif %}
<div class="row">
  <div class="card"><div class="stat">{{ nq }}</div>Question Bank mein questions</div>
  <div class="card"><div class="stat">{{ npapers }}</div>Ab tak bane papers</div>
</div>
<div class="actions" style="margin-bottom:18px">
  <a class="btn" href="{{ url_for('exam_paper.scan') }}">Paper ki photo scan karein</a>
  <a class="btn ghost" href="{{ url_for('exam_paper.generate') }}">Question Bank se naya paper banayein</a>
</div>
<h2>Haal ke papers</h2>
<div class="card">
{% if papers %}<table>
<tr><th>#</th><th>Exam</th><th>Class / Subject</th><th>Status</th><th></th></tr>
{% for p in papers %}<tr>
<td>{{ p.id }}</td><td>{{ p.exam_name }}</td><td>{{ p.class_level }} / {{ p.subject }}</td>
<td><span class="tag {{ p.status }}">{{ 'Approved' if p.status=='approved' else 'Draft' }}</span></td>
<td><a href="{{ url_for('exam_paper.paper_view', pid=p.id) }}">Kholein</a></td></tr>{% endfor %}
</table>{% else %}<p class="muted">Abhi koi paper nahi bana. Pehle ek purana paper scan karein.</p>{% endif %}
</div>"""

SCAN_T = """
<h1>Paper scan karein</h1>
{% if mock_mode %}
<div class="msg ok"><b>Demo Mode:</b> Mock AI active hai — fake questions milenge. Real scan ke liye API key set karein.</div>
{% endif %}
<div class="card">
<form method="post" enctype="multipart/form-data" onsubmit="var b=this.querySelector('button');b.disabled=true;b.textContent='Padh raha hu... 30-60 second lagenge';">
<p class="muted">Purane paper ki saaf photo lein (printed ya handwritten). Kai page hon to sab ek saath chunein.
Scan ke liye internet zaroori hai.</p>
<label>Gallery / file se photo</label>
<input type="file" name="images" accept="image/*" multiple>
<label>Ya seedha camera se (phone par)</label>
<input type="file" name="camera" accept="image/*" capture="environment">
<p><button type="submit">Paper padho</button></p>
</form></div>"""

REVIEW_T = """
<h1>Check karein, phir save karein</h1>
<p class="muted">AI se galti ho sakti hai, khaas kar handwritten Hindi mein. Har question dekh lein. Galat wale ko theek karein ya "Hatao" tick karein.</p>
<form method="post" action="{{ url_for('exam_paper.scan_save') }}">
<div class="card"><div class="row">
<div><label>Class</label><input name="class_level" type="number" min="1" max="{{ maxc }}" value="{{ meta.cls }}" required></div>
<div><label>Subject</label><input name="subject" value="{{ meta.subject }}" required></div>
<div><label>Chapter (agar sab ek hi chapter ke hain)</label><input name="chapter" value=""></div>
<div><label>Total marks</label><input name="total_marks" type="number" value="{{ meta.total }}"></div>
</div></div>
<input type="hidden" name="n" value="{{ rows|length }}">
<div class="card" style="overflow-x:auto">
<table>
<tr><th>Hatao</th><th>Sec</th><th>Type</th><th>Marks</th><th>Question</th><th>Answer (optional)</th></tr>
{% for r in rows %}{% set i = loop.index0 %}
<tr>
<td><input type="checkbox" name="del_{{i}}" style="width:auto"></td>
<td style="width:60px"><input name="section_{{i}}" value="{{ r.section }}"></td>
<td style="width:110px"><select name="type_{{i}}">{% for t in qtypes %}<option {{ 'selected' if t==r.type }}>{{ t }}</option>{% endfor %}</select></td>
<td style="width:70px"><input name="marks_{{i}}" type="number" value="{{ r.marks }}"></td>
<td style="min-width:280px"><textarea name="text_{{i}}">{{ r.text }}</textarea></td>
<td style="min-width:140px"><textarea name="answer_{{i}}">{{ r.answer }}</textarea></td>
</tr>{% endfor %}
</table></div>
<button type="submit">Question Bank mein save karein</button>
<a class="btn ghost" href="{{ url_for('exam_paper.scan') }}">Dobara scan</a>
</form>"""

BANK_T = """
<h1>Question Bank</h1>
<form method="get" class="card"><div class="row">
<div><label>Class</label><input name="cls" type="number" value="{{ f.cls }}"></div>
<div><label>Subject</label><input name="subject" value="{{ f.subject }}" list="subjects"></div>
<div><label>Type</label><select name="qtype"><option value="">Sab</option>{% for t in qtypes %}<option {{ 'selected' if t==f.qtype }}>{{ t }}</option>{% endfor %}</select></div>
<div><label>Dhundhein</label><input name="q" value="{{ f.q }}"></div>
</div><datalist id="subjects">{% for s in subjects %}<option value="{{ s }}">{% endfor %}</datalist>
<p><button type="submit">Filter</button> <a class="btn ghost" href="{{ url_for('exam_paper.bank_edit', qid=0) }}">Naya question jodein</a></p></form>
<p class="muted">{{ total }} question mile{% if total > rows|length %} (pehle {{ rows|length }} dikh rahe hain){% endif %}.</p>
<div class="card" style="overflow-x:auto">
{% if rows %}<table>
<tr><th>Class</th><th>Subject</th><th>Type</th><th>Marks</th><th>Question</th><th>Use</th><th></th></tr>
{% for r in rows %}<tr>
<td>{{ r.class_level }}</td><td>{{ r.subject }}{% if r.chapter %}<div class="muted">{{ r.chapter }}</div>{% endif %}</td>
<td>{{ r.qtype }}</td><td>{{ r.marks }}</td><td class="pre">{{ r.text }}</td><td>{{ r.times_used }}x</td>
<td class="actions"><a class="btn ghost small" href="{{ url_for('exam_paper.bank_edit', qid=r.id) }}">Edit</a>
<form method="post" action="{{ url_for('exam_paper.bank_delete', qid=r.id) }}" onsubmit="return confirm('Ye question hata dein?')"><button class="danger small">Hatao</button></form></td>
</tr>{% endfor %}</table>
{% else %}<p class="muted">Koi question nahi mila. Pehle paper scan karein.</p>{% endif %}
</div>"""

BANK_EDIT_T = """
<h1>{{ 'Question edit karein' if q.id else 'Naya question' }}</h1>
<form method="post" class="card">
<div class="row">
<div><label>Class</label><input name="class_level" type="number" min="1" max="{{ maxc }}" value="{{ q.class_level }}" required></div>
<div><label>Subject</label><input name="subject" value="{{ q.subject }}" required></div>
<div><label>Chapter</label><input name="chapter" value="{{ q.chapter or '' }}"></div>
<div><label>Type</label><select name="qtype">{% for t in qtypes %}<option {{ 'selected' if t==q.qtype }}>{{ t }}</option>{% endfor %}</select></div>
<div><label>Marks</label><input name="marks" type="number" value="{{ q.marks }}"></div>
</div>
<label>Question</label><textarea name="text" required style="min-height:120px">{{ q.text }}</textarea>
<label>Answer (optional)</label><textarea name="answer">{{ q.answer or '' }}</textarea>
<p><button type="submit">Save</button> <a class="btn ghost" href="{{ url_for('exam_paper.bank') }}">Wapas</a></p>
</form>"""

GEN_T = """
<h1>Naya paper banayein</h1>
<p class="muted">Ye Question Bank se banta hai, internet nahi chahiye. Kam use hue questions pehle chune jate hain, taaki paper repeat na ho.</p>
<form method="post">
<div class="card"><div class="row">
<div><label>School ka naam</label><input name="school_name" value="{{ pre.school }}" placeholder="Apne school ka naam" {{ 'readonly' if lock_school else '' }}></div>
<div><label>Exam ka naam</label><input name="exam_name" value="{{ pre.exam }}" placeholder="Half Yearly Examination 2026" required></div>
<div><label>Class</label><input name="class_level" type="number" min="1" max="{{ maxc }}" value="{{ pre.cls }}" required></div>
<div><label>Subject</label><input name="subject" value="{{ pre.subject }}" list="subjects" required></div>
<div><label>Samay (minute)</label><input name="duration" type="number" value="{{ pre.duration }}"></div>
<div><label>Chapter (optional)</label><input name="chapter" value=""></div>
</div><datalist id="subjects">{% for s in subjects %}<option value="{{ s }}">{% endfor %}</datalist></div>
<h2>Paper ka pattern</h2>
{% if from_scan %}<p class="muted">Ye pattern aapke scan kiye paper se bhara gaya hai. Chaho to badal lo.</p>{% endif %}
<div class="card" style="overflow-x:auto"><table>
<tr><th>Section</th><th>Type</th><th>Kitne question</th><th>Har question ke marks</th></tr>
{% for r in rows %}{% set i = loop.index0 %}<tr>
<td><input name="sec_{{i}}" value="{{ r.name }}" style="width:70px"></td>
<td><select name="type_{{i}}"><option value="">-</option>{% for t in qtypes %}<option {{ 'selected' if t==r.type }}>{{ t }}</option>{% endfor %}</select></td>
<td><input name="count_{{i}}" type="number" min="0" value="{{ r.count }}"></td>
<td><input name="marks_{{i}}" type="number" min="0" value="{{ r.marks }}"></td></tr>{% endfor %}
</table></div>
<input type="hidden" name="n" value="{{ rows|length }}">
<button type="submit">Paper banayein</button>
</form>"""

PAPER_T = """
<h1>{{ p.exam_name }} <span class="tag {{ p.status }}">{{ 'Approved' if p.status=='approved' else 'Draft - review baaki' }}</span></h1>
<p class="muted">Class {{ p.class_level }} / {{ p.subject }} / {{ total }} marks / {{ p.duration_minutes }} minute</p>
<div class="actions" style="margin-bottom:14px">
{% if p.status != 'approved' %}
<form method="post" action="{{ url_for('exam_paper.paper_approve', pid=p.id) }}"><button>Approve karein</button></form>
{% else %}
<a class="btn" href="{{ url_for('exam_paper.paper_print', pid=p.id) }}" target="_blank">Print / PDF</a>
<a class="btn ghost" href="{{ url_for('exam_paper.paper_print', pid=p.id, key=1) }}" target="_blank">Answer key</a>
{% endif %}
<form method="post" action="{{ url_for('exam_paper.paper_delete', pid=p.id) }}" onsubmit="return confirm('Poora paper hata dein?')"><button class="danger">Paper hatao</button></form>
</div>
{% for sec, items in sections %}
<div class="card"><h2 style="margin-top:0">Section {{ sec }}</h2>
{% for it in items %}<div style="padding:10px 0;border-top:1px solid var(--line)">
<div class="pre"><b>{{ it.num }}.</b> {{ it.text }} <span class="muted">[{{ it.marks }}]</span></div>
{% if p.status != 'approved' %}<div class="actions" style="margin-top:6px">
<form method="post" action="{{ url_for('exam_paper.paper_replace', pid=p.id, pqid=it.pqid) }}"><button class="ghost btn small" style="background:transparent;color:var(--accent);border:1px solid var(--accent)">Badlein</button></form>
<form method="post" action="{{ url_for('exam_paper.paper_remove', pid=p.id, pqid=it.pqid) }}"><button class="danger small">Hatao</button></form>
</div>{% endif %}</div>{% endfor %}</div>
{% else %}<div class="card muted">Is paper mein koi question nahi. Question Bank mein questions jodein aur naya paper banayein.</div>{% endfor %}"""


# --------------------------------------------------------------------------
# PRINT_T - School-style paper (Mahadev Pd. Singh Jr. High School)
# --------------------------------------------------------------------------
PRINT_T = """<!doctype html><html lang="hi"><head><meta charset="utf-8">
<title>{{ p.exam_name }} - Class {{ p.class_level }} {{ p.subject }}</title>
<style>
@page{size:A4;margin:10mm 10mm 8mm 10mm}
.wm{position:fixed;top:45%;left:50%;transform:translate(-50%,-50%) rotate(-28deg);font:700 54pt Arial,sans-serif;color:rgba(0,0,0,.09);white-space:nowrap;pointer-events:none;z-index:9999;-webkit-print-color-adjust:exact;print-color-adjust:exact}
*{box-sizing:border-box}
body{font:12.5pt/1.45 "Noto Serif Devanagari","Mangal","Nirmala UI","Times New Roman",serif;color:#000;margin:0;background:#fff}
.bar{background:#fff7e6;padding:8px 12px;font:14px sans-serif;border-bottom:1px solid #ddd;position:sticky;top:0;z-index:99;text-align:center}
.bar button{padding:7px 16px;font-size:14px;cursor:pointer;background:#1b5e5a;color:#fff;border:0;border-radius:4px;font-weight:600}
.bar button:hover{background:#0f3f3c}
.sheet{max-width:190mm;margin:0 auto;padding:4mm;background:#fff}
.head{display:flex;align-items:center;gap:10pt;border-bottom:2.5pt double #000;padding-bottom:5pt;margin-bottom:6pt}
.head .logo{width:75pt;height:75pt;flex-shrink:0;object-fit:contain}
.head .info{flex:1;text-align:center}
.head h1{font-size:17pt;margin:0;font-weight:bold;letter-spacing:.4pt;line-height:1.15;color:#0a3d0a}
.head .addr{font-size:10pt;margin:2pt 0 0;color:#222;font-weight:600}
.head .motto{font-size:9.5pt;margin:1pt 0 0;color:#333;font-style:italic}
.head .sess{font-size:10.5pt;margin:2pt 0 0;font-weight:bold}
.exam-title{text-align:center;font-size:14pt;font-weight:bold;margin:6pt 0 4pt;text-transform:uppercase;letter-spacing:.5pt}
.exam-title span{border-bottom:1.5pt solid #000;padding:0 8pt 1pt}
.meta{display:flex;justify-content:space-between;font-size:11pt;font-weight:bold;border-top:1.2pt solid #000;border-bottom:1.2pt solid #000;padding:3pt 4pt;margin:5pt 0}
.ins{font-size:10pt;border:0.8pt solid #000;padding:4pt 7pt;margin:5pt 0;background:#fcfcf7;line-height:1.4}
.ins b{font-size:10.5pt;display:block;margin-bottom:2pt}
.ins ol{margin:2pt 0 0 14pt;padding:0}
.ins li{margin:1pt 0}
.stu{display:flex;justify-content:space-between;font-size:11pt;margin:6pt 0;font-weight:bold;gap:8pt}
.stu span{border-bottom:1pt dotted #000;flex:1;padding-bottom:1pt}
.sec{margin:12pt 0 5pt;page-break-after:avoid}
.sec .title{font-size:12pt;font-weight:bold;text-align:center;background:#0a3d0a;color:#fff;padding:2.5pt 0;letter-spacing:.5pt;border-radius:2pt}
.sec .meta2{display:flex;justify-content:space-between;font-size:9.5pt;font-style:italic;margin-top:1.5pt;padding:0 4pt;color:#222}
.q{display:flex;gap:5pt;margin:5pt 0;page-break-inside:avoid;font-size:11.5pt}
.q .n{min-width:22pt;font-weight:bold}
.q .t{flex:1;white-space:pre-line}
.q .m{min-width:28pt;text-align:right;font-weight:bold}
.ans{font-size:10.5pt;margin-top:2pt;color:#003366;background:#eef6ff;padding:2.5pt 5pt;border-left:2.5pt solid #003366;border-radius:2pt}
.ans b{color:#000}
.foot{margin-top:14pt;padding-top:5pt;border-top:1pt solid #555;display:flex;justify-content:space-between;font-size:9pt;color:#222}
.foot .best{font-weight:bold;font-size:10.5pt;color:#0a3d0a;letter-spacing:.3pt}
@media print{
  .bar{display:none}
  body{background:#fff}
  .sheet{padding:0;max-width:none}
  .q{page-break-inside:avoid}
  .sec{page-break-after:avoid}
  .head{border-bottom-color:#000 !important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .sec .title{background:#000 !important;color:#fff !important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .ans{background:#eef6ff !important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
</style></head><body>
<div class="bar">
  {% if key %}<b>📋 Answer Key</b>{% else %}<b>📄 Question Paper</b>{% endif %}
  — <button onclick="window.print()">🖨️ Print / PDF Save karein</button>
</div>
<div class="sheet">
  <div class="head">
    <img class="logo" src="{{ p.school_logo or '/static/papers/school_logo.png' }}" alt="School Logo" onerror="this.style.display='none'">
    <div class="info">
      <h1>{{ p.school_name or '' }}</h1>
      {% if school_address %}<p class="addr">{{ school_address }}</p>{% endif %}
      {% if school_motto %}<p class="motto">{{ school_motto }}</p>{% endif %}
      <p class="sess">Session: {{ p.academic_year or '2026-27' }}</p>
    </div>
    <div style="width:75pt"></div>
  </div>
  <div class="exam-title">
    <span>{{ p.exam_name }}{% if key %} — ANSWER KEY{% endif %}</span>
  </div>
  <div class="meta">
    <span>Class: {{ p.class_level }}</span>
    <span>Subject: {{ p.subject }}</span>
    <span>Time: {{ p.duration_minutes }} min</span>
    <span>M.M.: {{ total }}</span>
  </div>
  {% if not key %}
  <div class="ins">
    <b>निर्देश / General Instructions:</b>
    <ol>
      <li>All questions are compulsory. (सभी प्रश्न अनिवार्य हैं।)</li>
      <li>Marks are indicated against each question. (प्रत्येक प्रश्न के अंक उसके सामने दिए गए हैं।)</li>
      <li>Write neatly and legibly. (साफ़ और सुंदर लिखावट में उत्तर लिखिए।)</li>
      <li>15 minutes are allotted for reading the question paper. (प्रश्न पत्र पढ़ने के लिए 15 मिनट दिए गए हैं।)</li>
    </ol>
  </div>
  {% endif %}
  {% if not key %}
  <div class="stu">
    <span>Name: ________________________</span>
    <span>Roll No: ____________</span>
    <span>Section: __________</span>
  </div>
  {% endif %}
  {% for sec, items in sections %}
  <div class="sec">
    <div class="title">SECTION {{ sec }}</div>
    <div class="meta2">
      <span>{{ items|map(attribute='label')|unique|join(' / ') }}</span>
      {% set _m = items|map(attribute='marks')|unique|list %}<span>{% if _m|length == 1 %}Each question: {{ _m[0] }} mark{{ 's' if _m[0] > 1 else '' }}{% else %}Marks: {{ _m|join(' / ') }}{% endif %}</span>
    </div>
    {% for it in items %}
    <div class="q">
      <div class="n">Q{{ it.num }}.</div>
      <div class="t"><span contenteditable="true" data-pqid="{{ it.pqid }}" oninput="markDirty(this)" spellcheck="false">{{ it.text }}</span>{% if key %}<div class="ans"><b>Ans:</b> {{ it.answer or '—' }}</div>{% endif %}</div>
      <div class="m">[{{ it.marks }}]</div>
    </div>
    {% endfor %}
  </div>
  {% endfor %}
  <div class="foot">
    <span><i class="fschool" style="font-style:normal">{{ p.school_name or '' }} — </i>{{ p.exam_name }}</span>
    <span class="best">✱✱✱ All The Best ✱✱✱</span>
    <span>Class {{ p.class_level }} / {{ p.subject }}</span>
  </div>
</div>

{% if watermark %}<div class="wm">TRIAL VERSION - Exam Paper Pro</div>{% endif %}
<div id="edit-toolbar" style="position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#1a5e3a;color:#fff;padding:10px 20px;border-radius:8px;box-shadow:0 4px 12px rgba(0,0,0,0.3);display:none;z-index:9999;gap:12px;align-items:center;font-family:Arial,sans-serif;">
  <span style="font-size:14px;">&#128221; Kuch changes kiye hain</span>
  <button onclick="saveEdits()" style="background:#fff;color:#1a5e3a;border:none;padding:8px 18px;border-radius:5px;font-weight:600;cursor:pointer;font-size:14px;">&#128190; Save Changes</button>
  <button onclick="location.reload()" style="background:transparent;color:#fff;border:1px solid #fff;padding:8px 18px;border-radius:5px;cursor:pointer;font-size:14px;">Cancel</button>
</div>

<div id="translate-panel" style="position:fixed;top:80px;right:20px;background:#fff;border:1px solid #ddd;padding:10px;border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,0.15);display:none;z-index:9999;font-family:Arial,sans-serif;">
  <div style="font-size:12px;color:#666;margin-bottom:8px;">&#127760; Translate karo:</div>
  <button onclick="translateSelected('hi')" style="background:#1a5e3a;color:#fff;border:none;padding:6px 12px;border-radius:4px;cursor:pointer;font-size:13px;margin-right:6px;">&rarr; &#2361;&#2367;&#2344;&#2381;&#2342;&#2368;</button>
  <button onclick="translateSelected('en')" style="background:#1a5e3a;color:#fff;border:none;padding:6px 12px;border-radius:4px;cursor:pointer;font-size:13px;">&rarr; English</button>
</div>

<script>
var dirty = {};

document.addEventListener('mouseup', function() {
  setTimeout(function() {
    var sel = window.getSelection();
    if (sel && sel.toString().trim().length > 2) {
      var n = sel.anchorNode;
      while (n && n.nodeType !== 1) n = n.parentNode;
      while (n && !(n.getAttribute && n.getAttribute('data-pqid'))) n = n.parentNode;
      if (n) {
        document.getElementById('translate-panel').style.display = 'block';
        return;
      }
    }
    document.getElementById('translate-panel').style.display = 'none';
  }, 100);
});

function markDirty(el) {
  var pqid = el.getAttribute('data-pqid');
  dirty[pqid] = el.innerText;
  document.getElementById('edit-toolbar').style.display = 'flex';
}

function translateSelected(target) {
  var sel = window.getSelection();
  if (!sel || !sel.toString().trim()) return;
  var text = sel.toString().trim();
  var range = sel.getRangeAt(0);
  var n = range.startContainer;
  while (n && n.nodeType !== 1) n = n.parentNode;
  while (n && !(n.getAttribute && n.getAttribute('data-pqid'))) n = n.parentNode;
  var pqid = n ? n.getAttribute('data-pqid') : null;
  document.getElementById('translate-panel').style.display = 'none';
  var panel = document.getElementById('translate-panel');
  panel.innerHTML = '<div style="font-size:13px;color:#666;">Translating...</div>';
  fetch('/papers/api/translate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({text: text, target: target})
  })
  .then(function(r) { return r.json(); })
  .then(function(data) {
    if (data.error) { alert(data.error); }
    else {
      range.deleteContents();
      range.insertNode(document.createTextNode(data.translated));
      if (n) markDirty(n);
    }
  })
  .catch(function(e) { alert('Translate fail: ' + e); });
}

function saveEdits() {
  var items = [];
  document.querySelectorAll('[contenteditable="true"][data-pqid]').forEach(function(el) {
    items.push({pqid: el.getAttribute('data-pqid'), text: el.innerText});
  });
  var url = window.location.pathname.replace(/\\/print$/, '/save-edits');
  fetch(url, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({items: items})
  })
  .then(function(r) { return r.json(); })
  .then(function(data) {
    if (data.error) { alert(data.error); return; }
    alert('\u2705 ' + (data.saved || 0) + ' questions save ho gaye!');
    document.getElementById('edit-toolbar').style.display = 'none';
    dirty = {};
  })
  .catch(function(e) { alert('Save fail: ' + e); });
}
</script>
</body></html>"""


LOGIN_T = """
<h1>PIN daalein</h1>
<p class="muted">Ye school ke LAN par hai. Aage badhne ke liye PIN chahiye.</p>
<form method="post" class="card" style="max-width:400px">
<input type="hidden" name="next" value="{{ next }}">
<label>PIN</label>
<input name="pin" type="password" autofocus required>
<p><button>Login</button></p>
</form>
"""


@exam_bp.route("/lan-login", methods=["GET", "POST"])
def lan_login():
    if not LAN_PIN:
        return redirect("/auto/")
    nxt = request.values.get("next") or "/auto/"
    if not nxt.startswith("/"):
        nxt = "/auto/"
    if request.method == "POST":
        pin = (request.form.get("pin") or "").strip()
        if pin and hmac.compare_digest(pin.encode(), LAN_PIN.encode()):
            resp = redirect(nxt)
            resp.set_cookie(LAN_COOKIE, _pin_signature(), max_age=30*24*3600,
                            httponly=True, samesite="Lax")
            return resp
        return page("Login", LOGIN_T, msg="Galat PIN.", err=True, next=nxt)
    return page("Login", LOGIN_T, next=nxt)


# --------------------------------------------------------------------------
# ROUTES: Home
# --------------------------------------------------------------------------
@exam_bp.route("/")
def home():
    con = db()
    nq = con.execute("SELECT COUNT(*) c FROM questions").fetchone()["c"]
    npapers = con.execute("SELECT COUNT(*) c FROM papers").fetchone()["c"]
    papers = con.execute("SELECT * FROM papers ORDER BY id DESC LIMIT 10").fetchall()
    con.close()
    return page("Home", HOME_T, nq=nq, npapers=npapers, papers=papers,
                mock_mode=ALLOW_MOCK)


# --------------------------------------------------------------------------
# ROUTES: Scan
# --------------------------------------------------------------------------
@exam_bp.route("/scan", methods=["GET", "POST"])
def scan():
    if request.method == "GET":
        return page("Scan", SCAN_T, mock_mode=ALLOW_MOCK)
    files = request.files.getlist("images") + request.files.getlist("camera")
    files = [f for f in files if f and f.filename]
    if not files:
        return page("Scan", SCAN_T, msg="Pehle koi photo chunein.", err=True, mock_mode=ALLOW_MOCK)
    if len(files) > 6:
        return page("Scan", SCAN_T, msg="Ek baar mein 6 page tak hi scan karein.", err=True, mock_mode=ALLOW_MOCK)
    try:
        _ai_check()
        images = [_prep_image(f.read(), f.mimetype) for f in files]
        result = _call_ai(images)
        _ai_consume()
        rows = _flatten(result)
    except (ValueError, RuntimeError) as e:
        return page("Scan", SCAN_T, msg=str(e), err=True, mock_mode=ALLOW_MOCK)
    except Exception:
        return page("Scan", SCAN_T, msg="Scan nahi ho paya. Photo saaf lekar dobara try karein.", err=True, mock_mode=ALLOW_MOCK)
    if not rows:
        return page("Scan", SCAN_T, msg="Photo mein koi question nahi mila. Poora paper frame mein rakhkar saaf photo lein.", err=True, mock_mode=ALLOW_MOCK)
    meta = {"cls": result.get("class") or "", "subject": result.get("subject") or "",
            "total": result.get("total_marks") or sum(r["marks"] for r in rows)}
    return page("Review", REVIEW_T, rows=rows, meta=meta, qtypes=QTYPES)


@exam_bp.route("/scan/save", methods=["POST"])
def scan_save():
    f = request.form
    cls, subject = _int(f.get("class_level")), (f.get("subject") or "").strip()
    chapter = (f.get("chapter") or "").strip() or None
    if not (1 <= cls <= 12) or not subject:
        return page("Review", "<p>Class aur Subject zaroori hain. Peeche jakar bharein.</p>", msg="Class/Subject khali hai.", err=True)
    _cm = _class_block_msg(cls)
    if _cm:
        return page("Review", "<p>Peeche jakar sahi class chunein.</p>", msg=_cm, err=True)
    con = db()
    existing = {_norm(r["text"]) for r in con.execute(
        "SELECT text FROM questions WHERE class_level=? AND lower(subject)=lower(?)", (cls, subject))}
    scan_id = con.execute("INSERT INTO scans(class_level,subject,total_marks,created_at) VALUES(?,?,?,?)",
                          (cls, subject, _int(f.get("total_marks")), _now())).lastrowid
    saved = skipped = 0
    groups = {}
    for i in range(_int(f.get("n"))):
        if f.get("del_%d" % i):
            continue
        text = (f.get("text_%d" % i) or "").strip()
        if not text:
            continue
        sec = (f.get("section_%d" % i) or "A").strip() or "A"
        qtype = f.get("type_%d" % i) or "Short"
        marks = _int(f.get("marks_%d" % i), 1)
        key = (sec, qtype, marks)
        groups[key] = groups.get(key, 0) + 1
        if _norm(text) in existing:
            skipped += 1
            continue
        existing.add(_norm(text))
        con.execute("""INSERT INTO questions(class_level,subject,chapter,qtype,marks,text,answer,
                       source,scan_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (cls, subject, chapter, qtype, marks, text,
                     (f.get("answer_%d" % i) or "").strip() or None, "scanned", scan_id, _now()))
        saved += 1
    pattern = [{"name": k[0], "type": k[1], "marks": k[2], "count": c} for k, c in groups.items()]
    con.execute("UPDATE scans SET pattern_json=? WHERE id=?", (json.dumps(pattern), scan_id))
    con.commit()
    con.close()
    msg = "%d question save hue." % saved
    if skipped:
        msg += " %d pehle se bank mein the, isliye chhod diye." % skipped
    msg += "\nAb isi pattern par naya paper banane ke liye 'Naya paper' dabayein."
    return redirect(url_for_gen(scan_id, msg))


def url_for_gen(scan_id, msg):
    return "%s/generate?scan=%d&msg=%s" % (exam_bp.url_prefix, scan_id, urllib.parse.quote(msg))


# --------------------------------------------------------------------------
# ROUTES: Question Bank
# --------------------------------------------------------------------------
@exam_bp.route("/bank")
def bank():
    f = {"cls": request.args.get("cls", ""), "subject": request.args.get("subject", ""),
         "qtype": request.args.get("qtype", ""), "q": request.args.get("q", "")}
    where, params = [], []
    if f["cls"]:
        where.append("class_level=?")
        params.append(_int(f["cls"]))
    if f["subject"]:
        where.append("lower(subject)=lower(?)")
        params.append(f["subject"].strip())
    if f["qtype"]:
        where.append("qtype=?")
        params.append(f["qtype"])
    if f["q"]:
        where.append("text LIKE ?")
        params.append("%" + f["q"] + "%")
    sql = " WHERE " + " AND ".join(where) if where else ""
    con = db()
    total = con.execute("SELECT COUNT(*) c FROM questions" + sql, params).fetchone()["c"]
    rows = con.execute("SELECT * FROM questions" + sql + " ORDER BY id DESC LIMIT 200", params).fetchall()
    subjects = [r["subject"] for r in con.execute("SELECT DISTINCT subject FROM questions ORDER BY subject")]
    con.close()
    return page("Bank", BANK_T, rows=rows, total=total, f=f, qtypes=QTYPES, subjects=subjects)


@exam_bp.route("/bank/<int:qid>/edit", methods=["GET", "POST"])
def bank_edit(qid):
    con = db()
    if request.method == "POST":
        f = request.form
        vals = (_int(f.get("class_level")), (f.get("subject") or "").strip(),
                (f.get("chapter") or "").strip() or None, f.get("qtype") or "Short",
                _int(f.get("marks"), 1), (f.get("text") or "").strip(),
                (f.get("answer") or "").strip() or None)
        if not vals[5] or not vals[1] or not (1 <= vals[0] <= 12):
            con.close()
            return redirect("%s/bank/%d/edit?err=1&msg=%s" % (exam_bp.url_prefix, qid, urllib.parse.quote("Class, Subject aur Question bharna zaroori hai.")))
        _cm = _class_block_msg(vals[0])
        if _cm:
            con.close()
            return redirect("%s/bank/%d/edit?err=1&msg=%s" % (exam_bp.url_prefix, qid, urllib.parse.quote(_cm)))
        if qid:
            con.execute("""UPDATE questions SET class_level=?,subject=?,chapter=?,qtype=?,marks=?,text=?,answer=?
                           WHERE id=?""", vals + (qid,))
        else:
            con.execute("""INSERT INTO questions(class_level,subject,chapter,qtype,marks,text,answer,source,created_at)
                           VALUES(?,?,?,?,?,?,?,?,?)""", vals + ("manual", _now()))
        con.commit()
        con.close()
        return redirect("%s/bank?msg=%s" % (exam_bp.url_prefix, urllib.parse.quote("Question save ho gaya.")))
    if qid:
        q = con.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
        if not q:
            con.close()
            abort(404)
        q = dict(q)
    else:
        q = {"id": 0, "class_level": "", "subject": "", "chapter": "", "qtype": "Short",
             "marks": 1, "text": "", "answer": ""}
    con.close()
    return page("Question", BANK_EDIT_T, q=q, qtypes=QTYPES)


@exam_bp.route("/bank/<int:qid>/delete", methods=["POST"])
def bank_delete(qid):
    con = db()
    in_use = con.execute("""SELECT COUNT(*) c FROM paper_questions pq JOIN papers p ON p.id=pq.paper_id
                            WHERE pq.question_id=? AND p.status='approved'""", (qid,)).fetchone()["c"]
    if in_use:
        con.close()
        return redirect("%s/bank?err=1&msg=%s" % (exam_bp.url_prefix, urllib.parse.quote(
            "Ye question approved paper mein use hua hai, isliye hata nahi sakte.")))
    con.execute("DELETE FROM paper_questions WHERE question_id=?", (qid,))
    con.execute("DELETE FROM questions WHERE id=?", (qid,))
    con.commit()
    con.close()
    return redirect("%s/bank?msg=%s" % (exam_bp.url_prefix, urllib.parse.quote("Question hata diya.")))


# --------------------------------------------------------------------------
# ROUTES: Generate Paper
# --------------------------------------------------------------------------
def _pick(con, cls, subject, chapter, qtype, marks, count, exclude, prefer_not=None):
    if prefer_not is None:
        prefer_not = set()
    sql = "SELECT * FROM questions WHERE class_level=? AND lower(subject)=lower(?) AND qtype=?"
    params = [cls, subject, qtype]
    if chapter:
        sql += " AND lower(chapter) LIKE ?"
        params.append("%" + chapter.lower() + "%")
    cands = [dict(r) for r in con.execute(sql, params) if r["id"] not in exclude]
    random.shuffle(cands)
    cands.sort(key=lambda c: (c["marks"] != marks, c["id"] in prefer_not, c["times_used"]))  # PATCH_ISSUE6_APPLIED
    return cands[:count]


def _used_in_other_drafts(con, pid, cls, subject):
    """PATCH_ISSUE6_APPLIED: Last 5 papers (draft+approved) ke questions
    ko deprioritize karo. Agar pool chhota, purane bhi pick ho sakte."""
    try:
        LAST_N = 5
        rows = con.execute(
            """SELECT DISTINCT pq.question_id
               FROM paper_questions pq
               JOIN papers p ON p.id = pq.paper_id
               WHERE p.class_level = ? AND p.subject = ?
                 AND p.id != ?
                 AND p.id IN (
                     SELECT id FROM papers
                     WHERE class_level = ? AND subject = ?
                     ORDER BY id DESC LIMIT ?
                 )""",
            (cls, subject, pid, cls, subject, LAST_N)
        ).fetchall()
        return {r[0] for r in rows}
    except Exception:
        return set()

@exam_bp.route("/generate", methods=["GET", "POST"])
def generate():
    con = db()
    if request.method == "GET":
        pre = {"school": school_info()["name"], "exam": "", "cls": "", "subject": "", "duration": 180}
        rows, from_scan = [], False
        sid = _int(request.args.get("scan"))
        if sid:
            s = con.execute("SELECT * FROM scans WHERE id=?", (sid,)).fetchone()
            if s:
                pre["cls"], pre["subject"] = s["class_level"], s["subject"]
                rows = json.loads(s["pattern_json"] or "[]")
                from_scan = bool(rows)
        while len(rows) < 6:
            rows.append({"name": "", "type": "", "count": "", "marks": ""})
        subjects = [r["subject"] for r in con.execute("SELECT DISTINCT subject FROM questions ORDER BY subject")]
        con.close()
        return page("Naya paper", GEN_T, pre=pre, rows=rows, subjects=subjects,
                    qtypes=QTYPES, from_scan=from_scan, lock_school=bool(_locked_school()))

    f = request.form
    cls, subject = _int(f.get("class_level")), (f.get("subject") or "").strip()
    chapter = (f.get("chapter") or "").strip()
    specs = []
    for i in range(_int(f.get("n"))):
        qtype, cnt = f.get("type_%d" % i), _int(f.get("count_%d" % i))
        if qtype and cnt > 0:
            specs.append({"name": (f.get("sec_%d" % i) or "A").strip() or "A", "type": qtype,
                          "count": cnt, "marks": _int(f.get("marks_%d" % i), 1)})
    if not specs or not subject or not (1 <= cls <= 12):
        con.close()
        return redirect("%s/generate?err=1&msg=%s" % (exam_bp.url_prefix, urllib.parse.quote(
            "Class, Subject aur kam se kam ek section (type + kitne question) bharein.")))
    _cm = _class_block_msg(cls)
    if _cm:
        con.close()
        return redirect("%s/generate?err=1&msg=%s" % (exam_bp.url_prefix, urllib.parse.quote(_cm)))
    _lim = _papers_limit_msg()
    if _lim:
        con.close()
        return redirect("%s/generate?err=1&msg=%s" % (exam_bp.url_prefix, urllib.parse.quote(_lim)))
    pid = con.execute("""INSERT INTO papers(school_name,class_level,subject,exam_name,duration_minutes,status,
                         school_logo,school_code,academic_year,created_at)
                         VALUES(?,?,?,?,?,?,?,?,?,?)""",
                      ((school_info()["name"] if _locked_school() else (f.get("school_name") or school_info()["name"])).strip(), cls, subject,
                       (f.get("exam_name") or "").strip() or "Exam", _int(f.get("duration"), 180),
                       "draft", school_info()["logo"], school_info()["code"], school_info()["year"], _now())).lastrowid
    other_draft_qids = _used_in_other_drafts(con, pid, cls, subject)
    used, order, warns = set(), 0, []
    for sp in specs:
        got = _pick(con, cls, subject, chapter, sp["type"], sp["marks"], sp["count"], used, prefer_not=other_draft_qids)
        for q in got:
            used.add(q["id"])
            order += 1
            con.execute("""INSERT INTO paper_questions(paper_id,question_id,section,qtype,marks,sort_order)
                           VALUES(?,?,?,?,?,?)""", (pid, q["id"], sp["name"], sp["type"], sp["marks"], order))
        if len(got) < sp["count"]:
            warns.append("Section %s (%s): %d chahiye, bank mein %d mile." %
                         (sp["name"], sp["type"], sp["count"], len(got)))
    con.commit()
    con.close()
    msg = "Paper ka draft ban gaya. Har question check karein, phir Approve karein."
    if warns:
        msg = "Kuch sections poore nahi bhare:\n" + "\n".join(warns) + "\nAur papers scan karein ya bank mein question jodein."
    return redirect("%s/paper/%d?msg=%s" % (exam_bp.url_prefix, pid, urllib.parse.quote(msg)))


# --------------------------------------------------------------------------
# ROUTES: Paper Review / Approve / Print
# --------------------------------------------------------------------------
def _load_paper(con, pid):
    p = con.execute("SELECT * FROM papers WHERE id=?", (pid,)).fetchone()
    if not p:
        con.close()
        abort(404)
    rows = con.execute("""SELECT pq.id pqid, pq.section, pq.qtype, pq.marks,
                          COALESCE(pq.text_override, q.text) AS text, q.answer
                          FROM paper_questions pq JOIN questions q ON q.id=pq.question_id
                          WHERE pq.paper_id=? ORDER BY pq.sort_order, pq.id""", (pid,)).fetchall()
    sections, order, n, total = {}, [], 0, 0
    for r in rows:
        n += 1
        total += r["marks"] or 0
        if r["section"] not in sections:
            sections[r["section"]] = []
            order.append(r["section"])
        sections[r["section"]].append({"pqid": r["pqid"], "num": n, "text": r["text"],
                                       "marks": r["marks"], "answer": r["answer"],
                                       "label": QTYPE_LABEL.get(r["qtype"], r["qtype"] or "")})
    return dict(p), [(s, sections[s]) for s in order], total


def _back(pid, msg=None, err=False):
    url = "%s/paper/%d" % (exam_bp.url_prefix, pid)
    if msg:
        url += "?%smsg=%s" % ("err=1&" if err else "", urllib.parse.quote(msg))
    return redirect(url)


@exam_bp.route("/paper/<int:pid>")
def paper_view(pid):
    con = db()
    p, sections, total = _load_paper(con, pid)
    con.close()
    return page("Paper", PAPER_T, p=p, sections=sections, total=total)


# --------------------------------------------------------------------------
# EDIT + TRANSLATE (print page editable)
# --------------------------------------------------------------------------
@exam_bp.route("/api/translate", methods=["POST"])
def api_translate():
    """Text ko Hindi/English me translate karo (Gemini se)."""
    import urllib.request as _req
    import urllib.error as _err
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    target = data.get("target", "hi")
    if not text:
        return jsonify({"error": "Text khali hai"}), 400
    if len(text) > 3000:
        return jsonify({"error": "Text bahut lamba hai (max 3000)"}), 400
    try:
        _ai_check()
    except RuntimeError as _e:
        return jsonify({"error": str(_e)}), 402
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return jsonify({"error": "GEMINI_API_KEY set nahi hai"}), 500
    model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    lang_name = {"hi": "Hindi in Devanagari script", "en": "English"}.get(target, target)
    prompt = ("Translate the following text to %s. Keep meaning exact. "
              "Only output translation, no explanation:\n\n%s") % (lang_name, text)
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 2000}}
    url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
           % (model, key))
    r = _req.Request(url, data=json.dumps(body).encode("utf-8"),
                     headers={"content-type": "application/json"}, method="POST")
    try:
        with _req.urlopen(r, timeout=60) as resp:
            j = json.loads(resp.read().decode("utf-8"))
    except _err.HTTPError as e:
        if e.code == 503:
            return jsonify({"error": "AI abhi busy hai. 2 min baad try karein."}), 503
        return jsonify({"error": "Translate error %s" % e.code}), 502
    except _err.URLError:
        return jsonify({"error": "Internet issue"}), 502
    try:
        translated = j["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError):
        return jsonify({"error": "AI ka jawab samajh nahi aaya"}), 500
    return jsonify({"translated": translated})


@exam_bp.route("/paper/<int:pid>/save-edits", methods=["POST"])
def paper_save_edits(pid):
    """Edited question texts ko database me save karo."""
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []
    con = db()
    saved = 0
    for it in items:
        pqid = _int(it.get("pqid"))
        text = (it.get("text") or "").strip()
        if not pqid or not text:
            continue
        row = con.execute(
            "SELECT question_id FROM paper_questions WHERE id=? AND paper_id=?",
            (pqid, pid)).fetchone()
        if not row:
            continue
        con.execute("UPDATE paper_questions SET text_override=? WHERE id=?", (text, pqid))
        saved += 1
    con.commit()
    con.close()
    return jsonify({"saved": saved})



@exam_bp.route("/paper/<int:pid>/remove/<int:pqid>", methods=["POST"])
def paper_remove(pid, pqid):
    con = db()
    p = con.execute("SELECT status FROM papers WHERE id=?", (pid,)).fetchone()
    if not p or p["status"] == "approved":
        con.close()
        abort(400)
    con.execute("DELETE FROM paper_questions WHERE id=? AND paper_id=?", (pqid, pid))
    con.commit()
    con.close()
    return _back(pid)


@exam_bp.route("/paper/<int:pid>/replace/<int:pqid>", methods=["POST"])
def paper_replace(pid, pqid):
    con = db()
    p = con.execute("SELECT * FROM papers WHERE id=?", (pid,)).fetchone()
    pq = con.execute("SELECT * FROM paper_questions WHERE id=? AND paper_id=?", (pqid, pid)).fetchone()
    if not p or not pq or p["status"] == "approved":
        con.close()
        abort(400)
    used = {r["question_id"] for r in con.execute(
        "SELECT question_id FROM paper_questions WHERE paper_id=?", (pid,))}
    got = _pick(con, p["class_level"], p["subject"], "", pq["qtype"], pq["marks"], 1, used)
    if not got:
        con.close()
        return _back(pid, "Is type ka koi aur question bank mein nahi hai.", err=True)
    con.execute("UPDATE paper_questions SET question_id=? WHERE id=?", (got[0]["id"], pqid))
    con.commit()
    con.close()
    return _back(pid)


@exam_bp.route("/paper/<int:pid>/approve", methods=["POST"])
def paper_approve(pid):
    con = db()
    p = con.execute("SELECT status FROM papers WHERE id=?", (pid,)).fetchone()
    if not p:
        con.close()
        abort(404)
    if p["status"] != "approved":
        n = con.execute("SELECT COUNT(*) c FROM paper_questions WHERE paper_id=?", (pid,)).fetchone()["c"]
        if n == 0:
            con.close()
            return _back(pid, "Khali paper approve nahi ho sakta.", err=True)
        con.execute("UPDATE papers SET status='approved', approved_at=? WHERE id=?", (_now(), pid))
        con.execute("""UPDATE questions SET times_used=times_used+1, last_used_at=?
                       WHERE id IN (SELECT question_id FROM paper_questions WHERE paper_id=?)""", (_now(), pid))
        con.commit()
    con.close()
    return _back(pid, "Paper approve ho gaya. Ab print kar sakte hain.")


@exam_bp.route("/paper/<int:pid>/print")
def paper_print(pid):
    con = db()
    p, sections, total = _load_paper(con, pid)
    con.close()
    _ln = _locked_school()
    if _ln:
        p["school_name"] = _ln
    if p["status"] != "approved":
        return _back(pid, "Print se pehle paper approve karein.", err=True)
    return render_template_string(
        PRINT_T, p=p, sections=sections, total=total,
        key=bool(request.args.get("key")),
        school_address=school_info()["address"],
        school_motto=school_info()["motto"],
        watermark=_plan_flags().get("watermark", False),
    )


@exam_bp.route("/paper/<int:pid>/delete", methods=["POST"])
def paper_delete(pid):
    con = db()
    con.execute("DELETE FROM paper_questions WHERE paper_id=?", (pid,))
    con.execute("DELETE FROM papers WHERE id=?", (pid,))
    con.commit()
    con.close()
    return redirect("%s/?msg=%s" % (exam_bp.url_prefix, urllib.parse.quote("Paper hata diya.")))

# --------------------------------------------------------------------------
# MANUAL PASTE MODE (Bina API key ke)
# --------------------------------------------------------------------------
MANUAL_T = """
<h2>Manual Text se Paper</h2>
<p class="muted">Gemini/ChatGPT se photo ka text nikal kar yahan paste karein.</p>
<form method="post">
  <textarea name="pasted_text" rows="15" style="width:100%;padding:10px;font-family:monospace"
    placeholder="1. What is 2+2?&#10;(A) 3&#10;(B) 4&#10;(C) 5&#10;(D) 6&#10;Ans: (B) 4&#10;&#10;2. Define photosynthesis."></textarea>
  <p><button type="submit">Parse karo aur Review karo</button></p>
</form>
<p><a href="{{ url_for('exam_paper.scan') }}">Wapas Photo Scan par jayein</a></p>
"""


def _parse_manual_text(text):
    """Paste kiye gaye text ko questions me todta hai."""
    parts = re.split(r'\n\s*(?:Q\.?\s*)?(\d+)[\.\)]\s*', '\n' + text.strip())
    rows = []
    for i in range(1, len(parts), 2):
        if i + 1 >= len(parts):
            break
        num = parts[i]
        body = parts[i + 1].strip()
        if not body:
            continue
        options = re.findall(r'\(([A-D])\)\s*([^\n]+)', body)
        question_text = re.split(r'\([A-D]\)', body)[0].strip()
        ans_match = re.search(r'(?:Ans|Answer)\s*[:\-]\s*([^\n]+)', body, re.IGNORECASE)
        answer = ans_match.group(1).strip() if ans_match else ""
        qtype = "MCQ" if options else "Short"
        marks = 1 if options else 2
        if options:
            opts_text = "\n".join("(%s) %s" % (o[0], o[1]) for o in options)
            question_text = question_text + "\n" + opts_text
        rows.append({
            "num": int(num), "text": question_text, "marks": marks,
            "type": qtype, "answer": answer, "section": "A"
        })
    return rows


@exam_bp.route("/scan/manual", methods=["GET", "POST"])
def scan_manual():
    if request.method == "GET":
        return page("Manual Scan", MANUAL_T, mock_mode=ALLOW_MOCK)
    raw_text = (request.form.get("pasted_text") or "").strip()
    if not raw_text:
        return page("Manual Scan", MANUAL_T, msg="Pehle text paste karein.", err=True, mock_mode=ALLOW_MOCK)
    rows = _parse_manual_text(raw_text)
    if not rows:
        return page("Manual Scan", MANUAL_T, msg="Text me question nahi mila. Format check karein.", err=True, mock_mode=ALLOW_MOCK)
    meta = {"cls": "", "subject": "", "total": sum(r["marks"] for r in rows)}
    return page("Review", REVIEW_T, rows=rows, meta=meta, qtypes=QTYPES)
