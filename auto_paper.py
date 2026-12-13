# -*- coding: utf-8 -*-
"""
Auto mode: phone camera se photo -> AI -> question bank mein save -> draft paper ban kar khul jaye.
exam_paper.py ko chheda nahi gaya; uske functions import karke use kiye gaye hain.
"""
import base64
import json
import os
import urllib.error
import urllib.request

from flask import Blueprint, redirect, request

import exam_paper as ep

auto_bp = Blueprint("auto_paper", __name__, url_prefix="/auto")

NEW_PROMPT = """Ye ek school paper ya textbook page ki photo(s) hai (Hindi/English/mixed).
Photo se class, subject, chapter aur paper ka pattern (sections, question types, marks) samjho.
Phir usi class, subject aur usi syllabus/chapter par bilkul NAYE original questions banao.
Photo ke questions copy mat karo. Har question ka sahi answer bhi likho, aur calculation dobara jaanch lo.
Hindi ko Devanagari mein rakho. MCQ ke options question text ke andar naye line par (A) (B) (C) (D) ke saath do.
Agar photo mein pattern nahi dikhta to ye rakho: Section A MCQ 5 x 1, Section B Fill 3 x 1, Section C Short 4 x 3, Section D Long 2 x 4.

Sirf valid JSON lautao, koi explanation ya markdown nahi:
{"class": <int ya null>, "subject": "<subject ya khali>", "total_marks": <int ya null>,
 "sections": [{"name": "A", "questions": [
   {"no": 1, "text": "<question>", "marks": <int>, "type": "MCQ|Fill|True/False|Short|Long", "answer": "<sahi answer>"}]}]}"""


def _gemini_new(images):
    """PATCH_ISSUE8: Gemini se NAYA paper (jab ANTHROPIC key/proxy na ho)."""
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise RuntimeError("AI setup baaki hai: GEMINI_API_KEY ya ANTHROPIC_API_KEY set karein.")
    models = []
    for m in (os.environ.get("GEMINI_MODEL", ""), "gemini-3.8-flash", "gemini-2.5-flash"):
        if m and m not in models:
            models.append(m)
    parts = [{"inline_data": {"mime_type": mime, "data": base64.b64encode(raw).decode()}}
             for raw, mime in images]
    parts.append({"text": NEW_PROMPT})
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"maxOutputTokens": 8192, "temperature": 0.7,
                                 "responseMimeType": "application/json"}}
    last = None
    for model in models:
        url = ("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s"
               % (model, key))
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                     headers={"content-type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=170) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e.code
            continue
        except urllib.error.URLError:
            raise RuntimeError("Internet nahi chal raha. Is feature ke liye internet zaroori hai.")
        cands = data.get("candidates") or []
        text = ""
        if cands:
            text = "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts", []))
        if text.strip():
            return ep._parse_json(text)
        last = "khali jawab"
    raise RuntimeError("Gemini ne error diya (%s). Key/quota check karein ya thodi der baad try karein." % last)


def _real_ai_new(images):
    if not ep.AI_PROXY_URL and not os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("GEMINI_API_KEY"):  # PATCH_ISSUE8
        return _gemini_new(images)
    content = [{"type": "image", "source": {"type": "base64", "media_type": mime,
                "data": base64.b64encode(raw).decode()}} for raw, mime in images]
    content.append({"type": "text", "text": NEW_PROMPT})
    body = {"model": ep.AI_MODEL, "max_tokens": 8000,
            "messages": [{"role": "user", "content": content}]}
    if ep.AI_PROXY_URL:
        url = ep.AI_PROXY_URL
        headers = {"content-type": "application/json", "authorization": "Bearer " + ep.AI_PROXY_TOKEN,
                   "x-mode": "generate"}
    else:
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise RuntimeError("AI setup baaki hai: ANTHROPIC_API_KEY set karein.")
        url = "https://api.anthropic.com/v1/messages"
        headers = {"content-type": "application/json", "x-api-key": key,
                   "anthropic-version": "2023-06-01"}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=170) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError("AI server ne error diya (%s). Key/credits check karein." % e.code)
    except urllib.error.URLError:
        raise RuntimeError("Internet nahi chal raha. Is feature ke liye internet zaroori hai.")
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    return ep._parse_json(text)


AUTO_T = """
<h1>Photo se Paper</h1>
{% if mock_mode %}<div class="msg ok"><b>Demo Mode:</b> abhi Mock AI hai, photo se asli questions nahi niklenge.
Asli ke liye <code>run_phone.bat</code> se chalayein.</div>{% endif %}
<form method="post" enctype="multipart/form-data" class="card" id="f">
<label>1. Photo kheenchein (camera khulega)</label>
<input type="file" name="camera" accept="image/*" capture="environment">
<label>Ya gallery se (kai page ho to sab chunein, 6 tak)</label>
<input type="file" name="images" accept="image/*" multiple>
<label>2. Kya banana hai?</label>
<select name="mode">
<option value="new">Isi jaisa NAYA paper (AI naye question likhega)</option>
<option value="same">Isi paper ki digital copy (photo ke wahi question)</option>
</select>
<div class="row">
<div><label>Exam ka naam</label><input name="exam_name" placeholder="Unit Test / Half Yearly"></div>
<div><label>Time (minute)</label><input name="duration" type="number" value="180"></div>
</div>
<div class="row">
<div><label>Class (khali chhodein to AI padh lega)</label><input name="class_level" type="number" min="1" max="{{ maxc }}"></div>
<div><label>Subject (khali = AI padh lega)</label><input name="subject"></div>
</div>
<p><button type="submit" id="b">Paper banao</button></p>
<p class="muted" id="w" style="display:none">AI kaam kar raha hai, 20-60 second lagte hain. Page band na karein...</p>
</form>
<script>document.getElementById('f').addEventListener('submit',function(){
var b=document.getElementById('b');b.disabled=true;b.textContent='Ban raha hai...';document.getElementById('w').style.display='block';});</script>
<p><a href="{{ url_for('exam_paper.home') }}">Question Bank / purane papers</a></p>
"""


