# -*- coding: utf-8 -*-
"""
paper_auth.py - ExamPaperPro ke liye Login, Users aur Settings
===============================================================
exam_paper.py / auto_paper.py ko nahi chheda gaya. Ye har page ke aage login lagata hai.

  * Pehli baar kholne par /setup: school ka Admin banta hai (password khud chunein)
  * /login, /logout
  * /users    (sirf Admin): teacher jodna, band karna, password badalna
  * /settings (sirf Admin): AI (Gemini) key paste karna aur test karna, bina file edit kiye
  * Password hash ke roop mein rakha jata hai. Galat password 5 baar par 10 minute ki rok.
  * Admin ka password bhool jayein:   python paper_auth.py reset-admin

paper_app.py mein (blueprints register hone ke baad):
    from paper_auth import install_auth
    install_auth(app)
"""
import os
import re
import secrets
import sqlite3
import sys
import time
from datetime import datetime, timedelta

from flask import Blueprint, abort, jsonify, redirect, render_template_string, request, session, g
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash

import exam_paper as ep

auth_bp = Blueprint("paper_auth", __name__)

ADMIN_ONLY = ("/users", "/settings", "/papers/ai-status")
MAX_FAILS, LOCK_SECONDS = 5, 600
_fails = {}


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------
def _home():
    return os.environ.get("EXAMPAPER_HOME") or ep._base_dir()


def _con():
    c = sqlite3.connect(os.environ.get("EXAMPAPER_USERS_DB") or os.path.join(_home(), "exam_users.db"))
    c.row_factory = sqlite3.Row
    return c


