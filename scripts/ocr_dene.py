#!/usr/bin/env python3
"""Waraqa'yı görüntülerde dener: her satırın kesiti ile okunan metni yan yana gösteren bir HTML yazar.

    .venv/bin/python scripts/ocr_dene.py deneme/goruntuler/*.png
"""
import base64, html, sys, time
from pathlib import Path

import cv2
from PIL import Image

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.ocr import Okuyucu


def main(yollar):
    t = time.perf_counter()
    okuyucu = Okuyucu()
    print(f"model yükleme: {time.perf_counter() - t:.2f} sn")
    parca = []
    for yol in map(Path, yollar):
        t = time.perf_counter()
        okunan = okuyucu.oku(yol)
        ms = (time.perf_counter() - t) * 1000
        en, boy = Image.open(yol).size
        bilgi = f"{en}×{boy} px, {len(okunan)} satır, {ms:.0f} ms"
        print(f"\n== {yol.name}: {bilgi}")
        satirlar = []
        for r in okunan:
            print(f"  [{r.guven:.2f}] {r.metin}")
            png = base64.b64encode(cv2.imencode(".png", r.kesit)[1]).decode()
            sinif = ' class="supheli"' if r.guven < 0.9 else ""
            satirlar.append(f'<div{sinif}><img src="data:image/png;base64,{png}"><p dir="rtl" lang="ar">{html.escape(r.metin)}</p><small>güven {r.guven:.2f}</small></div>')
        parca.append(f"<h2>{html.escape(yol.name)}</h2><p>{bilgi}</p>" + "".join(satirlar))
    cikti = KOK / "deneme/sonuc/ocr.html"
    cikti.write_text(
        '<!doctype html><html lang="tr"><meta charset="utf-8"><title>Waraqa denemesi</title><style>'
        "body{font:16px sans-serif;max-width:1000px;margin:2em auto;padding:0 1em;background:#fff;color:#222}"
        "div{border:1px solid #ccc;border-radius:6px;padding:.6em;margin:.6em 0;text-align:right}"
        "div.supheli{border-color:#c60;background:#fff6ea}img{max-width:100%}"
        "div p{font:26px 'Amiri','Noto Naskh Arabic',serif;margin:.3em 0}small{color:#666}</style>"
        + "".join(parca), encoding="utf-8")
    print(f"\n{cikti}")


main(sys.argv[1:])
