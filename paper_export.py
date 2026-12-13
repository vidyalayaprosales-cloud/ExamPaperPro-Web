# -*- coding: utf-8 -*-
"""
paper_export.py - ExamPaperPro ke liye Print Options + Word export
===================================================================
exam_paper.py ko BILKUL nahi chheda gaya. Ye alag blueprint hai jo:

  1. Print page (/papers/paper/<id>/print) ke upar "Print Options" bar jodta hai:
       - Font chunna (Mangal, Nirmala UI, Kokila, Aparajita, Utsaah, Noto, Times, Arial, Calibri)
       - Text size (chhota / normal / bada)
       - Paper size (A4, A5, B5, Letter, Legal, Foolscap)
       - Layout: 1 paper  YA  landscape sheet par 2 copy side-by-side (kaatkar do paper)
     Ye sab browser mein hi lagta hai, isliye PDF ya Print dono mein wahi dikhta hai.
  2. Word (.docx) download:  /papers/paper/<id>/word
     (WPS, LibreOffice, Google Docs mein bhi khulta hai)
  3. AI Gateway (key ka masla hamesha ke liye kam karne ke liye):
       - Scan aur "Photo se Paper" dono ek hi jagah se AI bulate hain
       - Key sirf exampaper.env se padhi jati hai (har baar fresh, restart nahi chahiye)
       - Gemini ka model apne aap dhundta hai (purane model band ho jayein to bhi chalta hai)
       - Error saaf Hinglish mein batata hai (key galat / model nahi mila / limit khatam)
       - Kruti Dev 010: font dropdown mein (krutidev.py saath mein rakhein)
       - Check karne ka page:  /papers/ai-status  (sirf jab exampaper.env mein EXAMPAPER_SHOW_AI_STATUS=1 ho;
         customer ke PC par ye line mat daalna, wahan page 404 rahega)

Chalane ke liye ek baar:   pip install python-docx
Register (paper_app.py mein):
    from paper_export import export_bp
    app.register_blueprint(export_bp)
"""
import io
import os
import re

from flask import Blueprint, abort, jsonify, request, send_file

import exam_paper as ep

export_bp = Blueprint("paper_export", __name__, url_prefix="/papers")

PAPERS_MM = {"a4": (210, 297), "a5": (148, 210), "b5": (176, 250),
             "letter": (215.9, 279.4), "legal": (215.9, 355.6), "foolscap": (215.9, 330.2)}
FONTS = ["Mangal", "Nirmala UI", "Kokila", "Aparajita", "Utsaah",
         "Noto Sans Devanagari", "Noto Serif Devanagari",
         "Times New Roman", "Arial", "Calibri"]
KD_FONT = "Kruti Dev 010"
KD_FONT2 = "Kruti Dev 021"          # 010 jaisa hi keyboard-layout; school ke Word mein aksar 021 hota hai
KD_FONTS = (KD_FONT, KD_FONT2)
try:
    import krutidev as _kd          # krutidev.py na ho to Kruti Dev option chhup jata hai
except Exception:
    _kd = None
if _kd is not None:
    FONTS.extend(KD_FONTS)


@export_bp.before_request
def _guard():
    return ep.check_lan_pin()


# --------------------------------------------------------------------------
# 1) Print page par Options bar (HTML inject)
# --------------------------------------------------------------------------
PANEL = """
<style>
#ep-opt{font:13px/1.4 "Segoe UI",Arial,sans-serif;background:#eef5f4;border-bottom:1px solid #b9d3d0;padding:8px 12px;color:#123}
#ep-opt .eo-row{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;justify-content:center}
#ep-opt label{display:flex;gap:5px;align-items:center;font-weight:600}
#ep-opt select{padding:4px 6px;border:1px solid #8fb3af;border-radius:4px;font:inherit;background:#fff}
#ep-opt button{padding:6px 12px;background:#fff;color:#1b5e5a;border:1px solid #1b5e5a;border-radius:4px;font:inherit;font-weight:600;cursor:pointer}
#ep-opt button:hover{background:#1b5e5a;color:#fff}
#eo-msg{text-align:center;color:#9a3412;font-weight:600;margin-top:4px;min-height:1px}
#eo-tip{text-align:center;color:#456;font-size:12px;margin-top:3px}
@media print{#ep-opt{display:none !important}}
</style>
<div id="ep-opt">
 <div class="eo-row">
  <b>Print Options</b>
  <label>Font <select id="eo-font">__FONT_OPTIONS__</select></label>
  <label>Text size <select id="eo-size">
    <option value="0.9">Chhota</option><option value="1" selected>Normal</option>
    <option value="1.1">Bada</option><option value="1.2">Bahut bada</option></select></label>
  <label>Paper <select id="eo-paper">
    <option value="a4">A4</option><option value="a5">A5</option><option value="b5">B5</option>
    <option value="letter">Letter</option><option value="legal">Legal</option>
    <option value="foolscap">Foolscap</option></select></label>
  <label>Line gap <select id="eo-gap">
    <option value="1">Normal</option><option value="0.7">Kam</option><option value="0.4">Bahut kam</option></select></label>
  <label>Layout <select id="eo-layout">
    <option value="1">1 paper (seedha)</option>
    <option value="2">Landscape: 2 copy side-by-side</option></select></label>
  <label>School header <select id="eo-hdr"><option value="1">Dikhao</option><option value="0">Chhupao (letterhead par)</option></select></label>
  <button id="eo-word" type="button">Word (.docx) download</button>
 </div>
 <div id="eo-msg"></div>
 <div id="eo-kd" style="display:none;text-align:center;color:#1b5e5a;font-size:12px;margin-top:3px">Kruti Dev mode: edit band hai (sirf print/Word ke liye). Edit karna ho to pehle koi aur font chunein. School PC par Kruti Dev 010 font installed hona chahiye.</div>
 <div id="eo-tip">Print dialog mein Margins "Default" aur Scale "100%" rakhein. Paper size aur orientation apne aap lag jate hain.</div>
</div>
"""

