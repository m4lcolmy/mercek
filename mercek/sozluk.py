"""Seçilen kelimenin ya da ibarenin kartı: okunuş, anlamlar, kök, çekim, Türkçedeki akrabalar."""

import json
import re
import sqlite3
from dataclasses import dataclass, field

from .ayar import KOK
from .kok import YOL as KOK_YOL
from .kok import Cozucu, norm, yalin

YOL = KOK / "models/sozluk/sozluk.db"
KELIME = re.compile("[ء-يٱپچگ\u064b-\u0652\u0670\u0640]+")

_ON = {"wa": ("و", "ve"), "fa": ("ف", "ve, bunun üzerine"), "bi": ("ب", "ile, -de"), "li": ("ل", "için, -e"), "ka": ("ك", "gibi"),
       "la": ("ل", "elbette"), "sa": ("س", "-ecek"), ">a": ("أ", "mi?"), "hA": ("ها", "bu"), "yA": ("يا", "ey"), "ta": ("ت", "yemin olsun")}
_ON_OZEL = {"li_jus": ("ل", "-sin"), "li_sub": ("ل", "-mek için"), "wa_part": ("و", "ve"), "wa_sub": ("و", "ve"), "wa_prep": ("و", "yemin olsun"),
            "bi_part": ("ب", "ile")}
_KISI = {"1s": "ben", "2ms": "sen", "2fs": "sen (kadın)", "3ms": "o", "3fs": "o (dişil)", "1p": "biz", "2mp": "siz", "2fp": "siz (kadınlar)",
         "3mp": "onlar", "3fp": "onlar (kadınlar)", "2d": "ikiniz", "3d": "ikisi", "2p": "siz", "3p": "onlar", "1d": "biz"}
_IYELIK = {"1s": ("ي", "benim"), "2ms": ("ك", "senin"), "2fs": ("كِ", "senin"), "3ms": ("ه", "onun"), "3fs": ("ها", "onun"), "1p": ("نا", "bizim"),
           "2mp": ("كم", "sizin"), "2fp": ("كن", "sizin"), "3mp": ("هم", "onların"), "3fp": ("هن", "onların"), "2d": ("كما", "ikinizin"), "3d": ("هما", "ikisinin")}
_NESNE = {"1s": "beni", "2ms": "seni", "2fs": "seni", "3ms": "onu", "3fs": "onu", "1p": "bizi", "2mp": "sizi", "2fp": "sizi", "3mp": "onları", "3fp": "onları",
          "2d": "ikinizi", "3d": "ikisini"}
_EDAT = {"1s": "bana, beni", "2ms": "sana, seni", "2fs": "sana, seni", "3ms": "o", "3fs": "o", "1p": "biz", "2mp": "siz", "3mp": "onlar", "3fp": "onlar", "2d": "ikiniz", "3d": "ikisi"}


