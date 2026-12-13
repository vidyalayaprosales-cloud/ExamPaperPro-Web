# -*- coding: utf-8 -*-
"""model_speed.py - har Gemini flash model ki asli speed napta hai (ek chhota sawal bhej kar).
Key exampaper.env se padhta hai, kahin print nahi karta. Chalane ke liye:  python model_speed.py
Har model 2 tarah se: 'normal' aur 'thinking kam'. Sab ek saath chalte hain, 70 second ke andar khatam."""
import json, os, re, sys, threading, time, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
def read_key():
    for name in ("exampaper.env", ".env"):
        p = os.path.join(HERE, name)
        if os.path.exists(p):
            for line in open(p, encoding="utf-8", errors="ignore"):
                m = re.match(r"\s*GEMINI_API_KEY\s*=\s*(.+?)\s*$", line)
                if m:
                    return m.group(1).strip().strip('"').strip("'")
    return os.environ.get("GEMINI_API_KEY", "")

KEY = read_key()
if not KEY:
    print("GEMINI_API_KEY nahi mili (exampaper.env mein honi chahiye)."); sys.exit(1)

BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash",
          "gemini-3.5-flash", "gemini-2.5-flash", "gemini-3-flash-preview"]
PROMPT = "Ek chhota Hindi sawal banao: 2+2 kitna hota hai? Sirf sawal aur jawab, ek line mein."

def variants(model):
    out = [("normal", {})]
    if model.startswith("gemini-2.5"):
        out.append(("thinking band", {"thinkingConfig": {"thinkingBudget": 0}}))
    else:
        out.append(("thinking kam", {"thinkingConfig": {"thinkingLevel": "minimal"}}))
    return out

results = {}
def run(model, label, extra):
    body = {"contents": [{"parts": [{"text": PROMPT}]}],
            "generationConfig": dict({"maxOutputTokens": 512, "temperature": 0.2}, **extra)}
    req = urllib.request.Request("%s/models/%s:generateContent" % (BASE, model),
                                 data=json.dumps(body).encode("utf-8"),
                                 headers={"content-type": "application/json", "x-goog-api-key": KEY}, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=65) as r:
            js = json.loads(r.read().decode("utf-8"))
        um = js.get("usageMetadata", {})
        results[(model, label)] = "%.1f sec | soch-token: %s" % (time.time() - t0, um.get("thoughtsTokenCount", 0))
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")[:70]
        except Exception:
            msg = ""
        results[(model, label)] = "ERROR %s (%.1f sec) %s" % (e.code, time.time() - t0, msg)
    except Exception as e:
        results[(model, label)] = "FAIL %s (%.1f sec)" % (type(e).__name__, time.time() - t0)

ths = []
for m in MODELS:
    for label, extra in variants(m):
        t = threading.Thread(target=run, args=(m, label, extra)); t.start(); ths.append(t)
print("Test chal raha hai... (60-70 second lagenge)")
for t in ths: t.join()
print()
for m in MODELS:
    for label, _ in variants(m):
        print("%-24s %-14s %s" % (m, label, results.get((m, label), "?")))
