# -*- coding: utf-8 -*-
"""Exam Paper Pro - ONLINE mode: har account (school/teacher group) ka alag database.

Ye file tabhi kuch karti hai jab environment me EXAMPAPER_ONLINE=1 ho.
Normal (PC par chalne wala) version me kuch nahi badalta.
"""
import json
import os
import re
import urllib.parse
from datetime import date, datetime, timedelta

_HERE = os.path.dirname(os.path.abspath(__file__))


def online():
    return os.environ.get("EXAMPAPER_ONLINE", "0") == "1"


def data_root():
    return os.environ.get("EXAMPAPER_DATA") or os.path.join(_HERE, "data")


def path_for(account_id):
    aid = int(account_id)
    if aid < 1:
        raise ValueError("galat account")
    d = os.path.join(data_root(), "acct_%d" % aid)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "exam_paper.db")


def current_account_id():
    """Login kiye hue user ka account_id, nahi to None."""
    try:
        from flask import has_request_context
        if not has_request_context():
            return None
        import paper_auth as pa
        u = pa.current_user()
        if not u:
            return None
        aid = u["account_id"]
        return int(aid) if aid else None
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def has_account():
    return current_account_id() is not None


def db_path_for_request():
    """Online mode me sirf apne account ka database. Account na mile to ERROR (shared DB par kabhi nahi girna)."""
    aid = current_account_id()
    if aid is None:
        raise RuntimeError("Account nahi mila - pehle login karein.")
    return path_for(aid)


# ---------------- school ki jaankari (naam, pata, logo) - har account ki apni ----------------
_SCHOOL_DEFAULT = {"name": "Apne School ka naam", "code": "", "address": "", "motto": "", "year": "2026-27"}


def account_dir(aid=None):
    if aid is None:
        aid = current_account_id()
    if aid is None:
        raise RuntimeError("Account nahi mila - pehle login karein.")
    return os.path.dirname(path_for(aid))


def logo_path():
    return os.path.join(account_dir(), "logo.png")


