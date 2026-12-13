# -*- coding: utf-8 -*-
"""
paper_admin.py - School ki jaankari + Backup / Restore (sirf Admin)
====================================================================
  /school  : school ka naam, pata, motto, code, session, logo. Save karte hi naye papers mein aa jata hai.
  /backup  : ek click mein poora backup (zip) download, zip se restore, roz ka apne aap backup (14 din),
             aur chahein to pendrive / doosre folder mein bhi copy.
Purani papers ka naam nahi badalta (wo jis din bane the usi naam ke saath rehte hain).
"""
import io
import json
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, date

from flask import Blueprint, abort, redirect, request, send_file
from urllib.parse import quote

import exam_paper as ep
import paper_auth as pa

admin_bp = Blueprint("paper_admin", __name__)
KEEP_DAYS = 14
_state = {"day": ""}


def _home():
    return os.environ.get("EXAMPAPER_HOME") or ep._base_dir()


def _backup_dir():
    d = os.path.join(_home(), "backups")
    os.makedirs(d, exist_ok=True)
    return d


def _clean(s, n=200):
    return re.sub(r"[\x00-\x1f\x7f]", " ", (s or "")).strip()[:n]


def _to(path, msg, err=False):
    return redirect("%s?%smsg=%s" % (path, "err=1&" if err else "", quote(msg)))


# --------------------------------------------------------------------------
# School jaankari
# --------------------------------------------------------------------------
SCHOOL_T = """
<h1>School ki jaankari</h1>
<form method="post" enctype="multipart/form-data" class="card">
<input type="hidden" name="csrf" value="{{ csrf }}">
<p class="muted">Ye jaankari har naye paper ke upar chhapti hai. Purane papers mein badlav nahi hota.</p>
<div class="row">
<div style="flex:2 1 300px"><label>School ka naam *</label><input name="name" value="{{ v.name }}" required {{ 'readonly' if lock_name else '' }}></div>
<div><label>School code (optional)</label><input name="code" value="{{ v.code }}"></div>
</div>
<div class="row">
<div><label>Pata (shehar, rajya)</label><input name="address" value="{{ v.address }}"></div>
<div><label>Session</label><input name="year" value="{{ v.year }}" placeholder="2026-27" pattern="\\d{4}-\\d{2}"></div>
</div>
<label>Motto / shlok (optional)</label><input name="motto" value="{{ v.motto }}">
<label>School ka logo (PNG ya JPG, chaukor ho to behtar)</label>
<div style="display:flex;gap:14px;align-items:center">
{% if has_logo %}<img src="{{ logo_url }}?t={{ ts }}" alt="logo" style="width:70px;height:70px;object-fit:contain;border:1px solid #d9d6cc;border-radius:6px;background:#fff">{% endif %}
<input type="file" name="logo" accept="image/png,image/jpeg">
</div>
<p><button type="submit">Save karein</button></p>
</form>
"""


def _online():
    return os.environ.get("EXAMPAPER_ONLINE", "0") == "1"


def _school_values():
    si = ep.school_info()
    return {"name": si["name"], "code": si["code"], "address": si["address"],
            "motto": si["motto"], "year": si["year"]}


def _logo_path():
    if _online():
        import account_db
        return account_db.logo_path()
    return os.path.join(ep._base_dir(), "static", "papers", "school_logo.png")


@admin_bp.before_request
def _online_gate():
    """ONLINE mode me sirf /school (sirf admin) aur /acct-logo; backup/restore band."""
    if not _online():
        return None
    if request.path == "/acct-logo":
        return None
    if request.path == "/school":
        u = pa.current_user()
        if not u or u["role"] != "admin":
            abort(403)
        return None
    abort(404)


@admin_bp.route("/acct-logo")
def acct_logo():
    if not _online():
        abort(404)
    import account_db
    p = account_db.logo_path()
    if not os.path.exists(p):
        abort(404)
    return send_file(p, mimetype="image/png", max_age=0)


