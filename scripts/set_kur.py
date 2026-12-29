#!/usr/bin/env python3
"""Tam sayfalardan, doğru metni bilinen kelime / ibare / satır kırpıntıları üretir.

Kelimelerin yeri, doğru metnin OCR modeline zorla hizalanmasıyla bulunur; kesim yerleri iki
kelime arasındaki en geniş boşluğa oturtulur. Kenar payları elle seçim gibi rastgeledir.
→ deneme/set/*.png ve deneme/set/set.json
"""
import json, random, sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.ocr import Okuyucu
from waraqa.alphabet import strip_diacritics
from waraqa.bidi import visual_label
from waraqa.ocr import PAD_RIGHT, line_crops, scale_to_height, to_gray

random.seed(7)
SET = KOK / "deneme/set"
ok = Okuyucu()
A = ok.ocr.alphabet
HAREKE = [i + 1 for i, c in enumerate(A) if strip_diacritics(c) == "" or 0x64B <= ord(c) <= 0x655 or ord(c) == 0x670]


def hizala(lp, hedef):
    """CTC zorla hizalama: her hedef karakterin çerçevesi."""
    lp = lp.copy()
    lp[:, 0] = np.logaddexp.reduce(np.concatenate([lp[:, :1], lp[:, HAREKE]], 1), axis=1)
    genis = [0]
    for h in hedef:
        genis += [h, 0]
    N, T = len(genis), len(lp)
    skor = np.full((T, N), -1e9)
    geri = np.zeros((T, N), int)
    skor[0, 0], skor[0, 1] = lp[0, 0], lp[0, genis[1]]
    for t in range(1, T):
        for s in range(N):
            adaylar = [s, s - 1] + ([s - 2] if genis[s] != 0 and s >= 2 and genis[s - 2] != genis[s] else [])
            en = max((a for a in adaylar if a >= 0), key=lambda a: skor[t - 1, a])
            skor[t, s], geri[t, s] = skor[t - 1, en] + lp[t, genis[s]], en
    s = N - 1 if skor[-1, N - 1] > skor[-1, N - 2] else N - 2
    yer = [[] for _ in hedef]
    for t in range(T - 1, -1, -1):
        if s % 2:
            yer[s // 2].append(t)
        s = geri[t, s]
    return [(min(y), max(y)) if y else None for y in yer]


def satir_yerleri(gri):
    for k in line_crops(gri, True, ok.ocr.finder.detect):
        # kesitin içi (dolgu olabilir) sayfada nerede
        ic = k[4:-4, 6:-6]
        r = cv2.matchTemplate(gri, ic, cv2.TM_SQDIFF)
        _, _, yer, _ = cv2.minMaxLoc(r)
        yield yer[0] - 6, yer[1] - 4, k.shape[1], k.shape[0]


def main():
    SET.mkdir(exist_ok=True)
    for f in SET.glob("*.png"):
        f.unlink()
    sayfa, metin = {}, None
    for s in (KOK / "deneme/sayfa_dogru.txt").read_text().splitlines():
        if s.startswith("# "):
            metin = sayfa.setdefault(s[2:], [])
        elif s:
            metin.append(s)
    kayit = []
    for ad, satirlar in sayfa.items():
        no = ad.split("(")[1][:2]
        renkli = np.array(Image.open(KOK / "deneme/goruntuler" / ad).convert("RGB"))
        gri = to_gray(renkli)
        yerler = list(satir_yerleri(gri))
        assert len(yerler) == len(satirlar), (ad, len(yerler), len(satirlar))
        for si, ((x, y, w, h), dogru) in enumerate(zip(yerler, satirlar)):
            x0, y0 = max(0, x), max(0, y)
            kesit = gri[y0 : y + h, x0 : x + w]
            girdi = scale_to_height(cv2.resize(kesit, None, fx=2, fy=2, interpolation=cv2.INTER_LANCZOS4))
            X = np.zeros((1, 1, 64, -(-(girdi.shape[1] + PAD_RIGHT) // 4) * 4), np.float32)
            X[0, 0, :, : girdi.shape[1]] = girdi
            lp, uz = ok.ocr.session.run(None, {"image": X, "widths": np.array([girdi.shape[1]])})
            lp = lp[0, : uz[0]]
            olcek = kesit.shape[1] / girdi.shape[1] * 4  # çerçeve → sayfa pikseli
            gorsel = visual_label(dogru.replace("\ufd41", "ه"))
            hedef = [A.index(c) + 1 for c in gorsel]
            yer = hizala(lp, hedef)
            murekkep = (kesit < (int(kesit.min()) + int(np.percentile(kesit, 95))) / 2).sum(0)
            kesim = [0]
            for i, c in enumerate(gorsel):  # görselde soldan sağa boşluklar
                if c != " " or yer[i] is None:
                    continue
                orta = (sum(yer[i]) / 2 + 0.5) * olcek
                a, b = int(max(kesim[-1] + 3, orta - 9)), int(min(len(murekkep) - 1, orta + 9))
                bos, en = [], (0, None)
                for xx in range(a, b + 1):
                    if murekkep[xx] == 0:
                        bos.append(xx)
                    if murekkep[xx] or xx == b:
                        if len(bos) > en[0]:
                            en = (len(bos), (bos[0] + bos[-1]) // 2)
                        bos = []
                kesim.append(en[1] if en[1] is not None else -1 - int(orta))  # negatif: temiz boşluk yok
            kesim.append(kesit.shape[1])
            kelimeler = dogru.split(" ")[::-1]  # soldan sağa (sayfalar baştan sona Arapça)
            if len(kesim) != len(kelimeler) + 1:
                print("atlandı", no, si, len(kesim), len(kelimeler))
                continue

            def ekle(tur, a, b):
                if kesim[a] < 0 or kesim[b] < 0:
                    return
                # kelimenin kendi mürekkebi + rastgele pay; komşu kelimeye en çok boşluğun yarısı kadar yaklaşır
                pay = lambda: random.randint(0, 5)
                sol = x0 + kesim[a] - (pay() if a == 0 else 0)
                sag = x0 + kesim[b] + (pay() if b == len(kelimeler) else 0)
                ust, alt = y0 - random.randint(-1, 5), y0 + kesit.shape[0] + random.randint(-1, 5)
                sol, ust = max(0, sol), max(0, ust)
                t = " ".join(kelimeler[a:b][::-1])
                if not any(c.isalnum() for c in t):
                    return
                isim = f"{no}_{si:02}_{tur}_{a:02}_{b:02}.png"
                Image.fromarray(renkli[ust:alt, sol:sag]).save(SET / isim)
                kayit.append({"dosya": isim, "sayfa": no, "tur": tur, "metin": t, "kutu": [sol, ust, min(sag, gri.shape[1]), min(alt, gri.shape[0])]})

            n = len(kelimeler)
            for a in range(n):
                ekle("kelime", a, a + 1)
            a = 0
            while a < n:
                b = min(n, a + random.randint(2, 5))
                if b - a > 1 and b - a < n:
                    ekle("ibare", a, b)
                a = b
            ekle("satir", 0, n)
    (SET / "set.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=0))
    from collections import Counter
    print(Counter((k["sayfa"], k["tur"]) for k in kayit))


main()