SCRIPT = r"""
<script>
(function(){
var MM=3.7795275591;
var PAPERS={a4:[210,297],a5:[148,210],b5:[176,250],letter:[215.9,279.4],legal:[215.9,355.6],foolscap:[215.9,330.2]};
var DEF={font:"Mangal",size:"1",paper:"a4",layout:"1",gap:"1",hdr:"__HDR_DEFAULT__"};
var st={};
try{st=JSON.parse(localStorage.getItem("ep_layout")||"{}")}catch(e){st={}}
for(var k in DEF){if(!st[k])st[k]=DEF[k];}
try{var hh=localStorage.getItem("ep_hdr");st.hdr=(hh==="0"||hh==="1")?hh:DEF.hdr;}catch(e){st.hdr=DEF.hdr;}
function $(id){return document.getElementById(id);}
var orig=document.querySelector(".sheet");
if(!orig||!$("eo-font"))return;
var fontStyle=document.createElement("style");document.head.appendChild(fontStyle);
var pageStyle=document.createElement("style");document.head.appendChild(pageStyle);
var wrap=null,cl=null,c1=null,c2=null,halfW=0,availH=0,tmr=null;

function save(){try{localStorage.setItem("ep_layout",JSON.stringify(st))}catch(e){}}
function msg(t){$("eo-msg").textContent=t||"";}
function sf(){return parseFloat(st.size)||1;}

function unwrap(){
  if(wrap){wrap.parentNode.insertBefore(orig,wrap);wrap.parentNode.removeChild(wrap);}
  wrap=cl=c1=c2=null;
  orig.removeAttribute("style");
}
var KDS=["Kruti Dev 010","Kruti Dev 021"],kdNodes=[],kdEditable=[],tok=0;
function isKD(){return KDS.indexOf(st.font)>=0;}
var BASEURL=location.pathname.replace(/\/paper\/\d+\/print.*$/,"");
function applyFont(){
  var kd='.sheet .ep-kd{font-family:"'+(isKD()?st.font:"Kruti Dev 010")+'" !important;font-size:1.2em}.sheet .ep-kd-en{font-family:"Times New Roman",serif !important}';
  if(isKD()){
    fontStyle.textContent='.sheet,.sheet *{font-family:"Times New Roman",serif !important}'+kd;
  }else{
    fontStyle.textContent='.sheet,.sheet *{font-family:"'+st.font+'","Noto Serif Devanagari","Mangal","Nirmala UI","Times New Roman",serif !important}'+kd;
  }
}
var gapStyle=document.createElement("style");document.head.appendChild(gapStyle);
function applyGap(){
  var g=st.gap;
  if(g==="0.7"){gapStyle.textContent=".sheet .q{margin:3pt 0 !important}.sheet .q .t{line-height:1.25 !important}.sheet .sec{margin-top:6pt !important}.sheet .ins{line-height:1.25 !important}";}
  else if(g==="0.4"){gapStyle.textContent=".sheet .q{margin:1pt 0 !important}.sheet .q .t{line-height:1.1 !important}.sheet .sec{margin-top:3pt !important}.sheet .ins{line-height:1.15 !important}.sheet .stu{margin:3pt 0 !important}";}
  else{gapStyle.textContent="";}
}
function kdRevert(){
  kdNodes.forEach(function(r){if(r.wrap.parentNode)r.wrap.parentNode.replaceChild(r.node,r.wrap);});
  kdNodes=[];
  kdEditable.forEach(function(e){e.setAttribute("contenteditable","true");});
  kdEditable=[];
}
function kdConvert(my,done){
  var w=document.createTreeWalker(orig,NodeFilter.SHOW_TEXT,null),nodes=[],n;
  while((n=w.nextNode())){if(/[\u0900-\u097F]/.test(n.nodeValue))nodes.push(n);}
  if(!nodes.length){done();return;}
  fetch(BASEURL+"/kruti",{method:"POST",headers:{"content-type":"application/json"},
    body:JSON.stringify({texts:nodes.map(function(x){return x.nodeValue;})})})
  .then(function(r){if(!r.ok)throw new Error(r.status);return r.json();})
  .then(function(j){
    if(my!==tok)return;
    var ed=orig.querySelectorAll('[contenteditable="true"]');
    for(var i=0;i<ed.length;i++){kdEditable.push(ed[i]);ed[i].setAttribute("contenteditable","false");}
    nodes.forEach(function(node,i){
      var wrap=document.createElement("span");wrap.setAttribute("data-kd","1");
      j.runs[i].forEach(function(seg){
        var s=document.createElement("span");s.className=seg[1]?"ep-kd":"ep-kd-en";s.textContent=seg[0];wrap.appendChild(s);
      });
      node.parentNode.replaceChild(wrap,node);
      kdNodes.push({node:node,wrap:wrap});
    });
    done();
  })
  .catch(function(){
    if(my!==tok)return;
    msg("Kruti Dev convert nahi ho paya. Dusra font chunein ya dobara try karein.");
    st.font="Mangal";$("eo-font").value="Mangal";save();applyFont();done();
  });
}
function single(d){
  pageStyle.textContent="@page{size:"+d[0]+"mm "+d[1]+"mm;margin:10mm 10mm 8mm 10mm}";
  var z=sf();
  orig.style.zoom=z;
  orig.style.maxWidth=((d[0]-20)/z)+"mm";
}
function setScale(x){
  [orig,cl].forEach(function(e){
    e.style.maxWidth="none";e.style.margin="0";
    e.style.width=(halfW/x)+"px";
    e.style.transform="scale("+x+")";e.style.transformOrigin="0 0";
  });
}
function fit(){
  if(!wrap)return;
  var s=Math.min(1,sf()),ok=false;
  for(;s>=0.45;s-=0.02){
    setScale(s);
    if(Math.max(orig.offsetHeight,cl.offsetHeight)*s<=availH){ok=true;break;}
  }
  var h=Math.max(orig.offsetHeight,cl.offsetHeight)*s;
  c1.style.height=c2.style.height=h+"px";
  msg(ok?"":"Paper lamba hai, ek page mein nahi aa raha. 'Text size' chhota karein ya Layout '1 paper' chunein.");
}
function prepClone(n){
  var l=n.querySelectorAll("[data-pqid]");
  for(var i=0;i<l.length;i++){
    var e=l[i];e.setAttribute("data-c",e.getAttribute("data-pqid"));
    e.removeAttribute("data-pqid");e.removeAttribute("contenteditable");e.removeAttribute("oninput");
  }
}
function twoUp(d){
  var pw=d[1],ph=d[0],m=8,gap=6;
  pageStyle.textContent="@page{size:"+pw+"mm "+ph+"mm;margin:"+m+"mm}";
  halfW=((pw-2*m-gap)/2)*MM;availH=(ph-2*m)*MM-8;
  wrap=document.createElement("div");
  wrap.style.cssText="display:flex;gap:"+gap+"mm;align-items:flex-start;width:"+(pw-2*m)+"mm;margin:0 auto";
  c1=document.createElement("div");c2=document.createElement("div");
  [c1,c2].forEach(function(c){c.style.cssText="width:"+halfW+"px;overflow:hidden;position:relative;flex:none;box-sizing:border-box";});
  c1.style.borderRight="1px dashed #666";
  cl=orig.cloneNode(true);prepClone(cl);
  orig.parentNode.insertBefore(wrap,orig);
  c1.appendChild(orig);c2.appendChild(cl);
  wrap.appendChild(c1);wrap.appendChild(c2);
  fit();
}
function applyHdr(){
  var s=$("ep-hdr-css");if(!s){s=document.createElement("style");s.id="ep-hdr-css";document.head.appendChild(s);}
  s.textContent=(st.hdr==="0")?".head,.fschool{display:none!important}":"";
}
function apply(){
  var my=++tok;
  applyFont();applyGap();applyHdr();unwrap();kdRevert();msg("");
  var d=PAPERS[st.paper]||PAPERS.a4;
  $("eo-kd").style.display=(isKD())?"block":"none";
  var go=function(){if(my!==tok)return;if(st.layout==="2")twoUp(d);else single(d);};
  if(isKD())kdConvert(my,go);else go();
}

$("eo-font").value=st.font;$("eo-size").value=st.size;
$("eo-paper").value=st.paper;$("eo-layout").value=st.layout;$("eo-gap").value=st.gap;$("eo-hdr").value=st.hdr;
if(!$("eo-font").value){st.font="Mangal";$("eo-font").value="Mangal";}
["font","size","paper","layout","gap"].forEach(function(k){
  $("eo-"+k).addEventListener("change",function(){st[k]=this.value;save();apply();});
});
$("eo-hdr").addEventListener("change",function(){st.hdr=this.value;try{localStorage.setItem("ep_hdr",this.value);}catch(e){}apply();});
$("eo-word").addEventListener("click",function(){
  var q=new URLSearchParams(location.search);
  var p=new URLSearchParams({key:q.get("key")||"",font:st.font,size:st.size,paper:st.paper,gap:st.gap,hdr:st.hdr,twoup:st.layout==="2"?"1":"0"});
  location.href=location.pathname.replace(/\/print$/,"/word")+"?"+p.toString();
});
orig.addEventListener("input",function(e){
  if(!wrap)return;
  var t=e.target,id=t.getAttribute&&t.getAttribute("data-pqid");
  if(!id)return;
  var c=wrap.querySelector('[data-c="'+id+'"]');
  if(c)c.textContent=t.innerText;
  clearTimeout(tmr);tmr=setTimeout(fit,400);
});
window.addEventListener("beforeprint",function(){if(wrap)fit();});
apply();
if(document.fonts&&document.fonts.ready){document.fonts.ready.then(function(){if(wrap)fit();});}
})();
</script>
"""