def init_users_db():
    c = _con()
    c.executescript("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL, full_name TEXT,
        pw_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'teacher',
        active INTEGER NOT NULL DEFAULT 1, created_at TEXT, last_login TEXT);""")
    # account_id: ONLINE mode me har school/teacher-group ka alag account. Purane (PC) users sab account 1 me.
    cols = {r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()}
    if "account_id" not in cols:
        c.execute("ALTER TABLE users ADD COLUMN account_id INTEGER")
    c.execute("UPDATE users SET account_id=1 WHERE account_id IS NULL")
    c.commit()
    c.close()


def user_count():
    c = _con()
    n = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
    c.close()
    return n


def _secret():
    path = os.path.join(_home(), "secret.key")
    try:
        with open(path, "r", encoding="ascii") as fh:
            s = fh.read().strip()
            if len(s) >= 32:
                return s
    except OSError:
        pass
    s = secrets.token_hex(32)
    try:
        with open(path, "w", encoding="ascii") as fh:
            fh.write(s)
    except OSError:
        pass
    return s


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def current_user():
    if hasattr(g, "_ep_user"):
        return g._ep_user
    u = None
    uid = session.get("uid")
    if uid:
        c = _con()
        u = c.execute("SELECT * FROM users WHERE id=? AND active=1", (uid,)).fetchone()
        c.close()
    g._ep_user = u
    return u


# --------------------------------------------------------------------------
# Guard, CSRF, nav
# --------------------------------------------------------------------------
def _csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def _csrf_ok():
    tok = request.form.get("csrf", "")
    return bool(tok) and secrets.compare_digest(tok, session.get("csrf", ""))


def _safe_next(n):
    return n if (n and n.startswith("/") and not n.startswith("//") and "\\" not in n) else "/"


def _guard():
    path = request.path
    if path.startswith("/static/") or path.startswith("/pwa/") or path in ("/favicon.ico", "/logout", "/manifest.webmanifest", "/sw.js", "/offline"):
        return None
    n_users = user_count()
    if path == "/signup":
        if not _online():
            abort(404)
        if n_users == 0:
            return redirect("/setup")
        return None
    if path in ("/login", "/setup"):
        if n_users == 0 and path != "/setup":
            return redirect("/setup")
        if n_users > 0 and path == "/setup":
            return redirect("/login")
        return None
    if n_users == 0:
        return redirect("/setup")
    u = current_user()
    if not u:
        if request.method == "GET" and "text/html" in request.headers.get("Accept", "text/html"):
            return redirect("/login?next=" + _urlq(request.full_path.rstrip("?")))
        return jsonify({"error": "login zaroori hai"}), 401
    if any(path == p or path.startswith(p + "/") for p in ADMIN_ONLY) and u["role"] != "admin":
        abort(403)
    return None


def _urlq(s):
    from urllib.parse import quote
    return quote(s, safe="/")


def _inject_nav(resp):
    try:
        if resp.status_code != 200 or resp.mimetype != "text/html":
            return resp
        u = current_user()
        if not u:
            return resp
        html = resp.get_data(as_text=True)
        if "</nav>" not in html or 'data-ep-auth="1"' in html:
            return resp
        from markupsafe import escape
        links = ""
        if u["role"] == "admin":
            links += ('<a href="/users">Users</a><a href="/school">School</a>' if _online() else '<a href="/users">Users</a><a href="/settings">Settings</a>')
        if _online():
            try:
                import account_db as _a
                _pl = _a.plan_info()
                if _pl["status"] != "unlimited":
                    _t = {"trial": "Trial: %s AI baaki" % _pl["ai_left"], "expired": "Trial khatam - Plan lein", "paid": "Plan chalu"}[_pl["status"]]
                    links += '<a href="/plan">%s</a>' % escape(_t)
                if _a.is_vendor(u):
                    links += '<a href="/vendor">Vendor</a>'
            except Exception:
                pass
        links += '<a data-ep-auth="1" href="/logout">Logout (%s)</a>' % escape(u["username"])
        resp.set_data(html.replace("</nav>", links + "</nav>", 1))
    except Exception:
        pass
    return resp


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------
LOGIN_BASE = """<!doctype html><html lang="hi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{{ title }}</title>
<style>
body{margin:0;background:#f7f6f2;color:#1d2433;font:16px/1.5 "Noto Sans Devanagari","Nirmala UI","Segoe UI",system-ui,sans-serif;display:flex;min-height:100vh;align-items:center;justify-content:center}
.box{background:#fff;border:1px solid #d9d6cc;border-radius:10px;padding:26px;width:min(380px,92vw)}
h1{font-size:1.25rem;margin:0 0 4px}.sub{color:#667085;font-size:.9rem;margin-bottom:14px}
label{display:block;font-size:.85rem;color:#667085;margin:10px 0 3px}
input{width:100%;box-sizing:border-box;padding:10px;border:1px solid #bdb9ad;border-radius:6px;font:inherit}
button{width:100%;margin-top:16px;background:#1b5e5a;color:#fff;border:0;border-radius:6px;padding:11px;font:inherit;font-weight:600;cursor:pointer}
.err{background:#fdecea;border:1px solid #f0b3ac;padding:8px 12px;border-radius:6px;margin-bottom:10px;font-size:.92rem}
</style></head><body><div class="box">{{ body }}</div><script>(function(){document.querySelectorAll('input[type=password]').forEach(function(i){var l=document.createElement('label');l.style.cssText='display:flex;align-items:center;gap:6px;font-size:.8rem;margin:4px 0 0;cursor:pointer';var c=document.createElement('input');c.type='checkbox';c.style.width='auto';c.style.margin='0';c.onchange=function(){i.type=c.checked?'text':'password';};l.appendChild(c);l.appendChild(document.createTextNode('Password dikhao'));i.parentNode.insertBefore(l,i.nextSibling);});})();</script></body></html>"""


def _simple(title, body_tpl, **ctx):
    body = render_template_string(body_tpl, **ctx)
    return render_template_string(LOGIN_BASE, title=title, body=Markup(body))


SETUP_T = """<h1>Exam Paper - pehli baar setup</h1>
<div class="sub">School ka Admin account banayein. Ye password yaad rakhein.</div>
{% if err %}<div class="err">{{ err }}</div>{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<label>Aapka naam</label><input name="full_name" value="{{ full_name }}">
<label>Username</label><input name="username" value="{{ username or 'admin' }}" autocomplete="username" required>
<label>Password (kam se kam 6 akshar)</label><input type="password" name="password" autocomplete="new-password" required>
<label>Password dobara</label><input type="password" name="password2" autocomplete="new-password" required>
<button type="submit">Admin banayein</button></form>"""

LOGIN_T = """<h1>Exam Paper</h1><div class="sub">Login karein</div>
{% if err %}<div class="err">{{ err }}</div>{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}"><input type="hidden" name="next" value="{{ nxt }}">
<label>Username</label><input name="username" value="{{ username }}" autocomplete="username" autofocus required>
<label>Password</label><input type="password" name="password" autocomplete="current-password" required>
<button type="submit">Login</button></form>
{% if online %}<div class="sub" style="margin-top:14px;text-align:center">Naye hain? <a href="/signup">Free trial account banayein</a></div>{% endif %}"""


@auth_bp.route("/setup", methods=["GET", "POST"])
def setup():
    ctx = {"csrf": _csrf(), "err": "", "full_name": "", "username": ""}
    if request.method == "POST":
        if not _csrf_ok():
            ctx["err"] = "Session purana ho gaya. Page dobara kholein."
        else:
            f = request.form
            uname, pw = (f.get("username") or "").strip(), f.get("password") or ""
            ctx.update(full_name=(f.get("full_name") or "").strip(), username=uname)
            if not re.match(r"^[A-Za-z0-9_.@-]{3,40}$", uname):
                ctx["err"] = "Username 3-40 akshar ka ho (English akshar, number, . _ - @)."
            elif len(pw) < 6 or (_online() and _pw_problem(pw, uname)):
                ctx["err"] = (_pw_problem(pw, uname) if _online() else "") or "Password kam se kam 6 akshar ka rakhein."
            elif pw != f.get("password2"):
                ctx["err"] = "Dono password alag hain."
            else:
                c = _con()
                c.execute("INSERT INTO users(username,full_name,pw_hash,role,created_at) VALUES(?,?,?,?,?)",
                          (uname, ctx["full_name"], generate_password_hash(pw), "admin", _now()))
                uid = c.execute("SELECT id FROM users WHERE username=?", (uname,)).fetchone()["id"]
                c.execute("UPDATE users SET account_id=? WHERE id=?", (uid, uid))
                c.commit()
                c.close()
                session.clear()
                session.permanent = True
                session["uid"] = uid
                return redirect("/settings?msg=" + _urlq("Admin ban gaya. Ab AI key daalein (Settings)."))
    return _simple("Setup", SETUP_T, **ctx)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    nxt = _safe_next(request.values.get("next", "/"))
    ctx = {"csrf": _csrf(), "err": "", "username": "", "nxt": nxt, "online": _online()}
    if request.method == "POST":
        uname, pw = (request.form.get("username") or "").strip(), request.form.get("password") or ""
        ctx["username"] = uname
        key = (_client_ip(), uname.lower())
        cnt, first = _fails.get(key, (0, 0))
        if cnt >= MAX_FAILS and time.time() - first < LOCK_SECONDS:
            ctx["err"] = "Bahut zyada galat koshish. 10 minute baad dobara try karein."
        elif not _csrf_ok():
            ctx["err"] = "Session purana ho gaya. Dobara try karein."
        else:
            c = _con()
            u = c.execute("SELECT * FROM users WHERE lower(username)=lower(?) AND active=1", (uname,)).fetchone()
            ok = bool(u) and check_password_hash(u["pw_hash"], pw)
            if ok:
                c.execute("UPDATE users SET last_login=? WHERE id=?", (_now(), u["id"]))
                c.commit()
            c.close()
            if ok:
                _fails.pop(key, None)
                _touch_account(u)
                session.clear()
                session.permanent = True
                session["uid"] = u["id"]
                return redirect(nxt)
            if cnt == 0 or time.time() - first >= LOCK_SECONDS:
                _fails[key] = (1, time.time())
            else:
                _fails[key] = (cnt + 1, first)
            ctx["err"] = "Username ya password galat hai."
    return _simple("Login", LOGIN_T, **ctx)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


USERS_T = """
<h1>Users</h1>
<div class="card" style="overflow-x:auto"><table>
<tr><th>Username</th><th>Naam</th><th>Role</th><th>Status</th><th>Aakhri login</th><th></th></tr>
{% for u in users %}<tr>
<td>{{ u.username }}</td><td>{{ u.full_name or '' }}</td><td>{{ 'Admin' if u.role=='admin' else 'Teacher' }}</td>
<td>{{ 'Chalu' if u.active else 'Band' }}</td><td>{{ u.last_login or '-' }}</td>
<td class="actions">
<form method="post" action="/users/{{ u.id }}/toggle"><input type="hidden" name="csrf" value="{{ csrf }}">
<button class="danger small" {{ 'disabled' if u.id==me else '' }}>{{ 'Band karein' if u.active else 'Chalu karein' }}</button></form>
<form method="post" action="/users/{{ u.id }}/password" style="display:flex;gap:6px"><input type="hidden" name="csrf" value="{{ csrf }}">
<input type="password" name="password" placeholder="naya password" style="width:150px"><button class="small">Badlein</button></form>
</td></tr>{% endfor %}</table></div>
<h2>Naya teacher jodein</h2>
<form method="post" action="/users/add" class="card"><input type="hidden" name="csrf" value="{{ csrf }}"><div class="row">
<div><label>Naam</label><input name="full_name"></div>
<div><label>Username</label><input name="username" required></div>
<div><label>Password (6+ akshar)</label><input type="password" name="password" required></div>
<div><label>Role</label><select name="role"><option value="teacher">Teacher</option><option value="admin">Admin</option></select></div>
</div><p><button type="submit">Jodein</button></p></form>
"""


def _admin_only():
    u = current_user()
    if not u or u["role"] != "admin":
        abort(403)
    return u


def _acct(u):
    """User ka account_id (purane rows me 1)."""
    try:
        return int(u["account_id"] or 1)
    except (KeyError, IndexError, TypeError, ValueError):
        return 1


def _online():
    return os.environ.get("EXAMPAPER_ONLINE", "0") == "1"


def _to(path, msg, err=False):
    return redirect("%s?%smsg=%s" % (path, "err=1&" if err else "", _urlq(msg)))


@auth_bp.route("/users")
def users():
    me = _admin_only()
    c = _con()
    rows = c.execute("SELECT * FROM users WHERE account_id=? ORDER BY id", (_acct(me),)).fetchall()
    c.close()
    return ep.page("Users", USERS_T, users=rows, csrf=_csrf(), me=me["id"])


@auth_bp.route("/users/add", methods=["POST"])
def users_add():
    me = _admin_only()
    if not _csrf_ok():
        abort(400)
    f = request.form
    uname, pw = (f.get("username") or "").strip(), f.get("password") or ""
    role = "admin" if f.get("role") == "admin" else "teacher"
    if not re.match(r"^[A-Za-z0-9_.@-]{3,40}$", uname):
        return _to("/users", "Username 3-40 akshar ka ho (English akshar, number, . _ - @).", True)
    if len(pw) < 6:
        return _to("/users", "Password kam se kam 6 akshar ka rakhein.", True)
    c = _con()
    try:
        c.execute("INSERT INTO users(username,full_name,pw_hash,role,created_at,account_id) VALUES(?,?,?,?,?,?)",
                  (uname, (f.get("full_name") or "").strip(), generate_password_hash(pw), role, _now(), _acct(me)))
        c.commit()
    except sqlite3.IntegrityError:
        c.close()
        return _to("/users", "Ye username pehle se hai.", True)
    c.close()
    return _to("/users", "User jud gaya.")


@auth_bp.route("/users/<int:uid>/toggle", methods=["POST"])
def users_toggle(uid):
    me = _admin_only()
    if not _csrf_ok():
        abort(400)
    if uid == me["id"]:
        return _to("/users", "Apna account band nahi kar sakte.", True)
    c = _con()
    cur = c.execute("UPDATE users SET active = 1 - active WHERE id=? AND account_id=?", (uid, _acct(me)))
    c.commit()
    c.close()
    if cur.rowcount == 0:
        abort(404)
    return _to("/users", "Status badal gaya.")


@auth_bp.route("/users/<int:uid>/password", methods=["POST"])
def users_password(uid):
    me = _admin_only()
    if not _csrf_ok():
        abort(400)
    pw = request.form.get("password") or ""
    if len(pw) < 6:
        return _to("/users", "Password kam se kam 6 akshar ka rakhein.", True)
    c = _con()
    cur = c.execute("UPDATE users SET pw_hash=? WHERE id=? AND account_id=?", (generate_password_hash(pw), uid, _acct(me)))
    c.commit()
    c.close()
    if cur.rowcount == 0:
        abort(404)
    return _to("/users", "Password badal gaya.")


# ---------- Settings (AI key) ----------
def _env_path():
    return os.path.join(_home(), "exampaper.env")


def _read_env():
    out = {}
    try:
        with open(_env_path(), encoding="utf-8-sig") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def _write_env(updates):
    path = _env_path()
    try:
        with open(path, encoding="utf-8-sig") as fh:
            lines = fh.read().splitlines()
        try:
            with open(path + ".bak", "w", encoding="utf-8") as bk:
                bk.write("\n".join(lines) + "\n")
        except OSError:
            pass
    except OSError:
        lines = ["# ExamPaperPro settings. Is file ko kisi ko mat bhejein."]
    seen, out = set(), []
    for ln in lines:
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", ln)
        if m and m.group(1) in updates:
            out.append("%s=%s" % (m.group(1), updates[m.group(1)]))
            seen.add(m.group(1))
        else:
            out.append(ln)
    for k, v in updates.items():
        if k not in seen:
            out.append("%s=%s" % (k, v))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    os.replace(tmp, path)


def _mask(v):
    return ("..." + v[-4:]) if v and len(v) > 8 else ("***" if v else "")


SETTINGS_T = """
<h1>Settings</h1>
<div class="card">
<h2 style="margin-top:0">AI (photo se paper padhne ke liye)</h2>
<p class="muted">Gemini API key yahan paste karein. Key sirf is computer par rehti hai. Isko kisi ko bhejein ya screenshot mein na dikhayein.
Key banane ke liye: <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer" style="color:#1b5e5a;font-weight:600">aistudio.google.com/apikey</a> (yahan tap karein). School ke liye <b>paid (billing wali)</b> key rakhein, kyunki free key par bheji photo Google apne products sudharne mein use kar sakta hai.</p>
<p>Abhi ki key: <b>{{ masked or 'nahi daali' }}</b></p>
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<label>Nayi Gemini key (khali chhodein to purani rahegi)</label>
<input type="password" name="gemini_key" autocomplete="off" placeholder="AIza... ya AQ...">
<label>Model (khali chhodein to apne aap sabse naya chuna jayega)</label>
<input name="gemini_model" value="{{ model }}" placeholder="khali">
<p><button type="submit" name="act" value="save">Save karke test karein</button>
<button type="submit" name="act" value="test" class="btn ghost" style="background:transparent;color:#1b5e5a;border:1px solid #1b5e5a">Sirf test karein</button></p></form>
{% if result %}<div class="msg {{ 'err' if result.startswith('FAIL') else '' }}" style="margin-top:10px">{{ result }}</div>{% endif %}
</div>
"""


@auth_bp.route("/settings", methods=["GET", "POST"])
def settings():
    _admin_only()
    if _online():
        # ONLINE mode: AI key server ki hai (sab accounts ke liye ek), koi account use badal nahi sakta.
        return _to("/auto/", "AI key server par set hai.")
    result = ""
    if request.method == "POST":
        if not _csrf_ok():
            abort(400)
        act = request.form.get("act", "save")
        if act == "save":
            key = (request.form.get("gemini_key") or "").strip().strip('"').strip("'")
            model = (request.form.get("gemini_model") or "").strip()
            upd = {}
            if key:
                if not re.match(r"^[A-Za-z0-9_.\-]{20,200}$", key):
                    return _to("/settings", "Key mein sirf English akshar, number, . _ - hone chahiye (space nahi). Dobara copy karein.", True)
                upd["GEMINI_API_KEY"] = key
                upd["EXAMPAPER_USE_REAL_AI"] = "1"
            if not re.match(r"^[A-Za-z0-9.\-]{0,60}$", model):
                return _to("/settings", "Model ka naam galat hai.", True)
            env = _read_env()
            if model != env.get("GEMINI_MODEL", ""):
                upd["GEMINI_MODEL"] = model
            if upd:
                try:
                    _write_env({k: v for k, v in upd.items() if v != "" or k == "GEMINI_MODEL"})
                except OSError:
                    return _to("/settings", "Settings file save nahi ho payi (permission).", True)
        try:
            import paper_export as px
            result, _models = px._do_test()
        except Exception:
            result = "Test chalane ke liye paper_export.py chahiye."
    env = _read_env()
    return ep.page("Settings", SETTINGS_T, csrf=_csrf(), masked=_mask(env.get("GEMINI_API_KEY", "")),
                   model=env.get("GEMINI_MODEL", ""), result=result)


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# ONLINE: sign-up (free trial), plan page, vendor panel. PC version me ye routes 404 dete hain.
# --------------------------------------------------------------------------
_signups = {}
_COMMON_PW = {"12345678", "123456789", "1234567890", "password", "password1", "password123", "qwerty123", "qwertyuiop", "11111111",
              "00000000", "abc12345", "iloveyou", "admin123", "admin@123", "welcome1", "india123", "123123123", "987654321"}


def _client_ip():
    return (request.headers.get("CF-Connecting-IP") or (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            or request.remote_addr or "")


def _pw_problem(pw, uname):
    if len(pw) < 8:
        return "Password kam se kam 8 akshar ka rakhein."
    if pw.lower() in _COMMON_PW or pw.isdigit() or pw.lower() == (uname or "").lower():
        return "Ye password aasaan hai. Akshar aur number mila kar koi aur rakhein."
    return ""


def _touch_account(u):
    if not _online():
        return
    try:
        import account_db as _a
        _a.touch(u["account_id"] or u["id"])
    except Exception:
        pass


SIGNUP_T = """<h1>Free trial account</h1>
<div class="sub">{{ credits }} AI scan free, {{ days }} din. Card ya payment ki zaroorat nahi.</div>
{% if err %}<div class="err">{{ err }}</div>{% endif %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<label>Aapka naam</label><input name="full_name" value="{{ full_name }}" required>
<label>Mobile number (10 akshar)</label><input name="phone" value="{{ phone }}" inputmode="numeric" autocomplete="tel" required>
<label>Username (English akshar / number)</label><input name="username" value="{{ username }}" autocomplete="username" required>
<label>Password (kam se kam 8 akshar)</label><input type="password" name="password" autocomplete="new-password" required>
<label>Password dobara</label><input type="password" name="password2" autocomplete="new-password" required>
<button type="submit">Account banayein</button></form>
<div class="sub" style="margin-top:14px;text-align:center">Pehle se account hai? <a href="/login">Login</a></div>"""


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if not _online():
        abort(404)
    if current_user():
        return redirect("/")
    import account_db as acct
    cf = acct.cfg()
    ctx = {"csrf": _csrf(), "err": "", "full_name": "", "phone": "", "username": "", "credits": cf["credits"], "days": cf["trial_days"]}
    if request.method == "POST":
        f = request.form
        name = (f.get("full_name") or "").strip()[:80]
        uname = (f.get("username") or "").strip()
        pw = f.get("password") or ""
        digits = re.sub(r"\D", "", f.get("phone") or "")
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        ctx.update(full_name=name, phone=digits or (f.get("phone") or "").strip(), username=uname)
        ip, now = _client_ip(), time.time()
        recent = [t for t in _signups.get(ip, []) if now - t < 3600]
        if len(recent) >= 5:
            ctx["err"] = "Is network se bahut account ban chuke hain. Thodi der baad try karein."
        elif not _csrf_ok():
            ctx["err"] = "Session purana ho gaya. Page dobara kholein."
        elif not name:
            ctx["err"] = "Apna naam likhein."
        elif not re.match(r"^[6-9][0-9]{9}$", digits):
            ctx["err"] = "Sahi 10 akshar ka mobile number likhein."
        elif not re.match(r"^[A-Za-z0-9_.@-]{3,40}$", uname) or uname.lower() in acct.vendor_names():
            ctx["err"] = "Username 3-40 akshar ka ho (English akshar, number, . _ - @). Ye username nahi mil sakta."
        elif _pw_problem(pw, uname):
            ctx["err"] = _pw_problem(pw, uname)
        elif pw != f.get("password2"):
            ctx["err"] = "Dono password alag hain."
        else:
            c = _con()
            try:
                cur = c.execute("INSERT INTO users(username,full_name,pw_hash,role,created_at) VALUES(?,?,?,?,?)",
                                (uname, name, generate_password_hash(pw), "admin", _now()))
                uid = cur.lastrowid
                c.execute("UPDATE users SET account_id=? WHERE id=?", (uid, uid))
                acct.create_account(c, uid, name, digits)
                c.commit()
            except sqlite3.IntegrityError as e:
                c.rollback()
                ctx["err"] = ("Is mobile number se trial pehle ho chuka hai. Login karein, ya Plan lein." if "phone" in str(e).lower()
                              else "Ye username le liya gaya hai. Doosra chunein.")
            else:
                c.close()
                _signups[ip] = recent + [now]
                session.clear()
                session.permanent = True
                session["uid"] = uid
                return redirect("/auto/?msg=" + _urlq("Account ban gaya. Free trial: %d AI baaki." % cf["credits"]))
            c.close()
    return _simple("Sign up", SIGNUP_T, **ctx)


PLAN_T = """
<h1>Aapka plan</h1>
<div class="card">
<p><b>Status:</b> {{ p.label }}</p>
{% if p.status == 'trial' %}<p>AI scan baaki: <b>{{ p.ai_left }}</b> &nbsp;|&nbsp; Trial ke din baaki: <b>{{ p.days_left }}</b></p>
<p>Trial me print par <b>"TRIAL VERSION" watermark</b> aata hai, Word download band hai, aur sirf <b>{{ p.paper_limit }}</b> paper save ho sakte hain.</p>
{% elif p.status == 'paid' %}<p>Plan <b>{{ p.paid_until }}</b> tak chalu hai. Is mahine AI baaki: <b>{{ p.ai_left }}</b></p>
{% elif p.status == 'expired' %}<p style="color:#b42318"><b>{{ p.msg }}</b></p><p>Purane paper dekh aur print kar sakte hain (watermark ke saath), par naya paper aur AI scan band hai.</p>{% endif %}
</div>
{% if p.status != 'paid' %}
<h2>Plan lein</h2><div class="card">
<table><tr><th></th><th>Trial (free)</th><th>Paid</th></tr>
<tr><td>Watermark</td><td>Haan</td><td>Nahi</td></tr>
<tr><td>Word (.docx) download</td><td>Band</td><td>Chalu</td></tr>
<tr><td>Save kiye paper</td><td>{{ cf.max_papers }} tak</td><td>Unlimited</td></tr>
<tr><td>AI scan / AI paper</td><td>{{ cf.credits }} (kul)</td><td>{{ cf.paid_month_ai }} har mahine</td></tr></table>
<p><b>1 mahina: &#8377;{{ cf.rs_month }}</b> &nbsp;|&nbsp; <b>1 saal: &#8377;{{ cf.rs_year }}</b></p>
{% if links.month %}<p><a class="btn" href="{{ links.month }}">UPI se 1 mahina (&#8377;{{ cf.rs_month }})</a> <a class="btn ghost" href="{{ links.year }}">UPI se 1 saal (&#8377;{{ cf.rs_year }})</a></p>
<p>UPI ID: <b>{{ cf.upi }}</b></p>{% else %}<p>Payment ki jaankari jald yahin dikhegi.</p>{% endif %}
<ol><li>UPI se payment karein.</li><li>Payment ka screenshot WhatsApp par bhejein (apna username aur mobile number likhkar).</li><li>Hum aapka plan chalu kar denge, aam taur par usi din.</li></ol>
{% if links.wa %}<p><a class="btn" href="{{ links.wa }}" target="_blank" rel="noopener">WhatsApp par screenshot bhejein</a></p>{% endif %}
</div>{% endif %}
"""


@auth_bp.route("/plan")
def plan():
    if not _online():
        abort(404)
    import account_db as acct
    me = current_user()
    row = acct.get_account(_acct(me))
    links = acct.pay_links(me["username"], row["phone"] if row else "")
    return ep.page("Plan", PLAN_T, p=acct.plan_info(), cf=acct.cfg(), links=links)


VENDOR_T = """
<h1>Vendor panel</h1>
<p>Kul accounts: <b>{{ rows|length }}</b> &nbsp;|&nbsp; Trial: <b>{{ n_trial }}</b> &nbsp;|&nbsp; Paid: <b>{{ n_paid }}</b> &nbsp;|&nbsp; Trial khatam: <b>{{ n_exp }}</b></p>
<div class="card" style="overflow-x:auto"><table>
<tr><th>#</th><th>Naam</th><th>Mobile</th><th>Username</th><th>Status</th><th>AI baaki</th><th>Paid tak</th><th>Joda</th><th>Aakhri baar</th><th></th></tr>
{% for r in rows %}<tr>
<td>{{ r.id }}</td><td>{{ r.name }}</td><td><a href="https://wa.me/91{{ r.phone }}" target="_blank" rel="noopener">{{ r.phone }}</a></td><td>{{ r.username }}</td>
<td>{{ r.plan.label }}</td><td>{{ '-' if r.plan.ai_left is none else r.plan.ai_left }}</td><td>{{ r.paid_until or '-' }}</td>
<td>{{ (r.created_at or '')[:10] }}</td><td>{{ (r.last_seen or '-')[:16] }}</td>
<td><div style="display:flex;gap:4px;flex-wrap:wrap">
{% for act, lbl in [('month','+1 mahina'),('year','+1 saal'),('credits','+5 AI'),('expire','Band')] %}
<form method="post" action="/vendor/act"><input type="hidden" name="csrf" value="{{ csrf }}"><input type="hidden" name="id" value="{{ r.id }}"><input type="hidden" name="action" value="{{ act }}"><button class="small {{ 'danger' if act=='expire' else '' }}">{{ lbl }}</button></form>
{% endfor %}</div></td></tr>{% endfor %}</table></div>
"""


@auth_bp.route("/vendor")
def vendor():
    import account_db as acct
    if not acct.is_vendor(current_user()):
        abort(404)
    rows = acct.list_accounts()
    cnt = lambda s: sum(1 for r in rows if r["plan"]["status"] == s)
    return ep.page("Vendor", VENDOR_T, rows=rows, csrf=_csrf(), n_trial=cnt("trial"), n_paid=cnt("paid"), n_exp=cnt("expired"))


@auth_bp.route("/vendor/act", methods=["POST"])
def vendor_act():
    import account_db as acct
    if not acct.is_vendor(current_user()):
        abort(404)
    if not _csrf_ok():
        return _to("/vendor", "Session purana ho gaya. Dobara try karein.", True)
    try:
        aid = int(request.form.get("id") or 0)
    except ValueError:
        aid = 0
    ok = acct.vendor_act(aid, request.form.get("action") or "")
    return _to("/vendor", "Ho gaya." if ok else "Ye nahi ho paya.", not ok)


def install_auth(app):
    """Poore app par login lagata hai."""
    init_users_db()
    app.secret_key = _secret()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=12))
    app.register_blueprint(auth_bp)
    app.before_request(_guard)
    app.after_request(_inject_nav)


def _cli():
    if len(sys.argv) > 1 and sys.argv[1] == "reset-admin":
        import getpass
        init_users_db()
        uname = input("Admin username [admin]: ").strip() or "admin"
        pw = getpass.getpass("Naya password: ")
        if len(pw) < 6 or pw != getpass.getpass("Dobara: "):
            print("Password kam se kam 6 akshar ka aur dono baar same hona chahiye.")
            return
        c = _con()
        if c.execute("SELECT 1 FROM users WHERE username=?", (uname,)).fetchone():
            c.execute("UPDATE users SET pw_hash=?, role='admin', active=1 WHERE username=?",
                      (generate_password_hash(pw), uname))
        else:
            c.execute("INSERT INTO users(username,pw_hash,role,created_at) VALUES(?,?,?,?)",
                      (uname, generate_password_hash(pw), "admin", _now()))
        c.commit()
        c.close()
        print("Ho gaya. Ab login karein.")
    else:
        print("Use: python paper_auth.py reset-admin")


if __name__ == "__main__":
    _cli()
