# -*- coding: utf-8 -*-
"""
paper_wait.py - Photo se Paper / Scan ke 30-60 second ke wait mein screen par messages + VidyalayaPro card.
exam_paper.py aur auto_paper.py ko chheda nahi gaya: ye page ke HTML mein overlay jod deta hai (after_request).
Overlay tabhi dikhta hai jab user ne photo chuni ho aur form submit kare. Result aate hi page badal jata hai.
Hide karne ke liye exampaper.env mein:  EXAMPAPER_NO_PROMO=1  (messages rahenge, VidyalayaPro card nahi).
"""
import os
from html import escape

from flask import request, session

_PATHS = ("/auto", "/papers/scan")

_CSS = """<style data-ep-wait-css="1">
#epw{display:none;position:fixed;inset:0;z-index:99999;overflow:auto;align-items:center;justify-content:center;
padding:14px;box-sizing:border-box;background:radial-gradient(circle at 20% 10%,#1b6b66 0,#0f3f3c 45%,#082826 100%)}
#epw .epw-box{background:#fff;border-radius:18px;max-width:560px;width:100%;padding:22px 22px 20px;
box-shadow:0 18px 50px rgba(0,0,0,.45);margin:auto;box-sizing:border-box}
#epw h2{margin:0 0 14px;font-size:1.3rem;color:#0f3f3c;display:flex;align-items:center;gap:12px}
#epw .epw-spin{flex:0 0 auto;width:26px;height:26px;border-radius:50%;border:3px solid #cfe3e0;
border-top-color:#1b5e5a;animation:epwspin 0.9s linear infinite}
@keyframes epwspin{to{transform:rotate(360deg)}}
#epw .epw-bar{height:10px;background:#e8f1f0;border-radius:8px;overflow:hidden}
#epw .epw-bar i{display:block;height:100%;width:4%;border-radius:8px;
background:linear-gradient(90deg,#1b5e5a,#25d366,#1b5e5a);background-size:200% 100%;
animation:epwfill 60s cubic-bezier(.15,.6,.3,1) forwards,epwshine 1.6s linear infinite}
@keyframes epwfill{from{width:4%}to{width:92%}}
@keyframes epwshine{from{background-position:200% 0}to{background-position:0 0}}
#epw .epw-msg{margin:14px 0 2px;font-size:1.05rem;font-weight:600;color:#1d2433;min-height:1.6em;transition:opacity .35s}
#epw .epw-note{margin:0 0 4px;font-size:.88rem;color:#667085}
#epw .epw-vp{margin-top:16px;border-radius:14px;overflow:hidden;border:1px solid #cfe3e0;background:#f7fbfa}
#epw .epw-vp-top{padding:14px 16px;color:#fff;background:linear-gradient(120deg,#0f3f3c,#1b7a73)}
#epw .epw-vp-top small{display:block;font-size:.78rem;letter-spacing:.06em;text-transform:uppercase;opacity:.8}
#epw .epw-vp-h{font-size:1.15rem;font-weight:700;margin-top:2px}
#epw .epw-vp-body{padding:14px 16px 16px}
#epw .epw-vp p{margin:0 0 10px;font-size:.96rem;color:#1d2433;line-height:1.45}
#epw .epw-feat{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin:12px 0}
@media(max-width:440px){#epw .epw-feat{grid-template-columns:repeat(3,1fr)}}
#epw .epw-feat div{background:#fff;border:1px solid #dbe9e7;border-radius:10px;padding:10px 2px;text-align:center;
font-size:.74rem;font-weight:600;color:#0f3f3c}
#epw .epw-feat b{display:block;font-size:1.5rem;line-height:1.2;margin-bottom:2px;font-weight:400}
#epw .epw-badge{display:inline-block;background:#fff4cc;color:#7a5200;border:1px solid #f0d27a;border-radius:20px;
padding:6px 14px;font-weight:700;font-size:.92rem}
#epw .epw-tip{margin:12px 0 0;font-size:.92rem;color:#475467;min-height:1.4em;transition:opacity .35s}
#epw .epw-btns{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
#epw .epw-btns a{flex:1 1 200px;text-align:center;text-decoration:none;border-radius:10px;padding:14px 14px;
font-weight:700;font-size:1rem;box-shadow:0 3px 10px rgba(0,0,0,.18)}
#epw .epw-b1{background:#1b5e5a;color:#fff}
#epw .epw-b2{background:#25d366;color:#073b1d}
</style>"""