def _hdr_default():
    """PC version me hamesha dikhao. ONLINE me jab tak account ne school ki jaankari save nahi ki, header chhupa rahe."""
    try:
        import account_db as _ad
        if _ad.online() and not _ad.has_school_info():
            return "0"
    except Exception:
        pass
    return "1"


def _panel_html():
    opts = "".join('<option value="%s">%s</option>' % (f, f + (" (purana font)" if f in KD_FONTS else "")) for f in FONTS)
    return PANEL.replace("__FONT_OPTIONS__", opts)


@export_bp.after_app_request
def _inject(resp):
    """Sirf print page par Print Options jodta hai. Koi gadbad ho to page jaisa tha waisa hi rehta hai."""
    try:
        if request.endpoint != "exam_paper.paper_print":
            return resp
        if resp.status_code != 200 or resp.mimetype != "text/html":
            return resp
        html = resp.get_data(as_text=True)
        if "ep-opt" in html or "</body>" not in html:
            return resp
        marker = '<div class="sheet">'
        panel = _panel_html()
        if marker in html:
            html = html.replace(marker, panel + marker, 1)
        else:
            html = html.replace("</body>", panel + "</body>", 1)
        idx = html.rfind("</body>")
        html = html[:idx] + SCRIPT.replace("__HDR_DEFAULT__", _hdr_default()) + html[idx:]
        resp.set_data(html)
    except Exception:
        pass
    return resp