def _save_logo(fs):
    raw = fs.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Logo 2 MB se chhota rakhein.")
    os.makedirs(os.path.dirname(_logo_path()), exist_ok=True)
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        im = im.convert("RGBA")
        im.thumbnail((600, 600))
        im.save(_logo_path(), "PNG")
    except ImportError:
        if not raw.startswith(b"\x89PNG"):
            raise ValueError("Sirf PNG logo chalega (Pillow install nahi hai).")
        with open(_logo_path(), "wb") as fh:
            fh.write(raw)
    except Exception:                                # noqa: BLE001
        raise ValueError("Ye logo file padhi nahi ja saki. PNG ya JPG chunein.")


@admin_bp.route("/school", methods=["GET", "POST"])
def school():
    if request.method == "POST":
        if not pa._csrf_ok():
            abort(400)
        f = request.form
        name = getattr(ep, "_locked_school", lambda: None)() or _clean(f.get("name"), 120)
        year = _clean(f.get("year"), 9)
        if not name:
            return _to("/school", "School ka naam zaroori hai.", True)
        if year and not re.match(r"^\d{4}-\d{2}$", year):
            return _to("/school", "Session aisa likhein: 2026-27", True)
        vals = {"EXAMPAPER_SCHOOL_NAME": name, "EXAMPAPER_SCHOOL_CODE": _clean(f.get("code"), 40),
                "EXAMPAPER_SCHOOL_ADDRESS": _clean(f.get("address"), 160),
                "EXAMPAPER_SCHOOL_MOTTO": _clean(f.get("motto"), 160),
                "EXAMPAPER_ACADEMIC_YEAR": year or ep.DEFAULT_ACADEMIC_YEAR}
        logo = request.files.get("logo")
        if logo and logo.filename:
            try:
                _save_logo(logo)
            except ValueError as e:
                return _to("/school", str(e), True)
        if _online():
            import account_db
            account_db.save_school({"name": vals["EXAMPAPER_SCHOOL_NAME"], "code": vals["EXAMPAPER_SCHOOL_CODE"],
                                    "address": vals["EXAMPAPER_SCHOOL_ADDRESS"], "motto": vals["EXAMPAPER_SCHOOL_MOTTO"],
                                    "year": vals["EXAMPAPER_ACADEMIC_YEAR"]})
            return _to("/school", "School ki jaankari save ho gayi.")
        try:
            pa._write_env({k: v for k, v in vals.items()})
        except OSError:
            return _to("/school", "Settings save nahi ho payi (permission).", True)
        ep.DEFAULT_SCHOOL_NAME = vals["EXAMPAPER_SCHOOL_NAME"]
        ep.DEFAULT_SCHOOL_CODE = vals["EXAMPAPER_SCHOOL_CODE"]
        ep.DEFAULT_SCHOOL_ADDRESS = vals["EXAMPAPER_SCHOOL_ADDRESS"]
        ep.DEFAULT_SCHOOL_MOTTO = vals["EXAMPAPER_SCHOOL_MOTTO"]
        ep.DEFAULT_ACADEMIC_YEAR = vals["EXAMPAPER_ACADEMIC_YEAR"]
        env = pa._read_env()
        nxt = "Ab Settings mein AI key daalein." if not env.get("GEMINI_API_KEY") else "Ho gaya."
        return _to("/school", "School ki jaankari save ho gayi. " + nxt)
    return ep.page("School", SCHOOL_T, lock_name=bool(getattr(ep, "_locked_school", lambda: None)()), csrf=pa._csrf(), v=_school_values(), has_logo=os.path.exists(_logo_path()), logo_url=("/acct-logo" if _online() else "/static/papers/school_logo.png"),
                   ts=int(os.path.getmtime(_logo_path())) if os.path.exists(_logo_path()) else 0)


# --------------------------------------------------------------------------
# Backup / Restore
# --------------------------------------------------------------------------
def _snapshot(src, dst):
    s, d = sqlite3.connect(src), sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
        s.close()


def _db_files():
    return [("exam_paper.db", ep.DB_PATH), ("exam_users.db", pa.users_db_path())]