def school_info():
    """Is account ke school ki jaankari. Kuch save na ho to neutral default (kisi aur school ka naam kabhi nahi)."""
    v = dict(_SCHOOL_DEFAULT)
    try:
        with open(os.path.join(account_dir(), "school.json"), "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        for k in v:
            if isinstance(saved.get(k), str):
                v[k] = saved[k]
    except (OSError, ValueError):
        pass
    v["logo"] = "/acct-logo"
    return v


def save_school(vals):
    d = account_dir()
    clean = {k: str(vals.get(k, ""))[:200] for k in _SCHOOL_DEFAULT}
    tmp = os.path.join(d, "school.json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(clean, fh, ensure_ascii=False)
    os.replace(tmp, os.path.join(d, "school.json"))


def has_school_info():
    """Is account ne school ki jaankari kabhi save ki hai?"""
    try:
        return os.path.exists(os.path.join(account_dir(), "school.json"))
    except Exception:
        return False


# =====================================================================================
# ONLINE: trial / plan (accounts table, users database me). PC version me iska koi asar nahi.
# Account ki row na ho (vendor / purane / test accounts) = UNLIMITED.
# =====================================================================================
def cfg():
    def i(n, d):
        try:
            return int(os.environ.get(n, d))
        except ValueError:
            return d
    return {"credits": i("EXAMPAPER_TRIAL_CREDITS", 5), "trial_days": i("EXAMPAPER_TRIAL_DAYS", 30),
            "max_papers": i("EXAMPAPER_TRIAL_MAX_PAPERS", 3), "paid_month_ai": i("EXAMPAPER_PAID_MONTHLY_AI", 100),
            "rs_month": i("EXAMPAPER_PRICE_MONTH", 149), "rs_year": i("EXAMPAPER_PRICE_YEAR", 999),
            "upi": (os.environ.get("EXAMPAPER_UPI_ID") or "").strip(),
            "wa": re.sub(r"\D", "", os.environ.get("EXAMPAPER_WHATSAPP", "")),
            "brand": os.environ.get("EXAMPAPER_BRAND", "Exam Paper Pro")}


def _stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _ensure(c):
    c.execute("""CREATE TABLE IF NOT EXISTS accounts(
        id INTEGER PRIMARY KEY, name TEXT, phone TEXT UNIQUE, created_at TEXT, trial_start TEXT,
        paid_until TEXT, ai_credits INTEGER DEFAULT 0, ai_used INTEGER DEFAULT 0,
        month_key TEXT, month_used INTEGER DEFAULT 0, last_seen TEXT)""")


def _con():
    import paper_auth as pa
    c = pa._con()
    _ensure(c)
    return c


def create_account(c, aid, name, phone):
    """c = wahi connection jisme user insert hua (ek hi transaction)."""
    _ensure(c)
    now = _stamp()
    c.execute("INSERT INTO accounts(id,name,phone,created_at,trial_start,ai_credits,last_seen) VALUES(?,?,?,?,?,?,?)",
              (aid, name, phone, now, now, cfg()["credits"], now))


def get_account(aid):
    c = _con()
    r = c.execute("SELECT * FROM accounts WHERE id=?", (aid,)).fetchone()
    c.close()
    return r


def _unlimited():
    return {"status": "unlimited", "label": "Unlimited", "ai_ok": True, "ai_left": None, "watermark": False,
            "word_ok": True, "paper_limit": None, "days_left": None, "paid_until": "", "msg": ""}


def plan_info(aid=None):
    if aid is None:
        aid = current_account_id()
    if aid is None:
        return _unlimited()
    row = get_account(aid)
    if row is None:
        return _unlimited()
    cf = cfg()
    today = date.today()
    paid_until = row["paid_until"] or ""
    if paid_until and paid_until >= today.isoformat():
        mk = today.strftime("%Y-%m")
        used = (row["month_used"] or 0) if row["month_key"] == mk else 0
        left = max(cf["paid_month_ai"] - used, 0)
        return {"status": "paid", "label": "Paid", "ai_ok": left > 0, "ai_left": left, "watermark": False, "word_ok": True,
                "paper_limit": None, "days_left": None, "paid_until": paid_until,
                "msg": "" if left > 0 else "Is mahine ki AI limit (%d) poori ho gayi. Agle mahine chalu hogi." % cf["paid_month_ai"]}
    try:
        start = datetime.strptime((row["trial_start"] or row["created_at"])[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        start = today
    days_left = cf["trial_days"] - (today - start).days
    credits = row["ai_credits"] or 0
    if days_left > 0 and credits > 0:
        return {"status": "trial", "label": "Trial", "ai_ok": True, "ai_left": credits, "watermark": True, "word_ok": False,
                "paper_limit": cf["max_papers"], "days_left": days_left, "paid_until": paid_until, "msg": ""}
    why = "Free AI scan khatam ho gaye." if credits <= 0 else "Free trial ke %d din poore ho gaye." % cf["trial_days"]
    return {"status": "expired", "label": "Trial khatam", "ai_ok": False, "ai_left": credits, "watermark": True, "word_ok": False,
            "paper_limit": cf["max_papers"], "days_left": 0, "paid_until": paid_until,
            "msg": why + " Aage ke liye 'Plan' page se plan lein."}


def ai_check():
    """Online me AI chalane se pehle: plan ke hisaab se allowed nahi to RuntimeError (message user ko dikhta hai)."""
    if not online():
        return
    p = plan_info()
    if not p["ai_ok"]:
        raise RuntimeError(p["msg"] or "AI abhi band hai.")


def ai_consume():
    if not online():
        return
    aid = current_account_id()
    if aid is None:
        return
    p = plan_info(aid)
    if p["status"] == "unlimited":
        return
    c = _con()
    if p["status"] == "paid":
        mk = date.today().strftime("%Y-%m")
        c.execute("UPDATE accounts SET month_used = CASE WHEN month_key=? THEN COALESCE(month_used,0)+1 ELSE 1 END, month_key=?, ai_used=COALESCE(ai_used,0)+1, last_seen=? WHERE id=?",
                  (mk, mk, _stamp(), aid))
    else:
        c.execute("UPDATE accounts SET ai_credits = MAX(COALESCE(ai_credits,0)-1, 0), ai_used=COALESCE(ai_used,0)+1, last_seen=? WHERE id=?",
                  (_stamp(), aid))
    c.commit()
    c.close()


def papers_limit_msg():
    """Trial / khatam me saved papers ki limit. Khali string = theek."""
    if not online():
        return ""
    p = plan_info()
    lim = p["paper_limit"]
    if lim is None:
        return ""
    import exam_paper as ep
    con = ep.db()
    n = con.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
    con.close()
    if n >= lim:
        return "Free trial me sirf %d paper save ho sakte hain. Naye paper ke liye 'Plan' page dekhein." % lim
    return ""


def touch(aid):
    try:
        c = _con()
        c.execute("UPDATE accounts SET last_seen=? WHERE id=?", (_stamp(), aid))
        c.commit()
        c.close()
    except Exception:
        pass


def vendor_names():
    return [x.strip().lower() for x in os.environ.get("EXAMPAPER_VENDOR", "admin").split(",") if x.strip()]


def is_vendor(u):
    """Vendor = sabse pehla user (id sabse chhota) jiska username EXAMPAPER_VENDOR (default 'admin') me ho."""
    if not online() or not u:
        return False
    try:
        if u["username"].lower() not in vendor_names():
            return False
        import paper_auth as pa
        c = pa._con()
        mn = c.execute("SELECT MIN(id) FROM users").fetchone()[0]
        c.close()
        return u["id"] == mn
    except Exception:
        return False


def list_accounts():
    c = _con()
    rows = c.execute("SELECT a.*, u.username AS username FROM accounts a LEFT JOIN users u ON u.id=a.id ORDER BY a.id DESC").fetchall()
    c.close()
    out = []
    for r in rows:
        d = dict(r)
        d["plan"] = plan_info(r["id"])
        out.append(d)
    return out


def vendor_act(aid, action):
    c = _con()
    row = c.execute("SELECT * FROM accounts WHERE id=?", (aid,)).fetchone()
    if not row:
        c.close()
        return False
    today = date.today()
    if action in ("month", "year"):
        try:
            base = max(today, datetime.strptime(row["paid_until"] or "", "%Y-%m-%d").date())
        except ValueError:
            base = today
        new = base + timedelta(days=31 if action == "month" else 365)
        c.execute("UPDATE accounts SET paid_until=? WHERE id=?", (new.isoformat(), aid))
    elif action == "credits":
        c.execute("UPDATE accounts SET ai_credits=COALESCE(ai_credits,0)+5, trial_start=? WHERE id=?", (_stamp(), aid))
    elif action == "expire":
        c.execute("UPDATE accounts SET paid_until=NULL, ai_credits=0 WHERE id=?", (aid,))
    else:
        c.close()
        return False
    c.commit()
    c.close()
    return True


def pay_links(username, phone):
    cf = cfg()
    out = {}
    if cf["upi"]:
        for key, amt, lbl in (("month", cf["rs_month"], "1 mahina"), ("year", cf["rs_year"], "1 saal")):
            out[key] = "upi://pay?pa=%s&pn=%s&am=%s&cu=INR&tn=%s" % (
                urllib.parse.quote(cf["upi"]), urllib.parse.quote(cf["brand"]), amt,
                urllib.parse.quote("%s %s %s" % (cf["brand"], lbl, username)))
    if cf["wa"]:
        out["wa"] = "https://wa.me/%s?text=%s" % (cf["wa"], urllib.parse.quote(
            "Namaste, mera username %s (mobile %s) hai. %s ka plan lena hai, payment ka screenshot bhej raha hoon." % (username, phone, cf["brand"])))
    return out