@export_bp.route("/kruti", methods=["POST"])
def kruti_convert():
    """Print page ka Hindi text Kruti Dev code mein badal kar lautata hai."""
    if _kd is None:
        abort(404)
    data = request.get_json(silent=True) or {}
    texts = data.get("texts")
    if not isinstance(texts, list) or len(texts) > 800:
        abort(400)
    return jsonify({"runs": [[[s, bool(k)] for s, k in _kd.split_runs(str(t)[:5000])] for t in texts]})


# --------------------------------------------------------------------------
# 2) Word (.docx)
# --------------------------------------------------------------------------
def _safe_name(s):
    return re.sub(r"[^\w\u0900-\u097F\-]+", "_", s or "").strip("_") or "paper"


@export_bp.route("/paper/<int:pid>/word")
def paper_word(pid):
    try:  # ONLINE: Word sirf paid / unlimited plan me
        import account_db as _ad
        if _ad.online() and not _ad.plan_info()["word_ok"]:
            return ep._back(pid, "Word download paid plan me milta hai. Upar menu me 'Plan' dekhein.", err=True)
    except ImportError:
        pass
    try:
        from docx import Document
        from docx.enum.section import WD_ORIENT
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Mm, Pt, RGBColor
    except ImportError:
        return ep._back(pid, "Word export ke liye CMD mein ek baar chalayein: pip install python-docx", err=True)

    con = ep.db()
    p, sections, total = ep._load_paper(con, pid)
    con.close()
    _ln = getattr(ep, "_locked_school", lambda: None)()
    if _ln:
        p["school_name"] = _ln
    if p["status"] != "approved":
        return ep._back(pid, "Word se pehle paper approve karein.", err=True)

    key = bool(request.args.get("key"))
    font = request.args.get("font", "Mangal")
    if font not in FONTS:
        font = "Mangal"
    try:
        factor = min(1.3, max(0.8, float(request.args.get("size", "1"))))
    except ValueError:
        factor = 1.0
    try:
        gap = min(1.0, max(0.3, float(request.args.get("gap", "1"))))
    except ValueError:
        gap = 1.0
    line_mult = 1.0 if gap >= 0.99 else (0.9 if gap >= 0.6 else 0.8)
    paper = request.args.get("paper", "a4")
    pw, ph = PAPERS_MM.get(paper, PAPERS_MM["a4"])
    twoup = request.args.get("twoup") == "1"
    show_hdr = request.args.get("hdr", "1") != "0"   # "0" = school header (logo/naam/pata/motto/session) na chhape (letterhead)
    base = 11.0 * factor * (0.85 if twoup else 1.0)

    # ---------- chhote helpers ----------
    use_kd = (font in KD_FONTS and _kd is not None)
    base_font = "Times New Roman" if use_kd else font

    def set_font(run, size, bold=False, italic=False, color=None, name=None):
        name = name or base_font
        run.font.name = name
        rpr = run._element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), name)
        run.font.size = Pt(size)
        run.font.bold = bold or None
        run.font.italic = italic or None
        if color:
            run.font.color.rgb = RGBColor.from_string(color)
        # Hindi (complex script) ke liye size aur bold alag se
        sz = rpr.find(qn("w:sz"))
        if sz is not None and rpr.find(qn("w:szCs")) is None:
            e = OxmlElement("w:szCs")
            e.set(qn("w:val"), str(int(round(size * 2))))
            sz.addnext(e)
        if bold:
            b = rpr.find(qn("w:b"))
            if b is not None and rpr.find(qn("w:bCs")) is None:
                b.addnext(OxmlElement("w:bCs"))
        if italic:
            i = rpr.find(qn("w:i"))
            if i is not None and rpr.find(qn("w:iCs")) is None:
                i.addnext(OxmlElement("w:iCs"))

    def add_text(par, text, size, bold=False, italic=False, color=None):
        parts = (text or "").split("\n")
        for n, part in enumerate(parts):
            if use_kd:
                r = None
                for seg, is_kd in _kd.split_runs(part):
                    r = par.add_run(seg)
                    if is_kd:
                        set_font(r, size * 1.2, bold, italic, color, name=font)
                    else:
                        set_font(r, size, bold, italic, color, name="Times New Roman")
                if r is None:
                    r = par.add_run("")
            else:
                r = par.add_run(part)
                set_font(r, size, bold, italic, color)
            if n < len(parts) - 1:
                r.add_break()

    def shade(par, fill):
        ppr = par._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), fill)
        ppr.append(shd)

    def cell_border(cell, **edges):
        tcpr = cell._tc.get_or_add_tcPr()
        b = OxmlElement("w:tcBorders")
        for edge, val in edges.items():
            e = OxmlElement("w:" + edge)
            e.set(qn("w:val"), val)
            e.set(qn("w:sz"), "6")
            e.set(qn("w:space"), "0")
            e.set(qn("w:color"), "666666")
            b.append(e)
        tcpr.append(b)

    def logo_path():
        lg = (p.get("school_logo") or "").strip()
        if not lg or lg.startswith("http"):
            return None
        if lg == "/acct-logo":      # ONLINE mode: is account ka apna logo
            try:
                import account_db as _ad
                lp_ = _ad.logo_path() if _ad.online() else None
            except Exception:
                lp_ = None
            return lp_ if lp_ and os.path.exists(lp_) else None
        cand = os.path.join(ep._base_dir(), lg.lstrip("/").replace("/", os.sep))
        return cand if os.path.exists(cand) else None

    # ---------- ek poora paper kisi bhi container (document ya cell) mein ----------
    def render(container, width_mm):
        pend = [0]                      # agle paragraph ke upar ki khali jagah (khali paragraph ki jagah)

        def para(text="", size=base, bold=False, italic=False, align=None, color=None,
                 after=2, before=0, indent=None, hang=None, style=None):
            par = container.add_paragraph(style=style) if style else container.add_paragraph()
            pf = par.paragraph_format
            if not style:
                pf.space_after, pf.space_before = Pt(after * gap), Pt((before + pend[0]) * gap)
            pend[0] = 0
            if align == "c":
                par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if indent is not None:
                pf.left_indent = Mm(indent)
            if hang is not None:
                pf.first_line_indent = Mm(-hang)
            if text:
                add_text(par, text, size, bold, italic, color)
            return par

        def spacer(pts=4):
            pend[0] = pts               # khali line nahi, agle paragraph ka "space before"

        def tiny():                     # do tables ke beech sirf ek patla paragraph (nahi to Word dono ko jod deta hai)
            sp = container.add_paragraph()
            sp.paragraph_format.space_after = Pt(0)
            sp.paragraph_format.space_before = Pt(0)
            sp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
            sp.paragraph_format.line_spacing = Pt(3)

        if show_hdr:
            lp = logo_path()
            if lp:
                par = para(align="c", after=0)
                try:
                    par.add_run().add_picture(lp, height=Mm(14 if twoup else 18))
                except Exception:
                    pass
            para(p.get("school_name") or "", base + 5, True, align="c", after=0)
            para(ep.school_info()["address"], base - 1.5, True, align="c", after=0)
            para(ep.school_info()["motto"], base - 2, italic=True, align="c", after=0)
            para("Session: %s" % (p.get("academic_year") or ""), base - 1, True, align="c", after=4)
        para("%s%s" % ((p.get("exam_name") or "").upper(), " - ANSWER KEY" if key else ""),
             base + 2, True, align="c", after=4)

        meta = container.add_table(rows=1, cols=4)
        meta.style = "Table Grid"
        meta.alignment = WD_TABLE_ALIGNMENT.CENTER
        for c, t in zip(meta.rows[0].cells, ["Class: %s" % p["class_level"], "Subject: %s" % p["subject"],
                                             "Time: %s min" % p["duration_minutes"], "M.M.: %s" % total]):
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
            add_text(c.paragraphs[0], t, base - 0.5, True)

        if not key:
            tiny()
            box = container.add_table(rows=1, cols=1)
            box.style = "Table Grid"
            cp = box.rows[0].cells[0].paragraphs[0]
            cp.paragraph_format.space_after = Pt(1)
            add_text(cp, "निर्देश / General Instructions:", base - 1, True)
            for line in ["1. All questions are compulsory. (सभी प्रश्न अनिवार्य हैं।)",
                         "2. Marks are indicated against each question. (प्रत्येक प्रश्न के अंक उसके सामने दिए गए हैं।)",
                         "3. Write neatly and legibly. (साफ़ और सुंदर लिखावट में उत्तर लिखिए।)"]:
                q = box.rows[0].cells[0].add_paragraph()
                q.paragraph_format.space_after = Pt(0)
                add_text(q, line, base - 2)
            spacer(4)
            para("Name: ________________   Roll No: ________   Section: ______", base - 0.5, True, after=4)
        else:
            spacer(4)

        for sec, items in sections:
            bar = para("SECTION %s" % sec, base, True, align="c", color="FFFFFF", after=0, before=6)
            shade(bar, "0A3D0A")
            labels = []
            for it in items:
                if it["label"] and it["label"] not in labels:
                    labels.append(it["label"])
            marks = sorted({it["marks"] for it in items})
            mtxt = ("Each question: %s mark%s" % (marks[0], "s" if marks[0] > 1 else "")
                    if len(marks) == 1 else "Marks: %s" % sum(it["marks"] for it in items))
            para("%s  |  %s" % (" / ".join(labels), mtxt), base - 2.5, italic=True, after=3)
            for it in items:
                # har line alag paragraph (option/upvakya bhi): Word mein do line ka gap sirf wahin badalta hai
                lines = [ln for ln in (it["text"] or "").split("\n") if ln.strip()] or [""]
                par = para(style="EP Question")
                par.paragraph_format.tab_stops.add_tab_stop(Mm(width_mm - 2), WD_TAB_ALIGNMENT.RIGHT)
                add_text(par, "Q%s.\t" % it["num"], base - 0.5, True)
                add_text(par, lines[0], base - 0.5)
                add_text(par, "\t[%s]" % it["marks"], base - 0.5, True)
                for ln in lines[1:]:
                    add_text(para(style="EP Option"), ln, base - 0.5)
                if key:
                    a = para(style="EP Answer")
                    add_text(a, "Ans: ", base - 1.5, True, color="003366")
                    add_text(a, it["answer"] or "-", base - 1.5, False, True, color="003366")
        para("*** All The Best ***   |   Class %s / %s" % (p["class_level"], p["subject"]),
             base - 2.5, True, align="c", before=8)

    # ---------- document ----------
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = base_font
    st.font.size = Pt(base)
    st.element.rPr.rFonts.set(qn("w:cs"), base_font)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), base_font)

    from docx.enum.style import WD_STYLE_TYPE

    def mkstyle(name, after, left, first=None, before=0):
        s = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.base_style = doc.styles["Normal"]
        s.quick_style = True
        pf = s.paragraph_format
        pf.space_before = Pt(before * gap)
        pf.space_after = Pt(after * gap)
        pf.line_spacing = line_mult
        pf.left_indent = Mm(left)
        if first is not None:
            pf.first_line_indent = Mm(first)

    mkstyle("EP Question", 2, 9, -9, before=3)
    mkstyle("EP Option", 0.5, 9)
    mkstyle("EP Answer", 3, 9)

    sec0 = doc.sections[0]
    if twoup:
        page_w, page_h, margin = ph, pw, 8          # landscape: lambi side width
        sec0.orientation = WD_ORIENT.LANDSCAPE
    else:
        page_w, page_h, margin = pw, ph, 12
    sec0.page_width, sec0.page_height = Mm(page_w), Mm(page_h)
    sec0.left_margin = sec0.right_margin = Mm(margin)
    sec0.top_margin = sec0.bottom_margin = Mm(margin)
    content_w = page_w - 2 * margin

    if twoup:
        gap = 6.0
        half = (content_w - gap) / 2
        tbl = doc.add_table(rows=1, cols=3)
        tbl.autofit = False
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        widths = [half, gap, half]
        for col, w in zip(tbl.columns, widths):
            col.width = Mm(w)
        cells = tbl.rows[0].cells
        for c, w in zip(cells, widths):
            c.width = Mm(w)
        cell_border(cells[1], left="dashed", right="dashed")
        for c in (cells[0], cells[2]):
            render(c, half - 2)
            first = c.paragraphs[0]
            if not first.text and len(c.paragraphs) > 1:
                first._element.getparent().remove(first._element)
        tail = doc.add_paragraph()
        tail.paragraph_format.space_after = Pt(0)
    else:
        render(doc, content_w)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    name = "%s_Class%s_%s%s%s.docx" % (_safe_name(p.get("exam_name")), p["class_level"],
                                        _safe_name(p.get("subject")), "_key" if key else "",
                                        "_2up" if twoup else "")
    return send_file(buf, as_attachment=True, download_name=name,
                     mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


# --------------------------------------------------------------------------
# 3) AI Gateway
# --------------------------------------------------------------------------
import base64          # noqa: E402
import json            # noqa: E402
import socket          # noqa: E402
import time            # noqa: E402
import urllib.error    # noqa: E402
import urllib.request  # noqa: E402


class AIError(RuntimeError):
    """Saaf Hinglish message wala error (scan page par seedha dikhta hai)."""


def _file_cfg():
    """exampaper.env ko HAR BAAR fresh padhta hai (key badalne par restart nahi chahiye)."""
    out = {}
    try:
        with open(os.path.join(os.environ.get("EXAMPAPER_HOME") or ep._base_dir(), "exampaper.env"), encoding="utf-8-sig") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'").strip()
                if k and v:
                    out[k] = v
    except OSError:
        pass
    return out


def cfg(name, default=""):
    """Pehle exampaper.env, phir system environment."""
    f = _file_cfg()
    if name in f:
        return f[name]
    return os.environ.get(name, default).strip().strip('"').strip("'")


_PROVIDER_KEYS = (("EXAMPAPER_AI_PROXY_URL", "proxy"), ("GEMINI_API_KEY", "gemini"),
                  ("GOOGLE_API_KEY", "gemini"), ("ANTHROPIC_API_KEY", "claude"))


def pick_provider():
    """EXAMPAPER_AI_PROVIDER = gemini | claude | proxy (ya khali = auto). Auto mein file wali key ko pehle dekhta hai."""
    forced = cfg("EXAMPAPER_AI_PROVIDER", "auto").lower()
    if forced in ("gemini", "claude", "proxy"):
        return forced
    f = _file_cfg()
    for name, prov in _PROVIDER_KEYS:
        if name in f:
            return prov
    for name, prov in _PROVIDER_KEYS:
        if os.environ.get(name, "").strip():
            return prov
    return None


def _net_why(e):
    """URLError ka asli karan (chhota) + aam dikkaton ka hint, taaki WhatsApp par hi pata chal jaye."""
    r = str(getattr(e, "reason", e))[:140]
    low = r.lower()
    if "certificate" in low or "ssl" in low:
        hint = " PC ki date-time aur Windows update check karein, ek baar browser se google.com kholein."
    elif "getaddrinfo" in low or "name or service" in low or "11001" in low:
        hint = " DNS ya internet connection check karein."
    elif "10013" in low or "10061" in low or "refused" in low or "forbidden" in low:
        hint = " Firewall ya antivirus is app ko internet se rok raha ho sakta hai."
    elif "timed out" in low:
        hint = " Network bahut dheema hai ya Google tak pahunch nahi pa raha."
    else:
        hint = ""
    return " [%s]%s" % (r, hint)


def _http(url, body=None, headers=None, timeout=170):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    h = {"content-type": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, raw = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read().decode("utf-8", "replace")
    except (TimeoutError, socket.timeout):
        raise AIError("AI ne bahut der laga di (timeout). Thodi der baad dobara try karein.")
    except urllib.error.URLError as e:
        raise AIError("Internet nahi chal raha. Scan ke liye internet zaroori hai." + _net_why(e))
    try:
        js = json.loads(raw)
    except ValueError:
        js = {"_raw": raw[:300]}
    return code, js


def _err_msg(js):
    if isinstance(js, dict):
        e = js.get("error")
        if isinstance(e, dict):
            return str(e.get("message", ""))[:220]
        if isinstance(e, str):
            return e[:220]
        return str(js.get("_raw", ""))[:220]
    return ""


def _explain(who, code, js):
    msg = _err_msg(js)
    low = msg.lower()
    hint = " (Check: /papers/ai-status)"
    if code == 400 and "key" in low and ("invalid" in low or "not valid" in low):
        t = "%s ki key galat hai. Key dobara copy karke exampaper.env mein daalein." % who
    elif code in (401, 403):
        t = ("%s ne key reject ki (%d). Key galat ya band hai, ya is key par API allowed nahi, "
             "ya billing/region ki dikkat hai. Nayi key banakar try karein." % (who, code))
    elif code == 404:
        t = "%s ka model nahi mila (404)." % who
    elif code == 429:
        t = "%s ki limit/quota khatam (429). Thodi der baad try karein ya billing check karein." % who
    elif code >= 500:
        t = "%s ka server abhi busy hai (%d). Thodi der baad try karein." % (who, code)
    else:
        t = "%s ne error diya (%d)." % (who, code)
    if msg:
        t += " Detail: " + msg
    return t + hint


# ---------- Gemini ----------
_models = {"ts": 0.0, "list": [], "good": None}
_BAD_WORDS = ("lite", "image", "tts", "live", "audio", "embedding", "thinking", "exp", "8b", "vision", "robotics")


def _gem_base():
    return (cfg("EXAMPAPER_GEMINI_BASE") or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")


def _gem_key():
    return cfg("GEMINI_API_KEY") or cfg("GOOGLE_API_KEY")


def _model_rank(name):
    """(stable?, version) - bada better. Sirf text/vision 'flash' models."""
    m = re.match(r"^gemini-(\d+(?:\.\d+)?)-flash(?:-(.+))?$", name)
    if not m:
        return None
    suffix = (m.group(2) or "").lower()
    if any(w in suffix for w in _BAD_WORDS):
        return None
    preview = bool(suffix)
    return (0 if preview else 1, float(m.group(1)))


def discover_models(key, force=False):
    """Google se abhi ke available flash models ki list (6 ghante cache)."""
    if not force and _models["list"] and time.time() - _models["ts"] < 6 * 3600:
        return _models["list"]
    code, js = _http("%s/models?pageSize=200" % _gem_base(), None, {"x-goog-api-key": key}, timeout=30)
    if code in (400, 401, 403):
        raise AIError(_explain("Gemini", code, js))
    names = []
    if code == 200 and isinstance(js, dict):
        for m in js.get("models", []):
            if "generateContent" not in (m.get("supportedGenerationMethods") or []):
                continue
            n = str(m.get("name", "")).replace("models/", "")
            if _model_rank(n):
                names.append(n)
    names = sorted(set(names), key=_model_rank, reverse=True)
    if names:
        _models["list"], _models["ts"] = names, time.time()
    return names


def _clean_model(m):
    """Model naam saaf karo: space/quotes/'models/' hatao; galat format ho to khali lautao."""
    m = (m or "").strip().strip('"').strip("'").strip()
    if m.lower().startswith("models/"):
        m = m[7:].strip()
    return m if re.match(r"^[A-Za-z0-9._-]+$", m) else ""


def _candidates(key):
    out = []
    for m in (cfg("GEMINI_MODEL"), _models["good"]):
        m = _clean_model(m)
        if m and m not in out:
            out.append(m)
    try:
        found = discover_models(key)
    except AIError:
        raise
    for m in found + ["gemini-flash-latest"]:
        if m not in out:
            out.append(m)
    return out


def _is_model_problem(code, js):
    if code == 404:
        return True
    low = _err_msg(js).lower()
    return code == 400 and "model" in low and any(w in low for w in ("not found", "no longer", "not supported", "deprecated", "name format", "unexpected model", "invalid model"))


def _gemini_ask(images, prompt, temperature=0.2):
    key = _gem_key()
    if not key:
        raise AIError("exampaper.env mein GEMINI_API_KEY nahi hai.")
    parts = [{"inline_data": {"mime_type": mime, "data": base64.b64encode(raw).decode()}} for raw, mime in images]
    parts.append({"text": prompt})
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"maxOutputTokens": 16384, "temperature": temperature,
                                 "responseMimeType": "application/json"}}
    tried, last = [], None
    slow, slow_err = 0, None
    for model in _candidates(key):
        try:
            code, js = _http("%s/models/%s:generateContent" % (_gem_base(), model), body,
                             {"x-goog-api-key": key}, timeout=90)
        except AIError as e:
            if "timeout" not in str(e).lower():
                raise
            slow += 1                     # ye model bahut dheema hai: agla try karo (2 baar tak)
            slow_err = e
            tried.append(model + " (timeout)")
            if slow >= 2:
                raise AIError(str(e) + " Try kiye gaye models: " + ", ".join(tried))
            continue
        if code == 200:
            cands = js.get("candidates") or []
            text = ""
            if cands:
                text = "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts", []))
            if text.strip():
                _models["good"] = model
                return ep._parse_json(text)
            block = (js.get("promptFeedback") or {}).get("blockReason")
            if block:
                raise AIError("AI ne is photo ko process nahi kiya (%s). Doosri saaf photo lein." % block)
            tried.append(model)
            last = (200, {"error": {"message": "khali jawab"}})
            continue
        tried.append(model)
        last = (code, js)
        if _is_model_problem(code, js) or code == 429 or code >= 500:
            continue                      # agla model try karo
        raise AIError(_explain("Gemini", code, js))   # key wali dikkat: aage badhna bekaar
    if last is None and slow_err is not None:
        raise AIError(str(slow_err) + " Try kiye gaye models: " + ", ".join(tried))
    code, js = last or (0, {})
    raise AIError(_explain("Gemini", code, js) + " Try kiye gaye models: " + ", ".join(tried))