_HTML = """<div id="epw" data-ep-wait="1" role="status" aria-live="polite"><div class="epw-box">
<h2><span class="epw-spin"></span>Aapka paper ban raha hai</h2>
<div class="epw-bar"><i></i></div>
<p class="epw-msg" id="epw-msg">Photo padh rahe hain...</p>
<p class="epw-note">Isme 30-60 second lagte hain. Is page ko band na karein.</p>
@@PROMO@@
</div></div>"""

_PROMO = """<div class="epw-vp">
<div class="epw-vp-top"><small>Paper banne tak ek kaam ki baat</small>
<div class="epw-vp-h">School ka poora kaam ek software mein: VidyalayaPro</div></div>
<div class="epw-vp-body">
<p>Sirf ek baar student ki entry karein, baaki sab apne aap ready.</p>
<div class="epw-feat">
<div><b>&#129706;</b>I-Card</div>
<div><b>&#127903;</b>Admit Card</div>
<div><b>&#128221;</b>Marksheet</div>
<div><b>&#127891;</b>Certificate</div>
<div><b>&#128176;</b>Fees</div>
</div>
<span class="epw-badge">Ek baar ka paisa, koi yearly fee nahi</span>
<p class="epw-tip" id="epw-tip"></p>
<div class="epw-btns">
<a class="epw-b1" href="@@SITE@@" target="_blank" rel="noopener noreferrer">VidyalayaPro ki jaankari dekhein</a>
<a class="epw-b2" href="@@WA@@" target="_blank" rel="noopener noreferrer">WhatsApp par demo maangein</a>
</div></div></div>"""

_JS = """<script data-ep-wait-js="1">(function(){
var f=document.querySelector('form[enctype="multipart/form-data"]'),o=document.getElementById('epw');
if(!f||!o)return;
var msgs=["Photo padh rahe hain...","Sawal pehchaan rahe hain...","Hindi aur English alag kar rahe hain...",
"Naye sawal taiyar ho rahe hain...","Paper ka format laga rahe hain...","Bas thoda intezaar, paper lagbhag taiyar hai..."];
var tips=["Fees ki receipt aur baaki ka hisaab apne aap.","Admit card aur marksheet kuch hi second mein.",
"Student ka certificate ek click mein ready.","Ek baar entry, har jagah wahi data."];
var m=document.getElementById('epw-msg'),t=document.getElementById('epw-tip'),a=0,b=0,i1=null,i2=null;
function swap(el,txt){el.style.opacity=0;setTimeout(function(){el.textContent=txt;el.style.opacity=1;},350);}
function hasFile(){var x=f.querySelectorAll('input[type=file]');
for(var k=0;k<x.length;k++){if(x[k].files&&x[k].files.length)return true;}return false;}
function stop(){clearInterval(i1);clearInterval(i2);o.style.display='none';document.body.style.overflow='';}
f.addEventListener('submit',function(){
if(!hasFile())return;
o.style.display='flex';document.body.style.overflow='hidden';
a=0;b=0;m.textContent=msgs[0];if(t){t.textContent=tips[0];}
i1=setInterval(function(){if(a<msgs.length-1){a++;swap(m,msgs[a]);}},5500);
if(t){i2=setInterval(function(){b=(b+1)%tips.length;swap(t,tips[b]);},6000);}
});
window.addEventListener('pageshow',function(e){if(e.persisted){stop();}});
})();</script>"""


def _snippet():
    promo = ""
    if os.environ.get("EXAMPAPER_NO_PROMO") != "1":
        import paper_license as pl                       # VP_SITE aur WhatsApp link wahi jo License page par hai
        promo = _PROMO.replace("@@SITE@@", escape(pl.VP_SITE, quote=True)).replace("@@WA@@", escape(pl._VP_WA, quote=True))
    return _CSS + _HTML.replace("@@PROMO@@", promo) + _JS


def _inject(resp):
    try:
        if resp.status_code != 200 or resp.mimetype != "text/html" or not session.get("uid"):
            return resp
        if request.path.rstrip("/") not in _PATHS:
            return resp
        html = resp.get_data(as_text=True)
        if "</body>" not in html or "data-ep-wait" in html or 'enctype="multipart/form-data"' not in html:
            return resp
        resp.set_data(html.replace("</body>", _snippet() + "</body>", 1))
    except Exception:                    # noqa: BLE001
        pass
    return resp


def install_wait(app):
    app.after_request(_inject)