@dataclass
class Madde:
    yazi: str  # yalın hâli, harekeli
    tur: str
    kok: str
    anlam: list  # [[metin, işaret], ...]
    bicim: dict
    puan: float
    okunus: str = ""  # seçilen kelimenin kendisi, harekeli
    cozum: dict = field(default_factory=dict)
    elle: int = 0
    isk: str = ""
    secili: int = -1  # cümleye uyan anlamın sırası

    @property
    def anlamlar(self) -> list[tuple[str, str]]:
        """Cümleye uyan anlam başta olmak üzere (metin, işaret) listesi."""
        a = [tuple(x) for x in self.anlam]
        return [a[self.secili]] + a[: self.secili] + a[self.secili + 1 :] if self.secili > 0 else a

    @property
    def ekler(self) -> list[tuple[str, str]]:
        """Kelimeye yapışmış parçalar ve anlamları; belirlilik takısı sayılmaz."""
        c, r = self.cozum, []
        for o in c.get("on", ()):
            if o == "Al_det" or o == "la_emph" and c.get("pos") == "verb_pseudo":  # لعلّ'nin lâmı ek değil
                continue
            e = _ON_OZEL.get(o) or _ON.get(o.split("_")[0])
            if e:
                r.append(e)
        e = c.get("enc0", "na")
        m = re.match(r"(\d[mf]?[sdp])_(poss|dobj|pron)", e)
        if m:
            k = m[1]
            harf = _IYELIK.get(k, ("", ""))[0]
            a = {"poss": _IYELIK.get(k, ("", ""))[1], "dobj": _NESNE.get(k, ""), "pron": _KISI.get(k, "")}[m[2]]
            if harf and a:
                r.append((harf, a))
        if c.get("ek2"):
            r.append(c["ek2"])
        return r

    @property
    def cekim(self) -> str:
        """Fiilse kim, hangi zaman; isimse yalnız çoğul/ikil olduğu."""
        c = self.cozum
        if self.tur == "fiil" and c.get("asp") in ("p", "i", "c"):
            kisi = _KISI.get(c.get("per", "") + (c.get("gen", "") if c.get("num") != "d" and c.get("per") != "1" else "") + c.get("num", ""), "")
            zaman = {"p": "geçmiş", "i": "şimdiki/gelecek", "c": "emir"}[c["asp"]]
            if c["asp"] == "p" and kisi == "o" and c.get("vox") != "p":
                return ""  # sözlükteki hâli zaten bu
            return " · ".join(x for x in (kisi, zaman, "edilgen" if c.get("vox") == "p" else "") if x)
        if self.tur in ("ad", "sıfat") and yalin(self.yazi) != yalin(self.okunus):
            return {"p": "çoğul", "d": "ikil"}.get(c.get("num"), "")
        return ""

    @property
    def bicimler(self) -> str:
        """Sözlükte aranan öbür biçimler: fiilin çekimi, ismin çoğulu ya da tekili."""
        b = self.bicim
        if self.tur == "fiil":
            return " ، ".join(x for x in (self.yazi, b.get("muzari"), b.get("masdar")) if x) if b.get("muzari") else ""
        if self.tur in ("ad", "sıfat") and b.get("cogul") and yalin(b["cogul"]) != yalin(self.yazi):
            return b["cogul"]
        return ""


IBARE_EN_COK = 5  # bundan uzun seçim cümle sayılır
_KUCUK = {"edat", "bağlaç", "zamir", "prep", "conj", "conj_sub", "pron", "pron_dem", "pron_rel", "part", "part_neg", "part_verb", "verb_pseudo", "det"}


@dataclass
class Kart:
    metin: str
    maddeler: list = field(default_factory=list)  # tek kelimeyse adaylar; ibareyse her kelimenin en muhtemel maddesi
    akraba: list = field(default_factory=list)
    yazi: str = ""  # kalıbın sözlükteki yazılışı
    anlam: str = ""  # kalıp sözlüğündeki anlamı
    ceviri: str = ""  # modelin çevirisi (kalıp değilse)

    @property
    def tek(self) -> bool:
        return kelime_sayisi(self.metin) == 1

    @property
    def ozet(self) -> str:
        """Kopyalanan ve geçmişe yazılan kısa hâli."""
        return self.anlam or self.ceviri or (" ; ".join(a for a, _ in self.maddeler[0].anlamlar[:3]) if self.maddeler else "")


def kurulu() -> bool:
    return YOL.exists() and KOK_YOL.exists()


