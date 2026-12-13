# -*- coding: utf-8 -*-
"""ExamPaperPro - standalone launcher. exam_paper.py ko bilkul nahi chheda gaya hai."""
import os
import socket
import sys
import threading
import webbrowser


def _base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


BASE = _base_dir()


def _load_env():
    """exampaper.env (KEY=VALUE) padhta hai. exam_paper import hone se PEHLE chalna zaroori hai."""
    p = os.path.join(BASE, "exampaper.env")
    if not os.path.exists(p):
        return
    with open(p, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and v:
                os.environ.setdefault(k, v)
    if os.environ.get("ANTHROPIC_API_KEY"):
        os.environ.setdefault("EXAMPAPER_USE_REAL_AI", "1")


_load_env()

from flask import Flask, redirect  # noqa: E402

from exam_paper import exam_bp, init_exam_db, check_lan_pin  # noqa: E402
from auto_paper import auto_bp  # noqa: E402


def _lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


app = Flask(__name__, static_folder=os.path.join(BASE, "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024 * 1024  # phone ki photos ke liye

init_exam_db()
app.register_blueprint(exam_bp)
app.register_blueprint(auto_bp)

try:  # paper_export: font / paper size / 2-up / Word (optional, na ho to app waisa hi chalega)
    from paper_export import export_bp
    app.register_blueprint(export_bp)
except Exception as _e:
    print("paper_export load nahi hua:", _e)

# Login (Admin/Teacher). Ye na chale to app start hi nahi hoti, taaki bina login ke na khule.
from paper_auth import install_auth  # noqa: E402
install_auth(app)
from paper_license import install_license  # noqa: E402
if os.environ.get("EXAMPAPER_ONLINE", "0") != "1":
    install_license(app)  # demo (ek session free) + full license. ONLINE me account-wise plan (account_db) chalta hai
from paper_admin import install_admin  # noqa: E402
install_admin(app)  # school info + backup


@app.before_request
def _lan_guard():
    return check_lan_pin()


@app.route("/")
def index():
    return redirect("/auto/")


if __name__ == "__main__":
    port = int(os.environ.get("EXAMPAPER_PORT", "5055"))
    lan = os.environ.get("EXAMPAPER_LAN") == "1"
    if lan:
        link = "http://%s:%d/" % (_lan_ip(), port)
        print("\n  PHONE me ye kholein (PC aur phone same WiFi par hon):\n  %s\n" % link)
        try:
            with open(os.path.join(BASE, "phone_link.txt"), "w") as fh:
                fh.write(link)
        except OSError:
            pass
    elif os.environ.get("EXAMPAPER_NOBROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:%d/auto/" % port)).start()
    if os.environ.get("EXAMPAPER_ONLINE", "0") == "1":
        try:  # public chalane ke liye waitress (ek saath kai log); na ho to Flask ka server
            from waitress import serve
            serve(app, host=os.environ.get("EXAMPAPER_HOST", "127.0.0.1"), port=port,
                  threads=int(os.environ.get("EXAMPAPER_THREADS", "8")), max_request_body_size=40 * 1024 * 1024)
            sys.exit(0)
        except ImportError:
            print("waitress nahi mila (pip install waitress). Abhi Flask ke server se chal raha hai.")
    app.run(host="0.0.0.0" if lan else "127.0.0.1", port=port, debug=False)
