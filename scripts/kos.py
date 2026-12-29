"""Bir okuma yöntemini deneme setinde paralel çalıştırır."""
import sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
from olcut import KOK, olc, yukle

_o = {}


def _is(arg):
    kur, i, kayit = arg
    from waraqa.ocr import to_gray
    if "o" not in _o:
        _o["o"] = kur()
    if kayit["sayfa"] not in _o:
        _o[kayit["sayfa"]] = to_gray(KOK / f"deneme/goruntuler/Pasted image ({kayit['sayfa']}).png")
    t = time.perf_counter()
    try:
        r = _o["o"](_o[kayit["sayfa"]], kayit)
    except Exception as e:  # bir kare bozulursa ölçüm sürsün, ama görünsün
        r = f"HATA {type(e).__name__} {e}"
        print(kayit["dosya"], r)
    return r, time.perf_counter() - t


def kos(kur, ad, ayrinti=0, kayitlar=None, is_sayisi=8):
    S = kayitlar or yukle()
    t = time.time()
    with ProcessPoolExecutor(is_sayisi) as h:
        R = list(h.map(_is, [(kur, i, k) for i, k in enumerate(S)], chunksize=12))
    s = sorted(x[1] for x in R)
    olc(S, [x[0] for x in R], ayrinti, ad)
    print(f"    (toplam {time.time() - t:.0f} sn; kare başına ort. {1000 * s[len(s) // 2]:.0f} ms, tek iş parçacığı)")
    return [x[0] for x in R]
