#!/usr/bin/env python3
"""OCR'yi elle doğrulanmış metinlerle (deneme/dogru.json) karşılaştırır: hata sayısı ve süre."""
import json, re, sys, time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.ocr import Okuyucu

HAREKE = re.compile("[\u064b-\u0652\u0670]")


def uzaklik(a, b):
    onceki = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        simdi = [i]
        for j, y in enumerate(b, 1):
            simdi.append(min(onceki[j] + 1, simdi[-1] + 1, onceki[j - 1] + (x != y)))
        onceki = simdi
    return onceki[-1]


dosya = Path(sys.argv[1]) if len(sys.argv) > 1 else KOK / "deneme/dogru.json"
klasor = Path(sys.argv[2]) if len(sys.argv) > 2 else KOK / "deneme/goruntuler"
okuyucu, th, tt = Okuyucu(), 0, 0
for ad, dogru in json.loads(dosya.read_text()).items():
    okuyucu.oku(klasor / ad)
    t = time.perf_counter()
    satirlar = okuyucu.oku(klasor / ad)
    ms = (time.perf_counter() - t) * 1000
    metin = " ".join(s.metin for s in satirlar)
    h, k = uzaklik(HAREKE.sub("", metin), HAREKE.sub("", dogru)), uzaklik(metin, dogru)
    th, tt = th + h, tt + k
    print(f"{ad:24} {len(satirlar)} satır {ms:5.0f} ms  harf hatası {h}  harekeyle {k}" + (f"  → {metin}" if k and len(satirlar) == 1 else ""))
print(f"TOPLAM harf hatası {th}, harekeyle {tt}")