class Sozluk:
    def __init__(self):
        self.coz = Cozucu()
        self.db = sqlite3.connect(f"file:{YOL}?mode=ro", uri=True, check_same_thread=False)
        self.once = dict(self.db.execute("select yazi,isk from oncelik"))
        self.terim = dict(self.db.execute("select anahtar,tr from terim"))
        self.en_uzun = max((n.count(" ") + 1 for (n,) in self.db.execute("select norm from ibare")), default=1)

    def _satir(self, kosul, deger):
        return self.db.execute(f"select lex,yazi,tur,kok,anlam,bicim,elle,isk,n from madde where {kosul}", deger).fetchall()

    def kelime(self, kelime: str, cumle: str = "", ceviri: str = "", en_cok: int = 3) -> list[Madde]:
        """Muhtemel maddeler, en muhtemeli başta; cümle ve çevirisi verilirse ona uyan öne geçer."""
        r = self._adaylar(kelime)
        if r and cumle:
            anlam_sec(r, ceviri, sonrasi(kelime, cumle))
        en = max((x.puan for x in r), default=0)
        cikti, gorulen = [], set()
        for i, x in enumerate(r):  # aynı şeyi söyleyen ikinci madde gösterilmez
            if x.anlam and x.anlam[0][0] not in gorulen and (i == 0 or x.puan > en - 3.5):
                gorulen.add(x.anlam[0][0])
                cikti.append(x)
        return cikti[:en_cok]

    def _adaylar(self, kelime: str) -> list[Madde]:
        m = KELIME.search(kelime)
        if not m:
            return []
        k = m.group().replace("\u0640", "")
        r = self._bul(k)
        if not r:  # فاعبدون = فاعبدوني; فسيكفيكهم: iki zamir üst üste
            if norm(k).endswith("ون"):
                r = [x for x in self._bul(k + "ي") if x.tur == "fiil"]
            z = re.search("(ه|ها|هم|هما|هن)$", yalin(k))
            if not r and z and len(yalin(k)) > len(z.group()) + 3:
                kisi = {"ه": "3ms", "ها": "3fs", "هم": "3mp", "هما": "3d", "هن": "3fp"}[z.group()]
                r = [x for x in self._bul(yalin(k)[: -len(z.group())]) if x.cozum.get("enc0", "").endswith("dobj")]
                for x in r:
                    x.cozum["ek2"] = (z.group(), _NESNE[kisi])
                    x.okunus = ""
        return r[:10]

    def _bul(self, k):
        cozumler = self.coz.coz(k)
        lem = {}
        for c in cozumler:
            lem.setdefault(c["lex"] + "/" + c["pos"], c)
        once = self.once.get(yalin(k))
        cikti, gorulen = [], {}

        def ekle(s, puan, okunus, cozum):
            lex, yazi, tur, kok, anlam, bicim, elle, isk, n = s
            puan += 1.0 * bool(elle) + (6 if once and once == isk else 0)
            an = isk + ("fiil" if tur == "fiil" else "")
            if an in gorulen:  # aynı kelimenin ad ve sıfat hâli tek maddede toplanır
                x = gorulen[an]
                x.puan = max(x.puan, puan)
                x.kok, x.bicim = x.kok or kok, x.bicim or json.loads(bicim)
                if not elle or not x.elle:
                    return
                x.anlam += [a for a in json.loads(anlam) if a[0] not in {b[0] for b in x.anlam}]
                return
            x = Madde(yazi, tur, kok, json.loads(anlam), json.loads(bicim), puan, okunus, cozum)
            x.elle, x.isk = elle, isk
            if elle and yalin(yazi) == yalin(k) and not cozum.get("on") and cozum.get("vox") != "p" and cozum.get("num") not in ("p", "d"):
                x.okunus = _uydur(k, yazi)  # sözlükteki hâliyle yazılmış: elle konmuş hareke daha güvenilir
            gorulen[an] = x
            cikti.append(x)

        if lem:
            for s in sorted(self._satir(f"lex in ({','.join('?' * len(lem))})", list(lem)), key=lambda s: (-s[6], -s[8])):
                c = lem[s[0]]
                ekle(s, c["puan"], _uydur(k, c["hareke"]), c)
        # CAMeL'de bulunmayan maddeler: eklerini soyup yalın hâliyle ara
        for on, govde, son in self._soy(k):
            for s in self._satir("norm=? and (lex like '%/w%' or lex like '%/e')", (norm(govde),)):
                if s[2] == "fiil" and son or (on.endswith("ال") and s[2] == "fiil"):
                    continue
                p = -5.0 - 0.6 * len(on) - 0.8 * len(son) + min(2, s[8] / 500)
                parca = [a for a, h in (("wa_conj", "و"), ("fa_conj", "ف"), ("bi_prep", "ب"), ("ka_prep", "ك"), ("li_prep", "ل")) if h in on.replace("ال", "").replace("لل", "ل")]
                enc = {"ه": "3ms", "ها": "3fs", "هم": "3mp", "هما": "3d", "هن": "3fp", "ك": "2ms", "كم": "2mp", "نا": "1p", "ي": "1s"}.get(son)
                num = {"ان": "d", "ين": "p", "ون": "p", "ات": "p"}.get(son, "s")
                ekle(s, p, s[1] if not on and not son else "", {"on": tuple(parca), "enc0": enc + "_poss" if enc else "na", "num": num})
        cikti.sort(key=lambda x: -x.puan)
        if cikti:
            en = cikti[0].puan
            cikti = [x for x in cikti if x.puan > en - 8]
        return cikti

    @staticmethod
    def _soy(k):
        t = yalin(k)
        for on in ("", "و", "ف", "ال", "وال", "فال", "ب", "بال", "وبال", "ك", "كال", "ل", "لل", "ولل", "وب", "ول"):
            if not t.startswith(on):
                continue
            a = t[len(on):]
            for son in ("", "ه", "ها", "هم", "هما", "هن", "ك", "كم", "نا", "ي", "ان", "ين", "ون", "ات", "ا"):
                if a.endswith(son) and len(a) - len(son) >= 2:
                    g = a[: len(a) - len(son)]
                    yield on, g, son
                    if son and g.endswith("ت"):
                        yield on, g[:-1] + "ة", son

    def ibare(self, metin: str) -> tuple[str, str] | None:
        """Kalıp sözlüğünde birebir varsa (yazılışı, anlamı)."""
        n = norm(" ".join(KELIME.findall(metin)))
        for a in (n, re.sub("^[وف](?=.{4})", "", n)):
            r = self.db.execute("select yazi,anlam from ibare where norm=?", (a,)).fetchone()
            if r:
                return r
        return None

    def ibareler(self, metin: str) -> list[tuple[int, int, str, str]]:
        """Metnin içindeki kalıplar: (ilk kelime, son kelime + 1, yazılışı, anlamı); uzun olan önce."""
        k = [norm(x) for x in KELIME.findall(metin)]
        r, i = [], 0
        while i < len(k):
            for n in range(min(self.en_uzun, len(k) - i), 1, -1):
                s = self.db.execute("select yazi,anlam from ibare where norm=?", (" ".join(k[i : i + n]),)).fetchone()
                if s:
                    r.append((i, i + n, *s))
                    i += n - 1
                    break
            i += 1
        return r

    def kart(self, metin: str, cumle: str = "", ceviri: str = "") -> Kart | None:
        """Kelime ya da kısa ibare için kart; gösterecek bir şey yoksa None."""
        i = self.ibare(metin)
        k = Kart(metin, yazi=i[0] if i else "", anlam=i[1] if i else "")
        kelimeler = KELIME.findall(metin)
        if len(kelimeler) == 1:
            if not i:
                k.maddeler = self.kelime(metin, cumle, ceviri)
                k.akraba = self.akrabalar(k.maddeler[0].kok)[:6] if k.maddeler else []
        else:
            for w in kelimeler:
                m = self.kelime(w, cumle or metin, k.anlam or ceviri, 1)
                if m and m[0].tur not in _KUCUK:
                    k.maddeler.append(m[0])
        return k if k.anlam or k.maddeler else None

    def terimler(self, cumle: str) -> dict[str, str]:
        """Cümlede geçen ve çevirmenin sık şaşırdığı terimler: yazılışı → Türkçesi."""
        k = [yalin(x) for x in KELIME.findall(cumle)]
        sade = [x if x == "اليه" else re.sub("^[وف]?(ال|لل)", "", x) for x in map(norm, k)]
        r, i = {}, 0
        while i < len(k):
            for n in (3, 2, 1):
                tr = i + n <= len(k) and self.terim.get("=" + " ".join(sade[i : i + n]))
                if tr:
                    r[" ".join(k[i : i + n])] = tr
                    i += n
                    break
            else:
                a = self._adaylar(k[i])
                if a and a[0].isk in self.terim:
                    r[k[i]] = self.terim[a[0].isk]
                i += 1
        return r

    def akrabalar(self, kok: str) -> list[str]:
        r = self.db.execute("select sozler from akraba where kok=?", (kok,)).fetchone() if kok else None
        return json.loads(r[0]) if r else []


