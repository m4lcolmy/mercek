"""Kelimeyi ön ek + gövde + son ek olarak çözer; harekesini, yalın hâlini ve kökünü bulur.

Veri CAMeL Lab'ın calima-msa-r13 veritabanıdır (GPL v2, scripts/kok_kur.py ile SQLite'a çevrilir).
Birleştirme kuralları CAMeL Tools'un (MIT) kurallarıdır; PyTorch gerekmesin diye burada yeniden yazıldı.
"""

import json
import re
import sqlite3
from pathlib import Path

from .ayar import KOK

YOL = KOK / "models/sozluk/kok.db"
_HAREKE = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_NORM = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ی": "ي", "ة": "ه", "ک": "ك"})


def yalin(t: str) -> str:
    """Harekesiz yazılış."""
    return _HAREKE.sub("", t)


def norm(t: str) -> str:
    """Arama anahtarı: harekesiz, elif/ye/te türleri birleşik."""
    return yalin(t).translate(_NORM)


def _diac(t: str, belirli: bool = False) -> str:
    t = re.sub("#\\+*([تثدذرزسشصضطظلن])", "\\1\u0651", t)
    t = re.sub("#\\+*", "", t)
    t = re.sub("ا\\+?\u064e([ةت])", "ا\\1", t)
    t = re.sub("^([وف]?\u064e?(?:[بك][\u064e\u0650])?ال)([تثدذرزسشصضطظن])(?!\u0651)", "\\1\\2\u0651", t) if belirli else t
    t = t.replace("\u0671", "ا").replace("+", "")
    return re.sub("\u0651+", "\u0651", t).replace("\u064bا", "ا\u064b").replace("\u064bى", "ى\u064b")


class Cozucu:
    def __init__(self, yol: Path = YOL):
        self.db = sqlite3.connect(f"file:{yol}?mode=ro", uri=True, check_same_thread=False)
        self.on, self.son = {}, {}
        for tur, bicim, sinif, oz in self.db.execute("select tur,bicim,sinif,oz from ek"):
            (self.on if tur == "on" else self.son).setdefault(bicim, []).append((sinif, json.loads(oz)))
        self.ab, self.bc, self.ac = {}, {}, {}
        for t, a, b in self.db.execute("select tablo,a,b from uyum"):
            getattr(self, t).setdefault(a, set()).add(b)

    def coz(self, kelime: str) -> list[dict]:
        """Bütün çözümler, en muhtemeli başta. Harekeler verilmişse onlara uymayan geriye düşer."""
        k = norm(kelime)
        if not k or len(k) > 24:
            return []
        verilen = kelime
        bolme = [(k[:i], k[i:j], k[j:]) for i in range(min(6, len(k)) + 1) for j in range(max(i, len(k) - 6), len(k) + 1)
                 if k[:i] in self.on and k[j:] in self.son and j > i]
        if not bolme:
            return []
        govde = {}
        aranan = list({b[1] for b in bolme})
        for g, s, oz in self.db.execute(f"select bicim,sinif,oz from govde where bicim in ({','.join('?' * len(aranan))})", aranan):
            govde.setdefault(g, []).append((s, json.loads(oz)))
        cikti, gorulen = [], set()
        for o, g, s in bolme:
            for gs, go in govde.get(g, ()):
                bc = self.bc.get(gs, ())
                for os_, oo in self.on[o]:
                    if gs not in self.ab.get(os_, ()):
                        continue
                    ac = self.ac.get(os_, ())
                    for ss, so in self.son[s]:
                        if ss not in bc or ss not in ac:
                            continue
                        c = self._birlestir(oo, go, so)
                        an = (c["hareke"], c["lex"], c["pos"], c["on"], c["enc0"], c["per"], c["num"], c["gen"], c["asp"])
                        if an in gorulen:
                            continue
                        gorulen.add(an)
                        c["puan"] = self._puan(c, verilen)
                        cikti.append(c)
        return sorted(cikti, key=lambda c: (-c["puan"], c.get("asp") not in ("na", "p"), len(c["hareke"])))

    @staticmethod
    def _birlestir(o, g, s):
        r = dict(g)
        for oz in (s, o):  # ön ekin özelliği son ekinkini ezer
            for a, b in oz.items():
                if a not in ("diac", "gloss", "bw") and b not in ("-", ""):
                    r[a] = b
        for a in ("per", "num", "gen", "asp", "enc0", "vox", "stt", "cas", "mod", "prc0", "prc1", "prc2", "prc3"):
            r.setdefault(a, "na")
        for a in ("num", "gen"):
            if r[a] in ("-", "na"):
                r[a] = r.get("form_" + a, "na")
        r["hareke"] = _diac("+".join(x for x in (o.get("diac", ""), g["diac"], s.get("diac", "")) if x), r["prc0"] == "Al_det")
        r["on"] = tuple(r[f"prc{i}"] for i in (3, 2, 1, 0) if r[f"prc{i}"] not in ("0", "na"))
        r["yalin"] = r["lex"].split("_")[0].split("-")[0]
        return r

    @staticmethod
    def _puan(c, verilen):
        p = float(c.get("plp", -99))
        p = -7.0 if p < -20 else p
        if c["pos"] == "noun_prop":
            p -= 1.5
        if c["pos"] == "abbrev":
            p -= 5
        p -= 0.4 * len(c["on"]) + (0.4 if c["enc0"] not in ("0", "na") else 0)
        if c.get("vox") == "p":
            p -= 0.6
        if "la_emph" in c["on"] and c["pos"].startswith(("noun", "adj")):  # لِكُلّ, لَكُلّ'den çok daha sık
            p -= 1
        if c["enc0"][:2] in ("2f", "2d", "3d") or c["per"] == "2" and c["gen"] == "f":
            p -= 0.5
        if c.get("asp") == "c":  # emir seyrek; nesneli emir (كُلْها) daha da seyrek
            p -= 1.5 if c["enc0"] in ("0", "na") else 3
        if c.get("asp") == "i" and c["per"] == "1" and c["num"] == "s":  # أُخْرِجه değil أَخْرَجه
            p -= 0.8
        if "ka_prep" in c["on"]:  # وَكَسِرّ değil وَكَسْر
            p -= 1.2
        if c["enc0"].startswith("2"):
            p -= 0.8
        if yalin(c["hareke"]) != yalin(verilen):  # أ/إ, ة/ه, ى/ي farkı
            p -= 2.5
        # Verilen harekeler çözümünkiyle çelişiyor mu
        if yalin(verilen) != verilen and len(yalin(c["hareke"])) == len(yalin(verilen)):
            a, b = _harfle(verilen), _harfle(c["hareke"])
            for i, ((_, x), (_, y)) in enumerate(zip(a, b)):
                if x and x != y and not (i == len(a) - 1):
                    eksik = set(x) - set(y)
                    p -= 3.0 if eksik - {"\u0652", "\u0670"} else 0
        return p


def _harfle(t):
    """[(harf, harekeleri)]"""
    c = []
    for h in t:
        if _HAREKE.match(h):
            if c:
                c[-1][1] = "".join(sorted(c[-1][1] + h))
        else:
            c.append([h, ""])
    return c