# ---------- Claude ----------
def _claude_ask(images, prompt):
    key = cfg("ANTHROPIC_API_KEY")
    if not key:
        raise AIError("exampaper.env mein ANTHROPIC_API_KEY nahi hai.")
    content = [{"type": "image", "source": {"type": "base64", "media_type": mime,
                                            "data": base64.b64encode(raw).decode()}} for raw, mime in images]
    content.append({"type": "text", "text": prompt})
    body = {"model": cfg("EXAMPAPER_MODEL") or ep.AI_MODEL, "max_tokens": 8000,
            "messages": [{"role": "user", "content": content}]}
    code, js = _http("https://api.anthropic.com/v1/messages", body,
                     {"x-api-key": key, "anthropic-version": "2023-06-01"})
    if code != 200:
        raise AIError(_explain("Claude", code, js))
    text = "".join(b.get("text", "") for b in js.get("content", []) if b.get("type") == "text")
    return ep._parse_json(text)


# ---------- dispatcher ----------
_orig_call_ai = ep._call_ai
_ap = None
_orig_real_new = None


def ask(images, prompt, temperature=0.2):
    prov = pick_provider()
    if prov == "gemini":
        return _gemini_ask(images, prompt, temperature)
    if prov == "claude":
        return _claude_ask(images, prompt)
    raise AIError("AI setup baaki hai: exampaper.env mein GEMINI_API_KEY likhein.")