@auto_bp.route("/", methods=["GET", "POST"])
def auto():
    if request.method == "GET":
        return ep.page("Photo se Paper", AUTO_T, mock_mode=False)
    f = request.form
    mock = False

    def fail(m):
        return ep.page("Photo se Paper", AUTO_T, msg=m, err=True, mock_mode=mock)

    files = [x for x in request.files.getlist("camera") + request.files.getlist("images") if x and x.filename]
    if not files:
        return fail("Pehle photo kheenchein ya chunein.")
    if len(files) > 6:
        return fail("Ek baar mein 6 page tak.")
    mode = f.get("mode") or "new"
    _c0 = ep._int(f.get("class_level"))
    _cm0 = getattr(ep, "_class_block_msg", lambda c: "")(_c0) if _c0 else ""
    if _cm0:
        return fail(_cm0)
    try:
        ep._ai_check()
        images = [ep._prep_image(x.read(), x.mimetype) for x in files]
        if mode == "new" and ep.USE_REAL_AI:
            result = _real_ai_new(images)
        else:
            result = ep._call_ai(images)
        ep._ai_consume()
        rows = ep._flatten(result)
    except (ValueError, RuntimeError) as e:
        return fail(str(e))
    except Exception:
        return fail("Paper nahi ban paya. Saaf photo lekar dobara try karein.")
    if not rows:
        return fail("Photo se koi question nahi mila. Poora paper frame mein rakhkar saaf photo lein.")

    cls = ep._int(f.get("class_level")) or ep._int(result.get("class"))
    subject = (f.get("subject") or result.get("subject") or "").strip()
    if not (1 <= cls <= 12) or not subject:
        return fail("AI class/subject nahi pehchan paya. Upar Class aur Subject bharkar dobara bhejein.")
    _cm = getattr(ep, "_class_block_msg", lambda c: "")(cls)
    if _cm:
        return fail(_cm)
    source = "ai_new" if (mode == "new" and ep.USE_REAL_AI) else "scanned"

    _lim = ep._papers_limit_msg()
    if _lim:
        return fail(_lim)
    con = ep.db()
    existing = {}
    for r in con.execute("SELECT id,text FROM questions WHERE class_level=? AND lower(subject)=lower(?)",
                         (cls, subject)):
        existing[ep._norm(r["text"])] = r["id"]
    scan_id = con.execute("INSERT INTO scans(class_level,subject,total_marks,created_at) VALUES(?,?,?,?)",
                          (cls, subject, ep._int(result.get("total_marks")), ep._now())).lastrowid
    pid = con.execute("""INSERT INTO papers(school_name,class_level,subject,exam_name,duration_minutes,status,
                         school_logo,school_code,academic_year,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                      (ep.school_info()["name"], cls, subject,
                       (f.get("exam_name") or "").strip() or "Exam", ep._int(f.get("duration"), 180),
                       "draft", ep.school_info()["logo"], ep.school_info()["code"],
                       ep.school_info()["year"], ep._now())).lastrowid
    groups = {}
    for order, r in enumerate(rows, 1):
        key = ep._norm(r["text"])
        qid = existing.get(key)
        if not qid:
            qid = con.execute("""INSERT INTO questions(class_level,subject,chapter,qtype,marks,text,answer,
                                 source,scan_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                              (cls, subject, None, r["type"], r["marks"], r["text"], r["answer"] or None,
                               source, scan_id, ep._now())).lastrowid
            existing[key] = qid
        con.execute("""INSERT INTO paper_questions(paper_id,question_id,section,qtype,marks,sort_order)
                       VALUES(?,?,?,?,?,?)""", (pid, qid, r["section"], r["type"], r["marks"], order))
        g = (r["section"], r["type"], r["marks"])
        groups[g] = groups.get(g, 0) + 1
    pattern = [{"name": k[0], "type": k[1], "marks": k[2], "count": c} for k, c in groups.items()]
    con.execute("UPDATE scans SET pattern_json=? WHERE id=?", (json.dumps(pattern), scan_id))
    con.commit()
    con.close()
    msg = "Draft paper ban gaya (%d question). Har question aur answer check karein, phir Approve karein." % len(rows)
    if source == "ai_new":
        msg += "\nQuestion AI ne likhe hain, isliye answer (khaas kar maths) zaroor jaanch lein."
    return redirect("%s/paper/%d?msg=%s" % (ep.exam_bp.url_prefix, pid, ep.urllib.parse.quote(msg)))
