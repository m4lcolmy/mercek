#!/usr/bin/env python3
"""Uygulamanın okuma yolunu kırpıntı setinde dener.

    karsilastir_model.py [--sahne duz|masaustu|koyu] [--her N] model.onnx ...

masaustu: sayfa, koyu desenli bir masaüstünün üstünde dar bir pencerede durur. koyu: renkler ters.
"""
import sys
from functools import partial
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
from kos import kos, yukle


class Oku:
    def __init__(self, model, sahne="duz"):
        self.sahne, self.onbellek = sahne, {}
        from mercek.ocr import Okuyucu
        self.o = Okuyucu(1, Path(model))

    def __call__(self, gri, k):
        p, kutu = k["sayfa"], k["kutu"]
        if self.sahne != "duz":
            if p not in self.onbellek:
                self.onbellek[p] = sahnele(gri, self.sahne)
            gri, d = self.onbellek[p]
            kutu = [kutu[0] + d, kutu[1] + d, kutu[2] + d, kutu[3] + d]
        return self.o.oku_secim(gri, kutu)


def sahnele(gri, sahne, d=150):
    import cv2
    import numpy as np

    if sahne == "koyu":
        gri = (235 - gri.astype(np.float32) * 0.8).astype(np.uint8)  # beyaz kâğıt 31, siyah yazı 235 olur
    boy, en = gri.shape
    r = np.random.default_rng(1)
    zemin = cv2.resize(r.integers(20, 110, (9, 9), np.uint8), (en + 2 * d, boy + 2 * d), interpolation=cv2.INTER_CUBIC)
    for i in range(0, boy + 2 * d, 45):  # yan penceredeki yazılar
        cv2.putText(zemin, "Dosya Duzen lorem ipsum dolor", (4, i), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 230, 1, cv2.LINE_AA)
    zemin[d - 34 : d, d : d + en] = 200  # pencere başlığı
    zemin[d : d + boy, d : d + en] = gri
    return zemin, d


if __name__ == "__main__":
    import argparse

    a = argparse.ArgumentParser()
    a.add_argument("--sahne", default="duz")
    a.add_argument("--her", type=int, default=1)
    a.add_argument("--is", type=int, default=8, dest="is_")
    a.add_argument("model", nargs="+")
    a = a.parse_args()
    S = [k for i, k in enumerate(yukle()) if k["tur"] != "kelime" or i % 2 == 0][:: a.her]
    for m in a.model:
        kos(partial(Oku, m, a.sahne), f"{Path(m).stem} {a.sahne}", 12 if m == a.model[-1] else 0, S, a.is_)
