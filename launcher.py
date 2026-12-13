# -*- coding: utf-8 -*-
"""
ExamPaperPro - icon par double-click karne wala launcher.
Server chalata hai, browser kholta hai, aur ek chhoti window dikhata hai (Browser kholein / Band karein).
Pehli baar: browser mein Admin banane ka page khulta hai, phir Settings mein AI key.
Errors exampaper.log mein jate hain (console nahi dikhta).
"""
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser


def _base():
    return os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))


BASE = _base()
os.chdir(BASE)
os.environ["EXAMPAPER_NOBROWSER"] = "1"


def _neutral_defaults():
    """Naye school ke PC par exam_paper.py ke Mahadev wale default na dikhein. env file mein jo ho wahi chalega."""
    present = set()
    try:
        with open(os.path.join(BASE, "exampaper.env"), encoding="utf-8-sig") as fh:
            for line in fh:
                if "=" in line and not line.lstrip().startswith("#"):
                    present.add(line.split("=", 1)[0].strip())
    except OSError:
        pass
    from datetime import date
    t = date.today()
    y = t.year if t.month >= 4 else t.year - 1
    for k, v in (("EXAMPAPER_SCHOOL_NAME", ""), ("EXAMPAPER_SCHOOL_ADDRESS", ""), ("EXAMPAPER_SCHOOL_MOTTO", ""),
                 ("EXAMPAPER_SCHOOL_CODE", ""), ("EXAMPAPER_ACADEMIC_YEAR", "%d-%02d" % (y, (y + 1) % 100))):
        if k not in present and k not in os.environ:
            os.environ[k] = v


_neutral_defaults()
LOG = os.path.join(BASE, "exampaper.log")
if getattr(sys, "frozen", False):                   # console=False: print/log file mein jaye
    try:
        sys.stdout = sys.stderr = open(LOG, "a", encoding="utf-8", buffering=1)
    except OSError:
        pass


def _port_open(port):
    s = socket.socket()
    s.settimeout(0.4)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def _is_our_app(port):
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/login" % port, timeout=2).read(200)
        return True
    except Exception:
        return False


def _error_box(text):
    try:
        import tkinter
        from tkinter import messagebox
        r = tkinter.Tk()
        r.withdraw()
        messagebox.showerror("Exam Paper Pro", text)
        r.destroy()
    except Exception:
        pass


def main():
    try:
        import paper_app                                  # app + env + login + blueprints
        from werkzeug.serving import make_server
    except Exception as e:                                # noqa: BLE001
        import traceback
        traceback.print_exc()
        _error_box("App start nahi hui:\n%s\n\nDetail: exampaper.log" % e)
        return 1

    port = int(os.environ.get("EXAMPAPER_PORT", "5055"))
    lan = os.environ.get("EXAMPAPER_LAN", "1") == "1"     # phone/WiFi par chalane ke liye (login lagta hai)
    if _port_open(port):
        if _is_our_app(port):                             # pehle se chal rahi hai: bas browser kholo
            webbrowser.open("http://127.0.0.1:%d/auto/" % port)
            return 0
        for p in range(port + 1, port + 20):
            if not _port_open(p):
                port = p
                break
    try:
        srv = make_server("0.0.0.0" if lan else "127.0.0.1", port, paper_app.app, threaded=True)
    except OSError as e:
        _error_box("Port %d busy hai (%s). Computer restart karke dobara kholein." % (port, e))
        return 1
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    pc_link = "http://127.0.0.1:%d/" % port
    phone_link = "http://%s:%d/" % (paper_app._lan_ip(), port) if lan else ""
    try:
        with open(os.path.join(BASE, "phone_link.txt"), "w") as fh:
            fh.write(phone_link or pc_link)
    except OSError:
        pass
    print("Exam Paper Pro chal raha hai:", pc_link, phone_link)
    if os.environ.get("EXAMPAPER_HEADLESS") != "1":
        webbrowser.open(pc_link + "auto/")

    if os.environ.get("EXAMPAPER_HEADLESS") == "1":       # test / bina screen
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            return 0
    try:
        import tkinter as tk
        from tkinter import messagebox
    except Exception:
        while True:
            time.sleep(3600)

    root = tk.Tk()
    root.title("Exam Paper Pro")
    root.geometry("430x230")
    root.resizable(False, False)
    tk.Label(root, text="Exam Paper Pro chal raha hai", font=("Segoe UI", 13, "bold"), fg="#1b5e5a").pack(pady=(14, 4))
    tk.Label(root, text="Is window ko band na karein (minimize kar sakte hain).", font=("Segoe UI", 9)).pack()
    tk.Label(root, text="Is computer par:", anchor="w", font=("Segoe UI", 9)).pack(fill="x", padx=18, pady=(12, 0))
    e1 = tk.Entry(root, font=("Consolas", 10))
    e1.insert(0, pc_link)
    e1.configure(state="readonly")
    e1.pack(fill="x", padx=18)
    if phone_link:
        tk.Label(root, text="Phone par (usi WiFi se):", anchor="w", font=("Segoe UI", 9)).pack(fill="x", padx=18, pady=(8, 0))
        e2 = tk.Entry(root, font=("Consolas", 10))
        e2.insert(0, phone_link)
        e2.configure(state="readonly")
        e2.pack(fill="x", padx=18)
    bar = tk.Frame(root)
    bar.pack(pady=14)

    def stop():
        if messagebox.askyesno("Exam Paper Pro", "Band karein? Phir phone ya browser se nahi khulega."):
            try:
                srv.shutdown()
            except Exception:
                pass
            root.destroy()

    tk.Button(bar, text="Browser kholein", width=16, command=lambda: webbrowser.open(pc_link + "auto/")).pack(side="left", padx=6)
    tk.Button(bar, text="Band karein", width=16, command=stop).pack(side="left", padx=6)
    root.protocol("WM_DELETE_WINDOW", stop)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