def kelime_sayisi(metin: str) -> int:
    return len(KELIME.findall(metin))


def _uydur(yazilan, cozulen):
    """Kitapta hareke tamsa kitabınkini, değilse çözümünkini göster."""
    return yazilan if len(yazilan) - len(yalin(yazilan)) >= len(yalin(yazilan)) - 1 else cozulen


def _govde(s):
    return {x[: max(4, len(x) - 2)] for x in re.findall(r"\w{3,}", s.lower().replace("i̇", "i"))}


def sonrasi(kelime: str, cumle: str, n: int = 5) -> list[str]:
    """Kelimeden sonra gelen birkaç kelime (kalıp aramak için)."""
    k = [yalin(x) for x in KELIME.findall(cumle)]
    a = yalin("".join(KELIME.findall(kelime)[:1]))
    i = next((i for i, x in enumerate(k) if x == a), None)
    if i is None:
        i = next((i for i, x in enumerate(k) if a and x.endswith(a)), None)
    return [] if i is None else k[i + 1 : i + 1 + n]


def _kalip_uyar(anlam: str, sonra: list[str]) -> bool:
    """"görüşünde olmak (ذهب إلى)" gibi anlamlarda ayraçtaki kalıp cümlede var mı."""
    m = re.search(r"\(([^)]*[ء-ي][^)]*)\)", anlam)
    if not m or not sonra:
        return False
    k = [yalin(x) for x in KELIME.findall(m[1])][1:]
    return bool(k) and all(any(y == x or (len(x) == 1 and y.startswith(x) and len(y) > 2) or (len(x) > 1 and y.startswith(x) and len(y) <= len(x) + 3) for y in sonra) for x in k)