def make_backup_zip(target):
    """target = file path ya BytesIO. Poore data ka zip."""
    tmp = tempfile.mkdtemp()
    try:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, path in _db_files():
                if os.path.exists(path):
                    t = os.path.join(tmp, name)
                    _snapshot(path, t)
                    zf.write(t, name)
            if os.path.exists(_logo_path()):
                zf.write(_logo_path(), "school_logo.png")
            zf.writestr("meta.json", json.dumps({"app": "ExamPaperPro", "date": datetime.now().isoformat(timespec="seconds"),
                                                  "school": ep.DEFAULT_SCHOOL_NAME}, ensure_ascii=False))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _valid_paper_db(path):
    try:
        c = sqlite3.connect(path)
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        ok = {"papers", "questions", "paper_questions"} <= names and c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        c.close()
        return ok
    except sqlite3.Error:
        return False


def auto_backup(force=False):
    """Roz ek baar (ya force par): backups/ mein DB ki copy, 14 din rakhta hai. Pendrive folder set ho to wahan bhi."""
    today = date.today().strftime("%Y%m%d")
    if _state["day"] == today and not force:
        return
    _state["day"] = today
    try:
        d = _backup_dir()
        made = []
        for name, path in _db_files():
            if os.path.exists(path):
                out = os.path.join(d, "%s_%s.db" % (name[:-3], today))
                if not os.path.exists(out) or force:
                    _snapshot(path, out)
                    made.append(out)
        for prefix in ("exam_paper_", "exam_users_"):
            olds = sorted(f for f in os.listdir(d) if f.startswith(prefix) and f.endswith(".db"))
            for f in olds[:-KEEP_DAYS]:
                os.remove(os.path.join(d, f))
        ext = pa._read_env().get("EXAMPAPER_BACKUP_DIR", "")
        if ext and os.path.isdir(ext):
            for out in made:
                shutil.copy2(out, os.path.join(ext, os.path.basename(out)))
    except Exception:                                # noqa: BLE001
        pass


def _daily():
    if _state["day"] != date.today().strftime("%Y%m%d"):
        auto_backup()
    return None


BACKUP_T = """
<h1>Backup aur Restore</h1>
<div class="card">
<h2 style="margin-top:0">Abhi backup lein</h2>
<p class="muted">Is zip mein saare papers, question bank, users aur logo aate hain. AI key ya license isme nahi hota.
Isse pendrive ya WhatsApp / Drive mein rakh lein.</p>
<form method="post" action="/backup/download"><input type="hidden" name="csrf" value="{{ csrf }}"><button type="submit">Backup download karein</button></form>
</div>
<div class="card">
<h2 style="margin-top:0">Roz ka apne aap backup</h2>
<p class="muted">App har din ek copy {{ keep }} din tak rakhti hai: <code>{{ folder }}</code></p>
<form method="post" action="/backup/folder" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end">
<input type="hidden" name="csrf" value="{{ csrf }}">
<div style="flex:1 1 280px"><label>Pendrive / doosra folder (optional), jaise E:\\ExamBackup</label>
<input name="folder" value="{{ ext }}"></div><button type="submit">Save</button></form>
{% if files %}<p class="muted" style="margin-top:10px">Ab tak ke backup: {{ files|join(', ') }}</p>{% endif %}
</div>
<div class="card">
<h2 style="margin-top:0">Backup se wapas laayein (Restore)</h2>
<p class="muted">Ye abhi ke saare papers ki jagah backup wale papers rakh deta hai. Restore se pehle abhi ka data apne aap
alag save ho jata hai (<code>backups\\before_restore_...zip</code>).</p>
<form method="post" action="/backup/restore" enctype="multipart/form-data" onsubmit="return confirm('Abhi ka data backup wale data se badal jayega. Aage badhein?')">
<input type="hidden" name="csrf" value="{{ csrf }}">
<input type="file" name="file" accept=".zip" required>
<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="users" style="width:auto"> Users (login) bhi wapas laayein</label>
<p><button type="submit" class="danger">Restore karein</button></p></form>
</div>
"""


