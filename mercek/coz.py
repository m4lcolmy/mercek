"""CTC çıktısını harf dil modeliyle birlikte çözen ışın araması."""

from math import inf, log

import numpy as np

from .dil import SIMGE, DilModeli

_ESLE = {"ی": "ى", "ک": "ك", "ە": "ه", "ٱ": "ا"}
BOSLUK = SIMGE[" "]


def _topla(a, b):
    if a < b:
        a, b = b, a
    return a if b == -inf else a + log(1 + np.exp(b - a))


class Cozucu:
    def __init__(self, alfabe, dil: DilModeli, alfa=0.25, beta=0.4, isin=12, esik=5e-4):
        self.dil, self.alfa, self.beta, self.isin, self.esik = dil, alfa, beta, isin, log(esik)
        self.simge = [None] * (len(alfabe) + 1)
        for i, c in enumerate(alfabe):
            c = _ESLE.get(c, c)
            if c in "0123456789٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹":
                c = "0"
            self.simge[i + 1] = SIMGE.get(c)

    def coz(self, lp: np.ndarray) -> tuple[list[int], list[int]]:
        """lp: (çerçeve, sınıf). Karakter numaraları ve çerçeveleri, soldan sağa."""
        n = self.dil.n - 1
        # ışın: önek → [boşla biten, harfle biten, dil puanı, dil geçmişi]
        isinlar = {(): [0.0, -inf, 0.0, (BOSLUK,)]}
        yerler = {(): ()}
        for t in range(len(lp)):
            satir = lp[t]
            bos = float(satir[0])
            if bos > -0.002:
                for v in isinlar.values():
                    v[0], v[1] = _topla(v[0], v[1]) + bos, -inf
                continue
            adaylar = [int(k) for k in np.flatnonzero(satir > self.esik) if k]
            yeni = {}
            for onek, (pb, pn, dp, gec) in isinlar.items():
                son = onek[-1] if onek else 0
                v = yeni.get(onek)
                if v is None:
                    v = yeni[onek] = [-inf, -inf, dp, gec]
                v[0] = _topla(v[0], _topla(pb, pn) + bos)
                if son:
                    v[1] = _topla(v[1], pn + float(satir[son]))
                for k in adaylar:
                    p = float(satir[k]) + (pb if k == son else _topla(pb, pn))
                    if p == -inf:
                        continue
                    o2 = onek + (k,)
                    v = yeni.get(o2)
                    if v is None:
                        s = self.simge[k]
                        if s is None or (s == BOSLUK and gec[-1] == BOSLUK) or (s == SIMGE["0"] and gec[-1] == s):
                            v = [-inf, -inf, dp, gec]
                        else:
                            v = [-inf, -inf, dp + self.alfa * self.dil.olasilik(gec, s) + self.beta, (gec + (s,))[-n:]]
                        yeni[o2] = v
                        if o2 not in yerler:
                            yerler[o2] = yerler[onek] + (t,)
                    v[1] = _topla(v[1], p)
            sirali = sorted(yeni.items(), key=lambda kv: -(_topla(kv[1][0], kv[1][1]) + kv[1][2]))[: self.isin]
            isinlar = dict(sirali)
            yerler = {o: yerler[o] for o in isinlar}

        def son_puan(kv):
            pb, pn, dp, gec = kv[1]
            bitis = 0.0 if gec[-1] == BOSLUK else self.alfa * self.dil.olasilik(gec, BOSLUK) + self.beta
            return _topla(pb, pn) + dp + bitis

        en = max(isinlar.items(), key=son_puan)[0]
        return list(en), list(yerler[en])