def gateway_call_ai(images):
    """exam_paper._call_ai ki jagah (scan page aur 'same paper' mode)."""
    prov = pick_provider()
    if prov in ("gemini", "claude"):
        return ask(images, ep.EXTRACT_PROMPT, 0.1)
    return _orig_call_ai(images)          # proxy / purana server.py / demo mode jaisa tha waisa


def gateway_new_paper(images):
    """auto_paper._real_ai_new ki jagah ('naya paper' mode)."""
    prov = pick_provider()
    if prov in ("gemini", "claude"):
        return ask(images, _ap.NEW_PROMPT, 0.7)
    return _orig_real_new(images)


def _install():
    global _ap, _orig_real_new
    ep._call_ai = gateway_call_ai
    try:
        import auto_paper
        _ap = auto_paper
        _orig_real_new = auto_paper._real_ai_new
        auto_paper._real_ai_new = gateway_new_paper
    except Exception:
        _ap = None


_install()


# ---------- /papers/ai-status ----------
def _mask(name, v):
    if not v:
        return "-"
    if any(w in name for w in ("KEY", "TOKEN")):
        return (v[:4] + "..." + v[-3:]) if len(v) > 10 else "***"
    return v


STATUS_T = """
<h1>AI Status</h1>
<div class="card">
<p>Abhi chalne wala AI: <b>{{ prov or 'koi nahi (demo / purana server.py)' }}</b>
{% if model %} &nbsp;|&nbsp; Gemini model: <b>{{ model }}</b>{% endif %}</p>
<p class="muted">Key badalni ho to <code>exampaper.env</code> mein badal kar Save karein. Restart ki zaroorat nahi.
Is file ko hi pehle padha jata hai, system environment baad mein.</p>
<table>
<tr><th>Setting</th><th>exampaper.env</th><th>System environment</th><th>Note</th></tr>
{% for r in rows %}<tr><td>{{ r[0] }}</td><td>{{ r[1] }}</td><td>{{ r[2] }}</td><td>{{ r[3] }}</td></tr>{% endfor %}
</table>
<form method="post" action="{{ url_for('paper_export.ai_test') }}" style="margin-top:12px">
<button type="submit">AI ko test karein</button></form>
</div>
{% if result %}<div class="card"><b>Test result:</b><br>{{ result }}</div>{% endif %}
{% if models %}<div class="card"><b>Gemini ke abhi available flash models:</b><br>{{ models|join(', ') }}</div>{% endif %}
"""


