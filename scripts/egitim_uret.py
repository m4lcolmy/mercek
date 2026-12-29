"""Ek eğitim için ekran görüntüsüne benzeyen sentetik Arapça satırlar üretir.

Metin Şamile kitaplarından, yazı tipleri açık lisanslı. Kullanıcının sayfaları kullanılmaz.
"""
import csv, html, io, os, random, re, subprocess, sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
FC = KOK / "models/yazitipi/fonts.conf"
if not FC.exists():
    FC.write_text(f'<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include>/etc/fonts/fonts.conf</include>'
                  f"<dir>{KOK}/models/yazitipi</dir><cachedir>{KOK}/models/yazitipi/onbellek</cachedir></fontconfig>")
os.environ["FONTCONFIG_FILE"] = str(FC)

import cairo, cv2, gi
import numpy as np
gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo
from waraqa.alphabet import normalize_label, strip_diacritics
from waraqa.ocr import scale_to_height
from mercek.dil import sadele
from mercek.ocr import buyut, satir_kes

ISARET = {"\ufd41": "ؓ", "\ufd40": "ؒ", "\ufd47": "ؑ"}  # görüntüdeki işaret → modelin alfabesindeki karşılığı
ISARET_TIP = ["Scheherazade New", "Lateef", "Noto Naskh Arabic", "Noto Sans Arabic", "Noto Kufi Arabic", "Kitab"]
SALAT_TIP = ISARET_TIP + ["Amiri", "Gulzar", "IBM Plex Sans Arabic"]
BITISEN = set("بتثجحخسشصضطظعغفقكلمنهيئ")
NESIH = re.compile("amiri|naskh|schehe|kitab|lateef|thabit|kacst(book|naskh|office|one|letter)|traditional|okuma|marka|harmattan|ruwudu", re.I)
KOTU = re.compile("shado|metal|ostorah|nastaliq|blaka|handjet|qahiri|kacst(pen|decor|poster|screen|farsi)|colored|jomhuria", re.I)


def yazi_tipleri():
    cikti = subprocess.run(["fc-list", ":lang=ar", "family", "file"], capture_output=True, text=True, env=os.environ).stdout
    aile = {s.split(":", 1)[1].split(",")[0].strip() for s in cikti.splitlines() if ":" in s}
    aile |= {s.split(":", 1)[1].split(",")[0].strip() for s in subprocess.run(
        ["fc-list", ":charset=0628", "family", "file"], capture_output=True, text=True, env=os.environ).stdout.splitlines()}
    aile = sorted(a for a in aile if a and not a.startswith("Free") and "Mono" not in a)
    return aile, [4.0 if NESIH.search(a) else 0.25 if KOTU.search(a) else 1.0 for a in aile]


def metinler():
    """Temiz satırlar; deneme sayfalarının cümleleri çıkarılmış."""
    onb = KOK / "models/egitim/metin.txt"
    if not onb.exists():
        from dil_modeli_kur import sizinti
        yasak = sizinti()
        csv.field_size_limit(1 << 30)
        with onb.open("w") as f:
            for yol in sorted((KOK / "models/derlem").glob("*.csv")):
                for r in csv.DictReader(io.StringIO(yol.read_bytes()[:14_000_000].decode("utf-8", "ignore"))):
                    t = " ".join((r.get("text") or "").split())
                    k = sadele(t).split()
                    if len(t) > 60 and not any(tuple(k[i : i + 7]) in yasak for i in range(len(k) - 6)):
                        f.write(t + "\n")
    return onb.read_text().splitlines()


