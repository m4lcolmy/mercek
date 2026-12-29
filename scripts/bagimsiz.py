#!/usr/bin/env python3
"""Ayar yapılırken hiç bakılmayan, başkalarının yayımladığı görüntülerde harf hatası.

    .venv/bin/python scripts/bagimsiz.py [yöntem:model.onnx ...]   yöntem: ozgun | yeni
"""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
from olcut import KOK, yalin
from rapidfuzz.distance import Levenshtein

D = KOK / "deneme/bagimsiz"
_o = {}


def _is(a):
    from mercek.ocr import MODEL, Okuyucu
    yontem, model, k = a
    if (yontem, model) not in _o:
        _o[yontem, model] = Okuyucu(1, Path(model) if model else None)
    o = _o[yontem, model]
    t = o.ocr.read(D / k["dosya"]) if yontem == "ozgun" else "\n".join(s.metin for s in o.oku(D / k["dosya"]))
    # 12: sondaki ي/ى ayrımı yayınevine göre değişiyor, sayılmaz
    y, d = yalin(t.replace("\n", " "), "12"), yalin(k["metin"], "12")
    return Levenshtein.distance(y, d), len(d)


if __name__ == "__main__":
    S = json.loads((D / "set.json").read_text())
    S = [k for i, k in enumerate(S) if k["kume"] == "arabicocr" or k["kume"] == "hindawi" and i % 6 == 0]
    with ProcessPoolExecutor(8) as h:
        for ad in sys.argv[1:] or ["ozgun:", "yeni:"]:
            y, m = ad.split(":")
            t = time.time()
            R = list(h.map(_is, [(y, m, k) for k in S], chunksize=2))
            print(f"{ad:45}", "  ".join(f"{k} {100 * sum(a for (a, _), s in zip(R, S) if s['kume'] == k) / sum(b for (_, b), s in zip(R, S) if s['kume'] == k):.2f}%"
                                      for k in ("hindawi", "arabicocr")), f"({time.time() - t:.0f} sn)", flush=True)
