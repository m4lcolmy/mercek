"""Ekrandan seçilen alandaki Arapça yazıyı okur (Waraqa, yalnız işlemci).

Seçim çoğu zaman tek kelimedir ve dar bir kare, modelin yazının boyunu kestirmesine yetmez.
Bu yüzden ekranın tamamı verilir: seçimin üstünde durduğu satır çevresiyle birlikte okunur,
sonra yalnız seçilen kelimeler döndürülür.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import waraqa.ocr as w
from waraqa.bidi import logical_from_visual

from .coz import Cozucu
from .dil import DilModeli, sadele

KOK = Path(__file__).resolve().parent.parent
MODEL = KOK / "models/waraqa"
DIL = KOK / "models/dil/harf.npz"
SONEK = frozenset((KOK / "models/dil/sonek.txt").read_text().split())
# Modelin tek karakterle yazdığı işaretler → ekranda gösterilecek karşılıkları
ISARET = str.maketrans({"ؓ": "\ufd41", "ؒ": "\ufd40", "ؑ": "\ufd47"})
KAGIT_KENARI = 96
EMIN = 0.9  # bundan emin okuma yeterli sayılır, yeniden bakılmaz
CEVRE_EN = 14  # seçimin iki yanına eklenen pay (satır boyu cinsinden)


def _hizli_kagit(gri: np.ndarray) -> np.ndarray:
    """waraqa._paper ile aynı iş (yazısız kâğıt rengi), ama küçültülmüş görüntüde.

    Özgünü, görüntü büyüdükçe çok yavaşlayan geniş bir çekirdek kullanıyor.
    """
    oran = min(gri.shape) / KAGIT_KENARI
    if oran <= 1:
        return _ozgun_kagit(gri)
    boy, en = gri.shape
    kucuk = cv2.resize(gri, (max(8, round(en / oran)), max(8, round(boy / oran))), interpolation=cv2.INTER_AREA)
    return cv2.resize(_ozgun_kagit(kucuk), (en, boy), interpolation=cv2.INTER_LINEAR)


_ozgun_kagit = w._paper
w._paper = _hizli_kagit


@dataclass(frozen=True)
class Satir:
    metin: str
    guven: float
    kesit: np.ndarray


def buyut(g: np.ndarray, k: float = 2) -> np.ndarray:
    return cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4)


def bantlar(gri: np.ndarray, bulucu) -> list[tuple[int, int]]:
    """Görüntüdeki yazı satırlarının [üst, alt) aralıkları (waraqa.line_crops'un ilk yarısı)."""
    g = w.normalize_contrast(gri)
    if min(g.shape) < 4 or int(g.max()) - int(g.min()) < 25:
        return []
    bulanik = g if min(g.shape) < 36 else cv2.medianBlur(g, 3)
    otsu, _ = cv2.threshold(bulanik, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    lo, hi = float(bulanik.min()), float(np.percentile(bulanik, 99))
    esik = min(otsu, lo + w.INK_LEVEL * (hi - lo))
    murekkep = w._preserve_thin_strokes(g <= esik, bulanik <= esik)
    sonuc = w.text_bands(murekkep)
    kutular = bulucu(g)
    satirlar = w.finder_rows(kutular, murekkep)
    if len(satirlar) > len(sonuc) and w._ink_in(kutular, murekkep) >= w.FINDER_INK:
        sonuc = satirlar
    return sonuc


def _kagit_boyu(uyuyor: np.ndarray, bas: int, yon: int, son: int, sabir: int) -> int:
    """bas'tan son'a doğru, kâğıt rengi arka arkaya `sabir` sıra kaybolana dek ilerler."""
    kayip = 0
    for i in range(bas, son, yon):
        kayip = 0 if uyuyor[i] else kayip + 1
        if kayip == sabir:
            return i - (sabir - 1) * yon
    return son


def sayfa(gri: np.ndarray, kutu, pay_x: int, pay_y: int):
    """Seçimin çevresinden aynı kâğıtta kalan bölge ve ona göre seçim kutusu.

    Ekranda kitabın yanında masaüstü, pencere kenarı, başka pencere olabilir; bunlar satır bulmayı
    bozar. Koyu zemindeki açık yazı ters çevrilir.
    """
    boy, en = gri.shape
    x0, y0, x1, y1 = max(0, kutu[0]), max(0, kutu[1]), min(en, kutu[2]), min(boy, kutu[3])
    ic = gri[y0:y1, x0:x1]
    sayim = np.convolve(np.bincount(ic.ravel(), minlength=256), np.ones(9), "same")
    kagit = int(sayim.argmax())
    sabir = max(8, round(0.4 * min(y1 - y0, 60)))  # kalın bir harften geniş boşluk = kâğıt bitti
    X0, X1, Y0, Y1 = max(0, x0 - pay_x), min(en, x1 + pay_x), max(0, y0 - pay_y), min(boy, y1 + pay_y)
    yakin = np.abs(gri[Y0:Y1, X0:X1].astype(np.int16) - kagit) <= 40
    sutun = yakin[y0 - Y0 : y1 - Y0].mean(0) > 0.3
    orta = (x0 + x1) // 2 - X0  # ortadan dışa: seçim pencere kenarını biraz aşmış da olabilir
    sol, sag = _kagit_boyu(sutun, orta, -1, -1, sabir) + 1, _kagit_boyu(sutun, orta, 1, len(sutun), sabir)
    if sag - sol < 0.5 * (x1 - x0):  # kâğıt rengi güvenilir değil: seçimle yetin
        sol, sag = x0 - X0, x1 - X0
    a, b = max(sol, x0 - X0), max(sol + 1, min(sag, x1 - X0))
    satir = yakin[:, a:b].mean(1) > 0.3
    orta = (y0 + y1) // 2 - Y0
    ust, alt = _kagit_boyu(satir, orta, -1, -1, sabir) + 1, _kagit_boyu(satir, orta, 1, len(satir), sabir)
    if alt - ust < 0.5 * (y1 - y0):
        ust, alt = y0 - Y0, y1 - Y0
    bolge = gri[Y0 + ust : Y0 + alt, X0 + sol : X0 + sag]
    if kagit < 110:
        bolge = 255 - bolge
    X0, Y0 = X0 + sol, Y0 + ust
    en, boy = sag - sol, alt - ust
    return bolge, (max(0, x0 - X0), max(0, y0 - Y0), min(en, x1 - X0), min(boy, y1 - Y0))


class Okuyucu:
    def __init__(self, threads: int = 8, model: Path | None = None, dil: DilModeli | None = None):
        self.ocr = w.Waraqa(model or MODEL / "mercek.onnx", threads=threads, lines=MODEL / "lines.onnx")
        self.cozucu = Cozucu(self.ocr.alphabet, dil or DilModeli(DIL))

    # --- yalnız kare verildiğinde (çevresi bilinmiyor) ---
    def oku(self, goruntu) -> list[Satir]:
        gri = w.to_gray(goruntu)
        satirlar = w.line_crops(gri, True, self.ocr.finder.detect)
        kaynak = [gri] if len(satirlar) == 1 else satirlar
        cikti = []
        for k in kaynak:
            kesit, _ = satir_kes(buyut(k))
            lp, _ = self.olasilik(kesit)
            ks, yer = self.cozucu.coz(lp)
            metin = kirp(self.ocr.alphabet, ks, yer, -1, len(lp))
            if metin:
                cikti.append(Satir(metin, float(np.exp(lp.max(-1)).mean()), kesit))
        return cikti

    # --- ekranın tamamı ve seçim verildiğinde ---
    def sec(self, gri: np.ndarray, kutu, cevre: float = CEVRE_EN) -> list[tuple[np.ndarray, float, float]]:
        """Seçimin satırları: (2 kat büyütülmüş satır kesiti, seçimin sol ve sağ sınırı kesitte oran olarak)."""
        x0, y0, x1, y1 = kutu
        h = min(y1 - y0, 60)
        pencere, (x0, y0, x1, y1) = sayfa(gri, kutu, round(cevre * h), h if cevre else 0)
        sonuc = []
        hepsi = bantlar(pencere, self.ocr.finder.detect)
        for i, (a, b) in enumerate(hepsi):
            ortak = min(b, y1) - max(a, y0)
            if ortak < 0.55 * (b - a):
                # Birbirine yapışmış satırlar tek bant sayılmış olabilir: seçimin boyuna indir
                if b - a < 1.5 * (y1 - y0) or ortak < 0.5 * (y1 - y0):
                    continue
                a, b = max(a, y0), min(b, y1)
                sonuc.append((pencere[a:b], x0, x1))
                continue
            ust = (hepsi[i - 1][1] + a) // 2 if i else max(0, a - (b - a) // 2)
            alt = (b + hepsi[i + 1][0]) // 2 if i + 1 < len(hepsi) else min(len(pencere), b + (b - a) // 2)
            sonuc.append((pencere[ust:alt], x0, x1))
        return sonuc

    def oku_secim(self, gri: np.ndarray, kutu) -> str:
        return self.oku_cevreli(gri, kutu)[0]

    def oku_cevreli(self, gri: np.ndarray, kutu) -> tuple[str, str]:
        """Seçimdeki metin ve aynı satırda çevresiyle birlikte okunan hâli. Geniş çevre çoğu zaman en iyisidir; okuyucu emin değilse daralıp yeniden bakar."""
        en_iyi = ("", 0.0, "")
        for cevre in (CEVRE_EN, 2, 0):
            metinler, guvenler, cevreler = [], [], []
            for satir, sol, sag in self.sec(gri, kutu, cevre):
                kesit, kx = satir_kes(buyut(satir))
                metin, guven, cevresi = self.secileni_oku(kesit, sol * 2 - kx, sag * 2 - kx)
                if metin:
                    metinler.append(metin)
                    cevreler.append(cevresi)
                    guvenler.append((guven, len(metin)))
            if metinler:
                guven = sum(g * n for g, n in guvenler) / sum(n for _, n in guvenler)
                if guven > en_iyi[1] + 0.02:
                    en_iyi = ("\n".join(metinler), guven, "\n".join(cevreler))
            if en_iyi[1] >= EMIN:
                break
        if not en_iyi[0]:  # satır bulunamadı: yalnız seçilen kareye bak
            bolge, (x0, y0, x1, y1) = sayfa(gri, kutu, 0, 0)
            m = "\n".join(s.metin for s in self.oku(bolge[y0:y1, x0:x1]))
            return m, m
        return en_iyi[0], en_iyi[2]

    def olasilik(self, kesit: np.ndarray) -> tuple[np.ndarray, float]:
        """CTC günlük olasılıkları ve bir çerçevenin kesitteki piksel genişliği.

        Satır üç küçük farkla (olduğu gibi, keskin, dar paylı) okunup olasılıkları ortalanır.
        """
        en = min(self.ocr.max_width, max(8, round(kesit.shape[1] * 64 / kesit.shape[0])))
        pay = round(0.07 * len(kesit))
        keskin = cv2.addWeighted(kesit, 1.8, cv2.GaussianBlur(kesit, (0, 0), 1.5), -0.8, 0)
        X = np.zeros((3, 1, 64, w._round_up(en + w.PAD_RIGHT, 4)), np.float32)
        for i, k in enumerate((kesit, keskin, kesit[pay : len(kesit) - pay])):
            k = cv2.resize(k, (en, 64), interpolation=cv2.INTER_AREA if len(k) > 64 else cv2.INTER_CUBIC)
            X[i, 0, :, :en] = 1 - k.astype(np.float32) / 255
        lp, n = self.ocr.session.run(None, {"image": X, "widths": np.full(3, en, np.int64)})
        return np.logaddexp.reduce(lp[:, : n[0]].astype(np.float32), axis=0) - np.log(3), 4 * kesit.shape[1] / en

    def secileni_oku(self, kesit, sol, sag) -> tuple[str, float, str]:
        """Seçilen kelimeler, okuyucunun ortalama güveni (0..1) ve satırın okunan bölümü."""
        lp, cerceve = self.olasilik(kesit)
        sol, sag = sol / cerceve, sag / cerceve
        a, b = max(0, int(sol) - 60), int(sag) + 60  # seçimin iki yanından birkaç kelime bağlam yeter
        ks, yer = self.cozucu.coz(lp[a:b])
        ic = lp[max(0, int(sol)) : max(1, int(sag) + 1)]
        guven = float(np.exp(ic.max(-1)).mean()) if len(ic) else 0.0
        # Kesilen uçlarda yarım kelime kalabilir; sayfa kenarına dayanmayan uçtan bir kelime payı atılır
        cevre = kirp(self.ocr.alphabet, ks, yer, 12 if a else -1, (b - a - 12) if b < len(lp) else len(lp) + 1)
        return kirp(self.ocr.alphabet, ks, yer, sol - a, sag - a), guven, cevre


def satir_kes(gri: np.ndarray) -> tuple[np.ndarray, int]:
    """Tek satırı eğitimdeki paylarla kırpar; kesiti ve sol kenarının görüntüdeki yerini verir.

    waraqa.line_crops'un tek satırlık hâli (Apache-2.0); farkı konumu da döndürmesi.
    """
    g, okunacak = w.normalize_contrast(gri), w.normalize_contrast(gri, gentle=True)
    if min(g.shape) < 4 or int(g.max()) - int(g.min()) < 25:
        return okunacak, 0
    bulanik = g if min(g.shape) < 36 else cv2.medianBlur(g, 3)
    otsu, _ = cv2.threshold(bulanik, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    lo, hi = float(bulanik.min()), float(np.percentile(bulanik, 99))
    siki, gevsek = min(otsu, lo + w.INK_LEVEL * (hi - lo)), min(otsu, lo + 0.8 * (hi - lo))
    murekkep = w._preserve_thin_strokes(g <= siki, bulanik <= siki)
    yumusak = w._joined(g <= gevsek, murekkep)
    bant = w.text_bands(murekkep)
    if not bant:
        return okunacak, 0
    ust, alt = max(bant, key=lambda r: r[1] - r[0])
    boy, en = g.shape
    sutun = np.flatnonzero(murekkep[ust:alt].any(axis=0))
    if not len(sutun):
        return okunacak, 0
    buyu = max(1, round(w.GROW * (alt - ust)))
    sol, sag = int(sutun[0]), int(sutun[-1]) + 1
    gerek = max(1, 0.003 * (sag - sol))
    t, b = ust, alt
    while t > max(0, ust - buyu) and yumusak[t - 1, sol:sag].sum() >= gerek:
        t -= 1
    while b < min(boy, alt + buyu) and yumusak[b, sol:sag].sum() >= gerek:
        b += 1
    while sol > max(0, sutun[0] - buyu) and yumusak[t:b, sol - 1].any():
        sol -= 1
    while sag < min(en, sutun[-1] + 1 + buyu) and yumusak[t:b, sag].any():
        sag += 1
    pv, ph = max(2, round(0.2 * (b - t))), max(2, round(0.4 * (b - t)))
    y0, y1, x0, x1 = t - pv, b + pv, sol - ph, sag + ph
    kesit = okunacak[max(0, y0) : y1, max(0, x0) : x1]
    kesit = cv2.copyMakeBorder(kesit, max(0, -y0), max(0, y1 - boy), max(0, -x0), max(0, x1 - en),
                               cv2.BORDER_CONSTANT, value=int(np.percentile(kesit, 90)))
    return kesit, x0


def coz(lp: np.ndarray) -> tuple[list[int], list[float]]:
    """Açgözlü CTC çözümü: karakter numaraları ve orta çerçeveleri (soldan sağa)."""
    en = lp.argmax(-1)
    ks, yer, once = [], [], 0
    for t, k in enumerate(en):
        if k and k != once:
            ks.append(int(k)); yer.append([t, t])
        elif k:
            yer[-1][1] = t
        once = k
    return ks, [(a + b) / 2 for a, b in yer]


_HAREKE_KUMESI = re.compile("[\u064b-\u0655\u0670]{2,}")


_KELIME = re.compile("[ء-غف-ي\u064b-\u0652\u0670]+")
_SAYI = re.compile("[0-9٠-٩]+")
_RAKAM = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def _sonek(m: re.Match) -> str:
    """مدرست → مدرسة, فى → في; harf sükûnluysa (حَرَكَتْ) fiildir, dokunulmaz."""
    k = m[0]
    if sadele(k).strip() not in SONEK:
        return k
    i = max(k.rfind("ت"), k.rfind("ى"))
    return k if "\u0652" in k[i:] else k[:i] + ("ة" if k[i] == "ت" else "ي") + k[i + 1 :]


def duzelt(t: str) -> str:
    """Çift harekeyi teke indirir, kelime sonunu ve karışık yazılmış sayıları düzeltir."""
    t = _HAREKE_KUMESI.sub(lambda m: "".join(dict.fromkeys(m[0])), t)
    t = _SAYI.sub(lambda m: m[0].translate(_RAKAM) if re.search("[٠-٩]", m[0]) else m[0], t)
    return _KELIME.sub(_sonek, t)


def kirp(alfabe, ks, yer, sol, sag) -> str:
    """Görsel sıradaki karakterlerden, çoğunluğu seçimin içinde kalan kelimeleri alır."""
    kelimeler, simdi = [], []
    for k, t in zip(ks, yer):
        if alfabe[k - 1] == " ":
            kelimeler.append(simdi); simdi = []
        else:
            simdi.append((alfabe[k - 1], t))
    kelimeler.append(simdi)
    secilen = [x for x in kelimeler if x and sum(sol <= t <= sag for _, t in x) > 0.5 * len(x)]
    return duzelt(logical_from_visual(" ".join("".join(c for c, _ in x) for x in secilen)).strip().translate(ISARET))
