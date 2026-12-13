# -*- coding: utf-8 -*-
"""
krutidev.py - Unicode Hindi -> Kruti Dev 010 converter (V0: jaanch ke liye)
Sirf Devanagari hisse ko badalta hai. English/digits jaise hain waise hi chhodta hai.
Ye table Kruti Dev 010 ke keyboard layout ke hisaab se hai. Isse school ke Word/print mein
aankhon se jaanch kar hi pakka maanein.
"""
import re
import unicodedata

HAL, NUK = "\u094d", "\u093c"

# vyanjan: (full, half)  half=None => is akshar ka alag aadha roop nahi, "~" (halant) lagta hai
CONS = {
    "क": ("d", "D"), "ख": ("[k", "["), "ग": ("x", "X"), "घ": ("?k", "?"), "ङ": ("\u00b3", None),
    "च": ("p", "P"), "छ": ("N", None), "ज": ("t", "T"), "झ": (">", None), "ञ": ("\u00a5", None),
    "ट": ("V", None), "ठ": ("B", None), "ड": ("M", None), "ढ": ("<", None), "ण": (".k", "."),
    "त": ("r", "R"), "थ": ("Fk", "F"), "द": ("n", None), "ध": ("/k", "/"), "न": ("u", "U"),
    "प": ("i", "I"), "फ": ("Q", "\u00b6"), "ब": ("c", "C"), "भ": ("Hk", "H"), "म": ("e", "E"),
    "य": (";", "\u00b8"), "र": ("j", None), "ल": ("y", "Y"), "व": ("o", "O"), "श": ("'k", "'"),
    "ष": ('"k', '"'), "स": ("l", "L"), "ह": ("g", None),
}
# khaas sanyukt akshar: (pehla, doosra) -> (full, half)
SPECIAL = {
    ("क", "ष"): ("{k", "{"), ("ज", "ञ"): ("K", "K~"), ("द", "य"): ("|", "|~"),
    ("द", "व"): ("}", "}~"), ("द", "ध"): (")", ")~"), ("त", "त"): ("\u00d9k", "\u00d9"),
    ("त", "र"): ("=", "\u00ab"), ("श", "र"): ("J", "J~"),
}
INDEP = {"अ": "v", "आ": "vk", "इ": "b", "ई": "bZ", "उ": "m", "ऊ": "\u00c5", "ऋ": "_",
         "ए": ",", "ऐ": ",s", "ओ": "vks", "औ": "vkS"}
POST = {"ा": "k", "ी": "h", "ु": "q", "ू": "w", "ृ": "`", "े": "s", "ै": "S", "ो": "ks", "ौ": "kS"}
MODS = {"ं": "a", "ँ": "\u00a1", "ः": "%"}
PUNCT = {",": "]", ".": "-", "?": "\\", "(": "\u00bc", ")": "\u00bd", "-": "&", ":": "%", "/": "@",
         "\u2018": "^", "\u2019": "*", "'": "*", "\u201c": "\u00de", "\u201d": "\u00df",
         "\u0964": "A", "\u0965": "AA"}
DEV_DIGITS = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}
RAKAR_ALT = set("टठडढ")       # inke saath ्र ka alag chinh "ª" lagta hai


def _is_stem(c):
    full, half = CONS[c]
    return half is not None and full == half + "k"


def _cluster(units, halant_end, matra, mods):
    """units = [(vyanjan, nukta?)...] ek akshar-samuh ka Kruti Dev code."""
    reph = False
    if len(units) > 1 and units[0] == ("र", False):
        reph, units = True, units[1:]
    pieces, k = [], 0
    while k < len(units):
        c, nk = units[k]
        nxt = units[k + 1] if k + 1 < len(units) else None
        if nxt and not nk and not nxt[1] and (c, nxt[0]) in SPECIAL:
            full, half = SPECIAL[(c, nxt[0])]
            k += 2
        else:
            full, half = CONS[c]
            if nk:
                full, half = full + "+", None
            k += 1
        # ्र (rakar): agla akshar र ho to chinh ke roop mein jodte hain
        if k < len(units) and units[k] == ("र", False) and (c, nk) == units[k - 1]:
            base = half if (not nk and _is_stem(c)) else full
            full, half = base + ("\u00aa" if c in RAKAR_ALT else "z"), None
            k += 1
        pieces.append((full, half))
    body = ""
    for idx, (full, half) in enumerate(pieces):
        last = idx == len(pieces) - 1
        if last and not halant_end:
            body += full
        elif half:
            body += half if not (last and halant_end) else full + "~"
        else:
            body += full + "~"
    # र + ु / ू ke khaas chinh
    if len(units) == 1 and units[0] == ("र", False) and not reph and matra in ("ु", "ू"):
        out = "#" if matra == "ु" else "$"
        matra = None
    else:
        out = body
    if matra == "ि":
        out = "f" + out
    elif matra:
        out += POST[matra]
    if reph:
        out += "Z"
    return out + mods


def convert(text):
    t = unicodedata.normalize("NFD", text).translate(DEV_DIGITS)
    t = t.replace("\u200d", "").replace("\u200c", "")
    out, i, n, dq = [], 0, len(t), True
    while i < n:
        ch = t[i]
        if ch in CONS:
            units, j = [], i
            while True:
                c = t[j]
                j += 1
                nk = j < n and t[j] == NUK
                if nk:
                    j += 1
                units.append((c, nk))
                if j + 1 < n and t[j] == HAL and t[j + 1] in CONS:
                    j += 1
                    continue
                break
            halant_end = False
            if j < n and t[j] == HAL:
                halant_end, j = True, j + 1
            matra = None
            if j < n and (t[j] in POST or t[j] == "ि"):
                matra, j = t[j], j + 1
            mods = ""
            while j < n and t[j] in MODS:
                mods += MODS[t[j]]
                j += 1
            out.append(_cluster(units, halant_end, matra, mods))
            i = j
        elif ch in INDEP:
            out.append(INDEP[ch])
            i += 1
        elif ch in MODS:
            out.append(MODS[ch])
            i += 1
        elif ch == '"':
            out.append("\u00de" if dq else "\u00df")
            dq = not dq
            i += 1
        elif ch == "'":
            prev = t[i - 1] if i else " "
            out.append("^" if (prev.isspace() or prev in "([{\u2018\u201c\u00de") else "*")
            i += 1
        elif ch in PUNCT:
            out.append(PUNCT[ch])
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def split_runs(text):
    """text ko (hissa, kruti_hai?) tukdon mein todta hai. Hindi tukde Kruti Dev font mein jayenge,
    English tukde apne font mein (warna English akshar Hindi ban jate hain)."""
    runs, buf, cur = [], "", None
    for pos, ch in enumerate(text):
        dev = "\u0900" <= ch <= "\u097f"
        kind = cur if (not dev and ch in " ,.-()?!:;/\"'0123456789\u2018\u2019\u201c\u201d" and cur is not None) else dev
        if ch in "'\"\u2018\u201c(" and pos + 1 < len(text) and "\u0900" <= text[pos + 1] <= "\u097f":
            kind = True                   # khulta quote/bracket Hindi ke saath hi rahe
        if cur is None:
            cur = kind
        if kind != cur:
            runs.append((buf, cur))
            buf, cur = "", kind
        buf += ch
    if buf:
        runs.append((buf, cur))
    return [(convert(s) if k else s, k) for s, k in runs]