class Uretici:
    def __init__(self, alfabe, tohum=0):
        self.r = random.Random(tohum)
        self.n = np.random.default_rng(tohum)
        self.satir = metinler()
        self.isaretli = [s for s in self.satir if re.search("رضي الله عنه |رحمه الله|عليه السلام", strip_diacritics(s[:4000]))]
        self.aile, self.agirlik = yazi_tipleri()
        self.alfabe = set(alfabe)

    def metin(self):
        r = self.r
        isaretli = r.random() < 0.22
        t = r.choice(self.isaretli if isaretli else self.satir)
        n = r.choices([1, r.randint(2, 5), r.randint(6, 15)], [12, 28, 60])[0]
        if isaretli:
            t = strip_diacritics(t)
            for a, b in (("رضي الله عنه", "\ufd41"), ("رحمه الله", "\ufd40"), ("عليه السلام", "\ufd47"), ("صلى الله عليه وسلم", "ﷺ")):
                t = re.sub(a + r"(?!\w)", b, t)
            k = t.split()
            yer = [i for i, x in enumerate(k) if x[0] in "\ufd41\ufd40\ufd47ﷺ"]
            i = max(0, r.choice(yer) - r.randint(0, n)) if yer else 0
        else:
            if r.random() < 0.4:
                t = strip_diacritics(t)
            if r.random() < 0.5:
                t = t.replace("صلى الله عليه وسلم", "ﷺ")
            k = t.split()
            i = r.randrange(max(1, len(k) - n))
        t = " ".join(k[i : i + n])
        if r.random() < 0.06:
            no = r.randint(1, 9)
            t += f"({no})" if r.random() < 0.5 else " (" + "٠١٢٣٤٥٦٧٨٩"[no] + ")"
        if r.random() < 0.15:
            t = re.sub(r"ي\b", "ى", t)
        return t

    def etiket(self, t):
        for a, b in ISARET.items():
            t = t.replace(a, b)
        return normalize_label(t.replace("ـ", ""))

    def ciz(self, t, boy, ust_isaret):
        """Yazıyı boy pikselde çizer: (kâğıt 0..1 kaplama maskesi, işaret maskesi)."""
        r = self.r
        if r.random() < 0.25:  # keşide
            c = list(t)
            for _ in range(r.randint(1, 4)):
                yer = [i for i in range(len(c) - 1) if c[i][-1] in BITISEN and re.match("[ء-ي]", c[i + 1]) and c[i + 1] != "ء"]
                if yer:
                    c[r.choice(yer)] += "ـ" * r.randint(1, 3)
            t = "".join(c)
        aile = r.choices(self.aile, self.agirlik)[0]
        kalin = r.choice(["normal", "normal", "normal", "bold", "600"])
        ozellik = r.choice(["", "", "", "ss01", "ss02", "ss03", "ss04", "salt", "swsh", "dlig"])
        bicim = f'font_family="{html.escape(aile)}" weight="{kalin}"' + (f' font_features="{ozellik}=1"' if ozellik else "")
        govde = ""
        for x in re.split("([\ufd40\ufd41\ufd47ﷺ]|\\(\\d\\)$)", t):
            if x and x in "\ufd40\ufd41\ufd47ﷺ":
                govde += f'<span font_family="{r.choice(SALAT_TIP if x == "ﷺ" else ISARET_TIP)}" foreground="#ff0000">{x}</span>'
            elif re.fullmatch(r"\(\d\)", x):
                govde += f'<span size="60%" rise="{int(boy * 0.35 * 1000)}">{x}</span>'
            else:
                govde += html.escape(x)
        yuzey = cairo.ImageSurface(cairo.FORMAT_RGB24, 10, 10)
        for gecis in range(2):
            c = cairo.Context(yuzey)
            c.set_source_rgb(0, 0, 1); c.paint()
            l = PangoCairo.create_layout(c)
            d = Pango.FontDescription(); d.set_absolute_size(boy * Pango.SCALE)
            l.set_font_description(d); l.set_single_paragraph_mode(True)
            l.set_markup(f"<span {bicim}>{govde}</span>", -1)
            if gecis:
                c.set_source_rgb(0, 1, 0); c.move_to(boy, boy * 0.5); PangoCairo.show_layout(c, l)
                break
            w, h = l.get_pixel_size()
            if w > 6000 or w < 3:
                return None
            yuzey = cairo.ImageSurface(cairo.FORMAT_RGB24, int(w + 2 * boy), int(h + boy))
        a = np.ndarray((yuzey.get_height(), yuzey.get_stride() // 4, 4), np.uint8, yuzey.get_data())[:, : yuzey.get_width()]
        if l.get_unknown_glyphs_count():
            return None
        return 1 - a[..., 0] / 255.0, a[..., 2] / 255.0  # mavi eksilmesi = mürekkep; kırmızı = işaret

    def ornek(self):
        """(gri ekran görüntüsü, etiket) ya da None"""
        r, n = self.r, self.n
        t = self.metin()
        e = self.etiket(t)
        if not e or any(c not in self.alfabe for c in e) or not re.search(r"\w", strip_diacritics(e)):
            return None
        boy = r.randint(15, 34)
        tarama = r.random() < 0.5
        k = 4 if tarama else 1
        m = self.ciz(t, boy * k, None)
        if m is None or m[0].max() < 0.5:
            return None
        m, isaret = m[0].astype(np.float32), m[1].astype(np.float32)
        if tarama:  # basılı sayfanın taranıp küçültülmüş hâli
            m = cv2.GaussianBlur(m, (0, 0), r.uniform(0.6, 2.2))
            leke = cv2.GaussianBlur(n.normal(0, 1, m.shape).astype(np.float32), (0, 0), r.uniform(1, 3))
            m = m + leke / (leke.std() + 1e-6) * r.uniform(0, 0.16)
            es = r.uniform(0.35, 0.65)
            m = (m > es).astype(np.float32) if r.random() < 0.7 else np.clip((m - es) * r.uniform(2, 6) + 0.5, 0, 1)
            aci = r.uniform(-0.4, 0.4)
            H, W = m.shape
            m = cv2.warpAffine(m, cv2.getRotationMatrix2D((W / 2, H / 2), aci, 1), (W, H))
            m = cv2.resize(m, (max(8, W // k), max(8, H // k)), interpolation=r.choice([cv2.INTER_AREA, cv2.INTER_LINEAR]))
            isaret = None
        kagit, murekkep = r.uniform(225, 255), r.uniform(0, 70)
        if not tarama and r.random() < 0.35:  # renkli yazı griye düşünce açılır (kırmızı ≈ 76)
            murekkep = r.uniform(60, 110)
        zemin = np.full(m.shape, kagit, np.float32)
        if r.random() < 0.3:
            leke = cv2.GaussianBlur(n.normal(0, 1, m.shape).astype(np.float32), (0, 0), r.uniform(3, 14))
            zemin += leke / (leke.std() + 1e-6) * r.uniform(1, 7)
        renk = np.full(m.shape, murekkep, np.float32)
        if isaret is not None and r.random() < 0.6:
            renk = np.where(isaret > 0.3, r.uniform(60, 130), renk)
        g = zemin * (1 - m) + renk * m
        if r.random() < 0.25:
            g = cv2.GaussianBlur(g, (0, 0), r.uniform(0.3, 0.7))
        g = np.clip(g + n.normal(0, r.uniform(0, 3), g.shape), 0, 255).astype(np.uint8)
        if r.random() < 0.15:
            g = cv2.imdecode(cv2.imencode(".jpg", g, [cv2.IMWRITE_JPEG_QUALITY, r.randint(40, 90)])[1], 0)
        return g, e

    def girdi(self):
        """Uygulamanın yaptığı gibi büyütülüp kırpılmış 64 piksellik satır (0 kâğıt, 1 mürekkep) ve etiketi."""
        while True:
            o = self.ornek()
            if o is None:
                continue
            kesit, _ = satir_kes(buyut(o[0]))
            if min(kesit.shape) < 8:
                continue
            x = scale_to_height(kesit)
            if self.r.random() < 0.4:  # kırpma payı oynasın
                p = self.r.randint(-4, 6)
                y = np.pad(x, ((p, p), (0, 0))) if p > 0 else x[-p : 64 + p] if p else x
                x = cv2.resize(y, (x.shape[1], 64), interpolation=cv2.INTER_AREA)
            if x.shape[1] <= 1900:
                return x, o[1]


if __name__ == "__main__":
    import json, time
    import onnxruntime as ort
    A = json.loads(ort.InferenceSession(str(KOK / "models/waraqa/v1.onnx"), providers=["CPUExecutionProvider"]).get_modelmeta().custom_metadata_map["alphabet"])
    u = Uretici(A, 5)
    print(len(u.satir), len(u.isaretli), len(u.aile), u.aile)
    im = cairo.ImageSurface(cairo.FORMAT_RGB24, 1560, 24 * 62); c = cairo.Context(im)
    c.set_source_rgb(.85, .85, .85); c.paint(); i = 0; t = time.time()
    while i < 48:
        o = u.ornek()
        if o is None:
            continue
        x, y = i % 2 * 780, i // 2 * 62
        g = o[0]
        olc = min(1, 38 / g.shape[0], 770 / g.shape[1])
        g = cv2.cvtColor(cv2.resize(g, None, fx=olc, fy=olc, interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGRA).copy()
        c.set_source_surface(cairo.ImageSurface.create_for_data(g, cairo.FORMAT_RGB24, g.shape[1], g.shape[0]), x, y); c.paint()
        l = PangoCairo.create_layout(c); l.set_font_description(Pango.FontDescription("Noto Naskh Arabic 10")); l.set_text(o[1][:110], -1)
        c.set_source_rgb(0, 0, 1); c.move_to(x + 4, y + 36); PangoCairo.show_layout(c, l); i += 1
    print((time.time() - t) / 48 * 1000, "ms/örnek"); im.write_to_png(sys.argv[1])