def anlam_sec(maddeler: list[Madde], ceviri: str, sonra: list[str] = ()) -> bool:
    """Cümleye uyan anlamı öne alır: önce çeviride karşılığı geçen, yoksa kalıbı tutan."""
    t = " " + re.sub(r"[^\w]+", " ", _duz(ceviri))
    en, taban = (0, None, None), max((m.puan for m in maddeler), default=0)
    for mi, m in enumerate(maddeler):
        for ai, (a, _) in enumerate(m.anlam):
            p = 2.5 if _kalip_uyar(a, sonra) else 0
            for parca in re.split(r"[,;]", re.sub(r"\([^)]*\)", "", a)):
                kel = [re.sub(r"m[ea]k$", "", x) if len(x) > 4 else x for x in re.findall(r"\w+", _duz(parca))]
                kel = [x for x in kel if len(x) >= 2 and x not in ("bir", "olmak", "etmek", "şey", "ol", "et", "kendi", "kendisi")]
                if ceviri and kel and all(re.search(r"\s" + re.escape(_yumusak(x)) + (r"\b" if len(x) < 3 else ""), t) for x in kel):
                    p = max(p, min(12, sum(map(len, kel))) + 3)
            if p:
                p -= 0.8 * (taban - m.puan) + 0.4 * ai
                if p > en[0]:
                    en = (p, mi, ai)
    if en[1] is None:
        return False
    m = maddeler.pop(en[1])
    m.secili = en[2]
    maddeler.insert(0, m)
    return True


def _duz(t):
    """Eşleştirme için: küçük harf, düzeltme işareti ve kesme olmadan (Tâhâ = Taha)."""
    return t.replace("İ", "i").lower().translate(str.maketrans("âîû", "aiu", "'’\u0307"))


def _yumusak(x):
    """kitap → kita(p|b): ek alınca değişen son harfi atar."""
    return x[:-1] if len(x) > 3 and x[-1] in "pçtk" else x
