"""Harf düzeyinde Arapça dil modeli (n-gram). OCR'nin kararsız kaldığı harfte hangisinin olası olduğunu söyler."""

import re
from functools import lru_cache

import numpy as np

HARFLER = " ءآأؤإئابةتثجحخدذرزسشصضطظعغفقكلمنهوىي0"
SIMGE = {c: i + 1 for i, c in enumerate(HARFLER)}
_HAREKE = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640\u200c-\u200f]")
_RAKAM = re.compile("[0-9٠-٩۰-۹]+")
_DISI = re.compile(f"[^{HARFLER}]+")
_ESLE = str.maketrans("ٱیکە", "اىكه")


def sadele(t: str) -> str:
    """Harekesiz, noktalamasız metin; sayılar tek '0'."""
    t = _HAREKE.sub("", t.translate(_ESLE))
    return re.sub(" +", " ", _DISI.sub(" ", _RAKAM.sub("0", t))).strip()


class DilModeli:
    def __init__(self, yol):
        d = np.load(yol)
        self.n = int(d["derece"])
        self.k = [None] + [d[f"k{i}"] for i in range(1, self.n + 1)]
        self.p = [None] + [d[f"p{i}"] for i in range(1, self.n + 1)]
        self.b = [None, None] + [d[f"b{i}"] for i in range(2, self.n + 1)]
        self.w = [None, None] + [d[f"w{i}"] for i in range(2, self.n + 1)]
        self.olasilik = lru_cache(1 << 18)(self._olasilik)

    def _olasilik(self, gecmis: tuple, c: int) -> float:
        """log P(c | gecmis); gecmis en çok n-1 simge."""
        ceza = 0.0
        for n in range(min(len(gecmis) + 1, self.n), 0, -1):
            b = 0
            for s in gecmis[len(gecmis) - n + 1 :]:
                b = b << 6 | s
            k = b << 6 | c
            a = self.k[n]
            i = int(a.searchsorted(np.uint64(k)))
            if i < len(a) and int(a[i]) == k:
                return ceza + float(self.p[n][i])
            if n > 1:
                a = self.b[n]
                i = int(a.searchsorted(np.uint64(b)))
                if i < len(a) and int(a[i]) == b:
                    ceza += float(self.w[n][i])
        return ceza - 14.0
