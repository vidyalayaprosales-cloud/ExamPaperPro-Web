# -*- coding: utf-8 -*-
"""
paper_license.py - Exam Paper Pro: Demo (ek session free) + Full license
=========================================================================
  * Pehli baar chalne par apne aap TRIAL shuru: us session ka poora saal free
    (Apr-Nov mein install: agle 31 March tak. Dec-Mar mein install: us se bhi agle saal ke 31 March tak).
  * Trial/License khatam hone par: naye paper banana (scan/generate/approve) band.
    Purane papers dekhna, print/Word, backup phir bhi chalta hai (school ka data aapke paas bandhak nahi).
  * Full license = aapki private key se sign ki hui key (EPK1:...). Is computer ki Machine ID se bandhi hoti hai,
    isliye installer ya folder copy karke doosre PC par chalane se license nahi chalta.
  * License khatam hone ke baad 15 din ki chhoot (grace).
  * Developer mode: source (.py) se chalane par koi rok nahi. Sirf EXE mein lagta hai.

Dhyan: koi bhi license system pakka "crack-proof" nahi hota. Ye aam school ke copy-paste ko rokta hai
aur sahi tareeke se kharidna aasan banata hai (License page -> WhatsApp -> key paste).
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import date, datetime, timedelta
from urllib.parse import quote

from flask import Blueprint, abort, jsonify, redirect, render_template_string, request, session
from markupsafe import Markup

import exam_paper as ep

try:                                     # make_license.py init isko banata hai
    import license_pub as _pub
    PUBLIC_KEY_B64 = getattr(_pub, "PUBLIC_KEY_B64", "")
    VENDOR_NAME = getattr(_pub, "VENDOR_NAME", "")
    VENDOR_WHATSAPP = getattr(_pub, "VENDOR_WHATSAPP", "")
    VENDOR_NOTE = getattr(_pub, "VENDOR_NOTE", "")
except Exception:                        # noqa: BLE001
    PUBLIC_KEY_B64 = VENDOR_NAME = VENDOR_WHATSAPP = VENDOR_NOTE = ""

GRACE_DAYS = 15
TRIAL_MIN_DAYS = 120
lic_bp = Blueprint("paper_license", __name__)
_cache = {"ts": 0.0, "st": None}


class LicenseError(Exception):
    pass


def _enforce():
    return bool(getattr(sys, "frozen", False)) or os.environ.get("EXAMPAPER_ENFORCE") == "1"


# --------------------------------------------------------------------------
# Machine ID
# --------------------------------------------------------------------------
def _raw_machine():
    if os.environ.get("EXAMPAPER_MACHINE_ID") and not getattr(sys, "frozen", False):
        return os.environ["EXAMPAPER_MACHINE_ID"]
    if os.name == "nt":
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                               winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
            return str(winreg.QueryValueEx(k, "MachineGuid")[0])
        except Exception:                # noqa: BLE001
            pass
    for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(p) as fh:
                v = fh.read().strip()
                if v:
                    return v
        except OSError:
            pass
    return "%012x" % uuid.getnode()


def machine_id():
    h = hashlib.sha256(("exampaper|" + _raw_machine()).encode()).hexdigest().upper()[:16]
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


# --------------------------------------------------------------------------
# State storage (trial shuruaat ki tareekh): 3 jagah, taaki ek mitane se trial dobara shuru na ho
# --------------------------------------------------------------------------
def _p_app():
    return os.path.join(ep._base_dir(), ".ep_state")


def _p_shared():
    d = os.environ.get("EXAMPAPER_STATE2") or os.path.join(
        os.environ.get("PROGRAMDATA") or os.path.expanduser("~"), "ExamPaperPro")
    return os.path.join(d, "state.dat")


def _p_lic_app():
    return os.path.join(ep._base_dir(), "license.key")


def _p_lic_shared():
    return os.path.join(os.path.dirname(_p_shared()), "license.key")


def _sig(mid, start, last):
    k = hashlib.sha256(("ep-trial|" + mid).encode()).digest()
    return hmac.new(k, ("%s|%s|%s" % (start, last, mid)).encode(), hashlib.sha256).hexdigest()[:32]


def _read_text(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _write_text(path, text):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return True
    except OSError:
        return False


def _reg_get():
    if os.name != "nt" or os.environ.get("EXAMPAPER_NO_REG"):
        return ""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\ExamPaperPro", 0, winreg.KEY_READ)
        return str(winreg.QueryValueEx(k, "state")[0])
    except Exception:                    # noqa: BLE001
        return ""


def _reg_set(text):
    if os.name != "nt" or os.environ.get("EXAMPAPER_NO_REG"):
        return
    try:
        import winreg
        k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\ExamPaperPro")
        winreg.SetValueEx(k, "state", 0, winreg.REG_SZ, text)
    except Exception:                    # noqa: BLE001
        pass


def _records(mid):
    """(sahi records ki list, kharab/beech ke records ki ginti)"""
    good, bad = [], 0
    for raw in (_read_text(_p_app()), _read_text(_p_shared()), _reg_get()):
        if not raw:
            continue
        try:
            r = json.loads(raw)
            if hmac.compare_digest(r["sig"], _sig(mid, r["start"], r["last"])) and r.get("m") == mid:
                date.fromisoformat(r["start"])
                date.fromisoformat(r["last"])
                good.append(r)
            else:
                bad += 1
        except Exception:                # noqa: BLE001
            bad += 1
    return good, bad


def _save_records(mid, start, last):
    text = json.dumps({"start": start, "last": last, "m": mid, "sig": _sig(mid, start, last)})
    _write_text(_p_app(), text)
    _write_text(_p_shared(), text)
    _reg_set(text)


def session_end(d):
    return date(d.year + 1 if d.month >= 4 else d.year, 3, 31)


def _school_trial_days():
    """School install ke liye chhota trial. Pehle env EXAMPAPER_TRIAL_DAYS, phir app folder ki trial_days.txt.
    Dono na hon to 0 (yaani purana 'session ka poora saal' wala niyam, kuch nahi badalta)."""
    for raw in (os.environ.get("EXAMPAPER_TRIAL_DAYS", ""), _read_text(os.path.join(ep._base_dir(), "trial_days.txt"))):
        try:
            n = int(str(raw).strip() or 0)
        except ValueError:
            n = 0
        if n > 0:
            return n
    return 0


def trial_end(start):
    _n = _school_trial_days()
    if _n:
        return start + timedelta(days=_n)
    end = session_end(start)
    if (end - start).days < TRIAL_MIN_DAYS:
        end = date(end.year + 1, 3, 31)
    return end


def _trial(today, mid):
    """(shuru ki tareekh ya None, tamper_hua?)"""
    good, bad = _records(mid)
    if not good:
        if bad:
            return None, True                      # records hain par is machine ke nahi / chhede hue
        _save_records(mid, today.isoformat(), today.isoformat())
        return today, False
    start = min(date.fromisoformat(r["start"]) for r in good)
    last = max(date.fromisoformat(r["last"]) for r in good)
    if today < last - timedelta(days=1):
        return start, True                         # computer ki date peeche ki gayi
    new_last = max(today, last)
    if len(good) < 3 or bad or new_last > last or any(r["start"] != start.isoformat() for r in good):
        _save_records(mid, start.isoformat(), new_last.isoformat())
    return start, False


# --------------------------------------------------------------------------
# License key (Ed25519)
# --------------------------------------------------------------------------
def _b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_key(token):
    """License key jaanchta hai. Payload dict lautata hai ya LicenseError uthata hai."""
    token = "".join((token or "").split())
    if not token.startswith("EPK1:") or "." not in token:
        raise LicenseError("Key galat lag rahi hai. Poori key copy karein (EPK1: se shuru hoti hai).")
    if not PUBLIC_KEY_B64:
        raise LicenseError("Is app mein license setup adhura hai. Developer se sampark karein.")
    body, sig = token[5:].split(".", 1)
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except Exception:                    # noqa: BLE001
        raise LicenseError("cryptography library nahi mili.")
    try:
        Ed25519PublicKey.from_public_bytes(_b64d(PUBLIC_KEY_B64)).verify(_b64d(sig), body.encode("ascii"))
        payload = json.loads(_b64d(body))
        date.fromisoformat(payload["u"])
    except InvalidSignature:
        raise LicenseError("Ye key sahi nahi hai (signature match nahi hua). Poori key dobara copy karein.")
    except Exception:                    # noqa: BLE001
        raise LicenseError("Key padhi nahi ja saki. Poori key dobara copy karein.")
    if payload.get("m") not in (machine_id(), "*"):
        raise LicenseError("Ye key kisi doosre computer ki hai. Is computer ki Machine ID dekar nayi key lein.")
    return payload


def _p_reset_app():
    return os.path.join(ep._base_dir(), ".ep_reset")


def _p_reset_shared():
    return os.path.join(os.path.dirname(_p_shared()), "reset.dat")


def _used_resets():
    out = set()
    for p in (_p_reset_app(), _p_reset_shared()):
        out.update(x for x in _read_text(p).split() if x)
    return out


def verify_reset(token):
    """Admin password reset code (EPR1:...) jaanchta hai. Sirf is computer ke liye, 3 din, ek baar."""
    token = "".join((token or "").split())
    if not token.startswith("EPR1:") or "." not in token:
        raise LicenseError("Reset code galat lag raha hai (EPR1: se shuru hona chahiye).")
    if not PUBLIC_KEY_B64:
        raise LicenseError("Is app mein license setup adhura hai. Developer se sampark karein.")
    body, sig = token[5:].split(".", 1)
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except Exception:                    # noqa: BLE001
        raise LicenseError("cryptography library nahi mili.")
    try:
        Ed25519PublicKey.from_public_bytes(_b64d(PUBLIC_KEY_B64)).verify(_b64d(sig), body.encode("ascii"))
        payload = json.loads(_b64d(body))
        exp = date.fromisoformat(payload["u"])
    except InvalidSignature:
        raise LicenseError("Ye reset code sahi nahi hai. Poori code dobara copy karein.")
    except Exception:                    # noqa: BLE001
        raise LicenseError("Reset code padhi nahi ja saki. Poori code dobara copy karein.")
    if payload.get("k") != "reset":
        raise LicenseError("Ye reset code nahi hai.")
    if payload.get("m") != machine_id():
        raise LicenseError("Ye code kisi doosre computer ki hai.")
    if date.today() > exp:
        raise LicenseError("Ye reset code purana ho gaya (kuch din hi chalta hai). Nayi code maangein.")
    if payload.get("n") in _used_resets():
        raise LicenseError("Ye reset code pehle use ho chuka hai. Nayi code maangein.")
    return payload


def mark_reset_used(payload):
    used = sorted(_used_resets() | {payload["n"]})
    _write_text(_p_reset_app(), "\n".join(used))
    _write_text(_p_reset_shared(), "\n".join(used))


def _best_license():
    best = None
    for path in (_p_lic_app(), _p_lic_shared()):
        t = _read_text(path)
        if not t:
            continue
        try:
            p = verify_key(t)
        except LicenseError:
            continue
        if best is None or p["u"] > best["u"]:
            best = p
    return best


def save_key(token):
    p = verify_key(token)
    token = "".join(token.split())
    _write_text(_p_lic_app(), token)
    _write_text(_p_lic_shared(), token)
    _cache["ts"] = 0.0
    return p


# --------------------------------------------------------------------------
# Status
# --------------------------------------------------------------------------
def _st(mode, allowed, msg, until=None, days=None, school="", maxclass=12):
    return {"mode": mode, "allowed": allowed, "msg": msg, "until": until, "days_left": days,
            "school": school, "machine": machine_id(), "maxclass": maxclass}


def _lic_maxclass(lic):
    """License ki max class (5/8/12). Purane license (jisme 'c' nahi) = 12 (sab class)."""
    try:
        c = int(lic.get("c") or 12)
    except (TypeError, ValueError):
        c = 12
    return c if c in (5, 8, 12) else 12


def compute_status(today=None):
    today = today or date.today()
    if not _enforce():
        return _st("dev", True, "Developer mode (license lagu nahi).")
    if not PUBLIC_KEY_B64:
        return _st("locked", False, "App ka license setup adhura hai. Developer se sampark karein.")
    mid = machine_id()
    lic = _best_license()
    if lic:
        until = date.fromisoformat(lic["u"])
        if today <= until:
            return _st("full", True, "Full license chalu hai.", until, (until - today).days, lic.get("s", ""), _lic_maxclass(lic))
        if today <= until + timedelta(days=GRACE_DAYS):
            left = (until + timedelta(days=GRACE_DAYS) - today).days
            return _st("grace", True, "License khatam ho gaya. %d din ki chhoot baaki hai. Renew karein." % left,
                       until, left, lic.get("s", ""), _lic_maxclass(lic))
    start, tamper = _trial(today, mid)
    if start is None or tamper:
        return _st("expired", False, "Trial ki jaankari sahi nahi mili (computer ya date badli gayi). License lein.")
    end = trial_end(start)
    if today <= end:
        return _st("trial", True, "Trial chalu hai.", end, (end - today).days)
    return _st("expired", False, "Trial / License khatam ho gaya. Naye paper banane ke liye license lein.", end, 0)


def status():
    import time
    if time.time() - _cache["ts"] > 60 or _cache["st"] is None:
        _cache["st"], _cache["ts"] = compute_status(), time.time()
    return _cache["st"]


def locked_school():
    """EXE me full/grace license chalu ho to license wala school naam (app me badla nahi ja sakta); warna None."""
    if not _enforce():
        return None
    st = status()
    if st["mode"] in ("full", "grace") and st.get("school"):
        return st["school"]
    return None


def max_class():
    """License ki max class (5/8/12). Trial / developer mode / purana license = 12."""
    return status().get("maxclass") or 12


# --------------------------------------------------------------------------
# Gate, banner, page
# --------------------------------------------------------------------------
ALWAYS = ("/static/", "/login", "/logout", "/setup", "/license", "/users", "/settings", "/school", "/backup",
          "/papers/kruti")
CREATE_GET = ("/papers/scan", "/papers/generate", "/auto")


def _gate():
    st = status()
    if st["allowed"]:
        return None
    path = request.path
    if path.startswith(ALWAYS):
        return None
    if request.method == "GET" and not path.startswith(CREATE_GET):
        return None
    if "text/html" in request.headers.get("Accept", "text/html"):
        return redirect("/license?expired=1&err=1&msg=" + quote("Trial / License khatam. Naye paper banane ke liye license lein."))
    return jsonify({"error": "license khatam"}), 402


def _banner(resp):
    try:
        if resp.status_code != 200 or resp.mimetype != "text/html":
            return resp
        st = status()
        html = resp.get_data(as_text=True)
        if "<main>" not in html or "data-ep-lic" in html or not session.get("uid") or st["mode"] == "dev":
            return resp
        txt, bg = None, "#fff7e6"
        if st["mode"] == "trial":
            txt = "Trial version: %d din baaki (%s tak)." % (st["days_left"], st["until"].strftime("%d-%m-%Y"))
            bg = "#e8f1f0" if st["days_left"] > 30 else "#fff7e6"
        elif st["mode"] == "full" and st["days_left"] <= 30:
            txt = "License %d din mein khatam hoga. Renew karein." % st["days_left"]
        elif st["mode"] == "grace":
            txt = st["msg"]
        elif not st["allowed"]:
            txt, bg = st["msg"] + " Purane papers dekh aur print kar sakte hain.", "#fdecea"
        if not txt:
            return resp
        bar = ('<div data-ep-lic="1" style="background:%s;border:1px solid #d9d6cc;border-radius:6px;padding:8px 14px;'
               'margin-bottom:14px;font-size:.92rem">%s <a href="/license"><b>License / Kharidein</b></a></div>' % (bg, txt))
        resp.set_data(html.replace("<main>", "<main>" + bar, 1))
    except Exception:                    # noqa: BLE001
        pass
    return resp


# --------------------------------------------------------------------------
# VidyalayaPro (core ERP) ka promo: License page par card + har page ke neeche chhoti patti.
# Hide karne ke liye exampaper.env mein:  EXAMPAPER_NO_PROMO=1   (jaise jo school pehle se VidyalayaPro use karta ho)
# --------------------------------------------------------------------------
VP_WHATSAPP = "917007472441"
VP_SITE = "https://vidyalayapro.netlify.app"
_VP_WA = "https://wa.me/%s?text=%s" % (VP_WHATSAPP, quote("VidyalayaPro (school ERP) ke baare mein jaankari chahiye. Exam Paper Pro se dekha."))
_VP_CARD = (
    '<div class="card" data-ep-vp="1"><h2 style="margin-top:0">VidyalayaPro - poora school software</h2>'
    '<p>Exam Paper Pro sirf paper banata hai. <b>VidyalayaPro</b> school ka poora kaam sambhalta hai: '
    'student data, fees, admit card, certificate aur reports - sab ek hi software mein.</p>'
    '<p><a class="btn" href="' + _VP_WA + '" target="_blank" rel="noopener">WhatsApp par demo maangein</a> '
    '<a href="' + VP_SITE + '" target="_blank" rel="noopener">Website dekhein</a></p></div>')
_VP_STRIP = (
    '<div data-ep-vp="1" style="margin:22px 0 6px;padding:10px 14px;border-top:1px solid #d9d6cc;color:#667085;'
    'font-size:.85rem;text-align:center">School ka poora kaam ek software mein: <b>VidyalayaPro</b> - '
    '<a href="' + VP_SITE + '" target="_blank" rel="noopener">jaankari</a> | '
    '<a href="' + _VP_WA + '" target="_blank" rel="noopener">WhatsApp</a></div>')


def _vp_promo(resp):
    try:
        if os.environ.get("EXAMPAPER_NO_PROMO") == "1":
            return resp
        if resp.status_code != 200 or resp.mimetype != "text/html" or request.path.endswith("/print"):
            return resp
        html = resp.get_data(as_text=True)
        if "</main>" not in html or "data-ep-vp" in html or not session.get("uid"):
            return resp
        resp.set_data(html.replace("</main>", _VP_STRIP + "</main>", 1))
    except Exception:                    # noqa: BLE001
        pass
    return resp


LICENSE_T = """
<h1>License</h1>
<div class="card">
<p style="font-size:1.1rem"><b>{{ heading }}</b></p>
<p>{{ st.msg }}{% if st.until %} Tareekh: <b>{{ st.until.strftime('%d-%m-%Y') }}</b>{% endif %}</p>
{% if st.school %}<p>School: <b>{{ st.school }}</b></p>{% endif %}
<p>Is computer ki <b>Machine ID</b>: <code style="font-size:1.1rem;user-select:all">{{ st.machine }}</code></p>
</div>
<div class="card">
<h2 style="margin-top:0">Poora version kaise lein</h2>
<ol>
<li>Neeche ka button dabayein. WhatsApp mein aapka school aur Machine ID apne aap bhar jayenge.</li>
<li>Bhugtan karein. Aapko ek license key milegi (<code>EPK1:...</code>).</li>
<li>Wo key yahin neeche paste karke "Activate" dabayein. Bas.</li>
</ol>
{% if wa %}<p><a class="btn" href="{{ wa }}" target="_blank" rel="noopener">WhatsApp par license maangein</a></p>{% endif %}
{% if note %}<p class="muted">{{ note }}</p>{% endif %}
{% if admin %}
<form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<label>License key</label><textarea name="key" rows="3" placeholder="EPK1:..." style="font-family:Consolas,monospace"></textarea>
<p><button type="submit">Activate</button></p></form>
{% else %}<p class="muted">Key daalne ke liye Admin se login karwayein.</p>{% endif %}
</div>
"""


if os.environ.get("EXAMPAPER_NO_PROMO") != "1":
    LICENSE_T = LICENSE_T + _VP_CARD


@lic_bp.route("/license", methods=["GET", "POST"])
def license_page():
    from paper_auth import current_user, _csrf, _csrf_ok
    u = current_user()
    admin = bool(u and u["role"] == "admin")
    msg, err = request.args.get("msg"), bool(request.args.get("err"))
    if request.method == "POST":
        if not admin:
            abort(403)
        if not _csrf_ok():
            abort(400)
        try:
            p = save_key(request.form.get("key", ""))
            return redirect("/license?msg=" + quote("License chalu ho gaya. %s tak." % date.fromisoformat(p["u"]).strftime("%d-%m-%Y")))
        except LicenseError as e:
            msg, err = str(e), True
    st = compute_status()
    title = {"trial": "Demo (Trial) chal raha hai", "full": "Full version", "grace": "License khatam, chhoot chal rahi hai",
             "expired": "Trial / License khatam", "locked": "License setup adhura", "dev": "Developer mode"}[st["mode"]]
    text = "Exam Paper Pro license chahiye.\nSchool: %s\nMachine ID: %s" % (ep.DEFAULT_SCHOOL_NAME, st["machine"])
    wa = "https://wa.me/%s?text=%s" % (VENDOR_WHATSAPP, quote(text)) if VENDOR_WHATSAPP else ""
    return ep.page("License", LICENSE_T, msg=msg, err=err, st=st, heading=title, wa=wa, note=VENDOR_NOTE,
                   admin=admin, csrf=_csrf())


def install_license(app):
    app.register_blueprint(lic_bp)
    app.before_request(_gate)
    app.after_request(_banner)
    app.after_request(_vp_promo)
    try:                                  # photo/scan ke wait ke time screen par messages + VidyalayaPro card
        import paper_wait
        paper_wait.install_wait(app)
    except Exception:                 # noqa: BLE001
        pass
    try:                                  # phone par app ki tarah (PWA): paper_pwa.py ho to chalu, na ho to chhod do
        import paper_pwa
        paper_pwa.install_pwa(app)
    except Exception:                 # noqa: BLE001
        pass
