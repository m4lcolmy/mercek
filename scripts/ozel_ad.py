"""Özel adlar: harekeli Arapçadan Türkçe yazım (زُبَيْر → Zübeyr) ve kişi adlarını tanıma."""
import difflib, re

from mercek.kok import yalin

UNSUZ = dict(zip("بتثجحخدذرزسشصضطظعغفقكلمنهويةپ", ["b", "t", "s", "c", "h", "h", "d", "z", "r", "z", "s", "ş", "s", "d", "t", "z", "'", "g", "f", "k", "k", "l", "m", "n", "h", "v", "y", "e", "p"]))
KALIN = set("حخصضطظعغقر")
KISI = re.compile(r"\b(given name|surname|family name)\b", re.I)
SURE = re.compile(r"(\d+)(?:st|nd|rd|th)\s+(?:chapter|s[uū]ra)", re.I)


def turkce(ar):
    """Harekeli adı TDV'ye yakın yazıma çevirir; harekesi eksikse boş döner."""
    t = re.sub("^ٱ?ا?ل(?=[\u0621-\u064a][\u0651\u064e\u0650\u064f])", "", ar) if ar.startswith("ال") else ar
    h = re.findall("([\u0621-\u064a\u0671پ])([\u064b-\u0652\u0670]*)", t)
    s = ""
    for i, (c, m) in enumerate(h):
        once, onceki = (h[i - 1] if i else ("", "")), s[-1:]
        sonra = h[i + 1][0] if i + 1 < len(h) else ""
        if c in "اىٱ" and i:
            if onceki in "ae": s = s[:-1] + "â"
            elif onceki not in "âîûiuüı": s += "â"
            continue
        if c == "آ": s += "â"; continue
        if c in "أإاءؤئٱ":
            s += "" if not i else "'" if c in "ءؤئ" and i + 1 < len(h) else ""
        elif c == "ة":
            s += "" if onceki in "aeâ" else "a" if once[0] in KALIN - {"ر"} else "e"; continue
        elif c == "و" and "\u064f" in once[1] and not re.search("[\u064e\u0650\u064f\u0651]", m): s = s[:-1] + "û"; continue
        elif c == "ي" and "\u0650" in once[1] and not re.search("[\u064e\u0650\u064f\u0651]", m): s = s[:-1] + "î"; continue
        else:
            u = UNSUZ.get(c, "")
            if c == "ع" and (not i or i == len(h) - 1): u = ""
            s += u * (2 if "\u0651" in m and i and c not in "ي" or c == "ي" and "\u0651" in m and i + 1 < len(h) else 1)
        kalin = c in KALIN - {"ر"} or sonra in set("حخصضطظعغق") and "\u0650" not in m
        if "\u0670" in m: s += "â"
        elif "\u064e" in m: s += "a" if kalin or c == "ر" and i == 0 and sonra in "اى" else "e"
        elif "\u0650" in m: s += "ı" if c in "صضطظق" and sonra != "ي" else "i"
        elif "\u064f" in m: s += "u" if kalin or sonra in "و" else "ü"
        elif i + 1 < len(h) and not m and sonra not in "ةاى" and c not in "ويا" and not (i == 0 and c in "أإا"): return ""
    s = re.sub("î?yy$|iy$", "î", s)
    return s[:1].replace("i", "İ").replace("î", "Î").upper() + s[1:] if len(s) > 1 else ""


def iskeletle(t):
    t = t.lower()
    for a, b in (("kh", "h"), ("sh", "ş"), ("gh", "g"), ("th", "s"), ("dh", "z"), ("ch", "ş"), ("ou", "u"), ("q", "k"), ("j", "c"), ("w", "v")):
        t = t.replace(a, b)
    t = re.sub("[aeiouöüâîûıâêô'’ʿ\\-]", "", t)
    return re.sub(r"(.)\1+", r"\1", t)


def kisi_mi(c):
    """Kaynak kişi adı diyorsa ya da tek bilgi adın İngilizce yazımıysa."""
    if any(KISI.search(a["g"]) for a in c["a"]):
        return True
    ad = turkce(c["y"])
    if c["a"] or not ad:
        return False
    adlar = [x.strip() for x in re.split(r"[;,/]", c["camel"]) if x.strip()]
    return bool(adlar) and all(re.fullmatch(r"[A-Z][\w'’\- ]*", x) for x in adlar) and any(
        difflib.SequenceMatcher(None, iskeletle(x), iskeletle(ad)).ratio() >= 0.75 for x in adlar)