def _status_page(result=None, models=None):
    f = _file_cfg()
    rows = []
    for name in ("EXAMPAPER_AI_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL", "ANTHROPIC_API_KEY",
                 "EXAMPAPER_AI_PROXY_URL", "EXAMPAPER_USE_REAL_AI"):
        fv, ev = f.get(name, ""), os.environ.get(name, "").strip()
        note = ""
        if fv and ev and fv != ev:
            note = "Dono alag hain. File wali value use hoti hai."
        elif ev and not fv:
            note = "Sirf system environment mein hai."
        rows.append((name, _mask(name, fv), _mask(name, ev), note))
    return ep.page("AI Status", STATUS_T, prov=pick_provider(), model=_models["good"], rows=rows,
                   result=result, models=models)


def _status_allowed():
    """AI Status page sirf developer ke liye. Customer ke PC par ye line env file mein nahi hogi, to 404 aayega."""
    return cfg("EXAMPAPER_SHOW_AI_STATUS") == "1"


@export_bp.route("/ai-status")
def ai_status():
    if not _status_allowed():
        abort(404)
    return _status_page()


def _do_test():
    """AI ko chhota sa test karta hai. (result_text, models) lautata hai."""
    prov = pick_provider()
    t0 = time.time()
    models = None
    try:
        if prov == "gemini":
            key = _gem_key()
            models = discover_models(key, force=True)
            code, js = None, None
            for model in _candidates(key):
                code, js = _http("%s/models/%s:generateContent" % (_gem_base(), model),
                                 {"contents": [{"parts": [{"text": "Reply with one word: OK"}]}],
                                  "generationConfig": {"maxOutputTokens": 64}},
                                 {"x-goog-api-key": key}, timeout=60)
                if code == 200:
                    _models["good"] = model
                    return "OK: Gemini chal raha hai. Model: %s (%.1f second)" % (model, time.time() - t0), models
                if not (_is_model_problem(code, js) or code == 429 or code >= 500):
                    break
            raise AIError(_explain("Gemini", code, js))
        if prov == "claude":
            key = cfg("ANTHROPIC_API_KEY")
            code, js = _http("https://api.anthropic.com/v1/messages",
                             {"model": cfg("EXAMPAPER_MODEL") or ep.AI_MODEL, "max_tokens": 16,
                              "messages": [{"role": "user", "content": "Reply with one word: OK"}]},
                             {"x-api-key": key, "anthropic-version": "2023-06-01"}, timeout=60)
            if code != 200:
                raise AIError(_explain("Claude", code, js))
            return "OK: Claude chal raha hai (%.1f second)" % (time.time() - t0), models
        if prov == "proxy":
            return "Proxy mode: asli scan karke dekhein. Proxy ka alag test yahan nahi hota.", models
        return "Koi AI key nahi mili. Settings mein Gemini key daalein.", models
    except AIError as e:
        return "FAIL: %s" % e, models


@export_bp.route("/ai-status/test", methods=["POST"])
def ai_test():
    if not _status_allowed():
        abort(404)
    res, models = _do_test()
    return _status_page(res, models)