@admin_bp.route("/backup")
def backup_page():
    d = _backup_dir()
    files = sorted(f for f in os.listdir(d) if f.startswith("exam_paper_") and f.endswith(".db"))[-7:]
    return ep.page("Backup", BACKUP_T, csrf=pa._csrf(), keep=KEEP_DAYS, folder=d, files=files,
                   ext=pa._read_env().get("EXAMPAPER_BACKUP_DIR", ""))


@admin_bp.route("/backup/download", methods=["POST"])
def backup_download():
    if not pa._csrf_ok():
        abort(400)
    buf = io.BytesIO()
    make_backup_zip(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, mimetype="application/zip",
                     download_name="ExamPaper_backup_%s.zip" % datetime.now().strftime("%Y%m%d_%H%M"))


@admin_bp.route("/backup/folder", methods=["POST"])
def backup_folder():
    if not pa._csrf_ok():
        abort(400)
    folder = _clean(request.form.get("folder"), 240)
    if folder:
        try:
            os.makedirs(folder, exist_ok=True)
            probe = os.path.join(folder, ".probe")
            with open(probe, "w") as fh:
                fh.write("ok")
            os.remove(probe)
        except OSError:
            return _to("/backup", "Ye folder nahi mila ya usme likh nahi sakte.", True)
    pa._write_env({"EXAMPAPER_BACKUP_DIR": folder})
    auto_backup(force=True)
    return _to("/backup", "Folder save ho gaya aur abhi ka backup wahan rakh diya." if folder else "Folder hata diya.")


@admin_bp.route("/backup/restore", methods=["POST"])
def backup_restore():
    if not pa._csrf_ok():
        abort(400)
    fs = request.files.get("file")
    if not fs or not fs.filename:
        return _to("/backup", "Backup zip chunein.", True)
    tmp = tempfile.mkdtemp()
    try:
        zpath = os.path.join(tmp, "up.zip")
        fs.save(zpath)
        try:
            zf = zipfile.ZipFile(zpath)
            names = zf.namelist()
        except zipfile.BadZipFile:
            return _to("/backup", "Ye zip file sahi nahi hai.", True)
        if "exam_paper.db" not in names:
            return _to("/backup", "Is zip mein exam_paper.db nahi hai. Ye Exam Paper ka backup nahi lagta.", True)
        if sum(i.file_size for i in zf.infolist()) > 1500 * 1024 * 1024:
            return _to("/backup", "Zip bahut bada hai.", True)
        zf.extract("exam_paper.db", tmp)
        if not _valid_paper_db(os.path.join(tmp, "exam_paper.db")):
            return _to("/backup", "Is backup ki database kharab hai ya adhoori hai. Kuch badla nahi gaya.", True)
        users_ok = bool(request.form.get("users")) and "exam_users.db" in names
        if users_ok:
            zf.extract("exam_users.db", tmp)
        safety = os.path.join(_backup_dir(), "before_restore_%s.zip" % datetime.now().strftime("%Y%m%d_%H%M%S"))
        make_backup_zip(safety)
        _snapshot(os.path.join(tmp, "exam_paper.db"), ep.DB_PATH)
        if users_ok:
            _snapshot(os.path.join(tmp, "exam_users.db"), pa.users_db_path())
        if "school_logo.png" in names:
            zf.extract("school_logo.png", tmp)
            os.makedirs(os.path.dirname(_logo_path()), exist_ok=True)
            shutil.copy2(os.path.join(tmp, "school_logo.png"), _logo_path())
        ep.init_exam_db()                              # purane backup mein nayi columns ho to jod deta hai
        zf.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return _to("/backup", "Restore ho gaya. Pehle ka data backups folder mein bacha hai.")


def install_admin(app):
    app.register_blueprint(admin_bp)     # ONLINE mode me _online_gate sirf /school aur /acct-logo chalne deta hai
    if _online():
        return                           # online me roz ka auto-backup / backup folder nahi (saare accounts ka data aata)
    app.before_request(_daily)
    auto_backup()
