#!/usr/bin/env python3
"""Harf düzeyinde n-gram dil modeli kurar: models/derlem/*.csv → models/dil/harf.npz

Metin, OCR modelinin yazdığı yönde (soldan sağa, yani tersten) ve harekesiz öğrenilir.
Her simge 6 bittir; 10 harfe kadar bir dizi tek bir 64 bitlik sayıya sığar.
"""
import csv, io, re, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.dil import SIMGE, sadele

DERECE = int(sys.argv[1]) if sys.argv[1:] and sys.argv[1].isdigit() else 9
ESIK = {1: 1, 2: 1, 3: 1, 4: 2, 5: 2, 6: 3, 7: 4, 8: 5, 9: 6, 10: 6}
csv.field_size_limit(1 << 30)


def sizinti():
    """Deneme sayfalarının 7 kelimelik dizileri; bunları içeren sayfalar eğitime girmez."""
    d = KOK / "deneme/sayfa_dogru.txt"
    if not d.exists():
        return set()
    k = sadele(" ".join(s for s in d.read_text().splitlines() if not s.startswith("#"))).split()
    return {tuple(k[i : i + 7]) for i in range(len(k) - 6)}


def oku(yol):
    yasak = sizinti()
    parca, atilan = [], 0
    ham = yol.read_bytes().decode("utf-8", "ignore")
    for satir in csv.DictReader(io.StringIO(ham)):
        for alan in (satir.get("text"), satir.get("foot_note")):
            t = sadele(alan or "")
            if len(t) < 20:
                continue
            k = t.split()
            if any(tuple(k[i : i + 7]) in yasak for i in range(len(k) - 6)):
                atilan += 1
                continue
            parca.append(np.frombuffer(bytes(SIMGE[c] for c in reversed(" " + t + " ")), np.uint8))
    return np.concatenate(parca) if parca else np.zeros(0, np.uint8), atilan


def say(x, n):
    k = np.zeros(len(x) - n + 1, np.uint64)
    for i in range(n):
        k = (k << np.uint64(6)) | x[i : len(x) - n + 1 + i].astype(np.uint64)
    return np.unique(k, return_counts=True)


def main():
    t = time.time()
    with ProcessPoolExecutor(6) as h:
        r = list(h.map(oku, sorted((KOK / "models/derlem").glob("*.csv"))))
    x = np.concatenate([a for a, _ in r])
    print(f"{len(x) / 1e6:.0f} milyon harf, sızıntı diye atılan bölüm: {sum(b for _, b in r)}, {time.time() - t:.0f} sn", flush=True)
    with ProcessPoolExecutor(3) as h:
        sayim = list(h.map(say, [x] * DERECE, range(1, DERECE + 1)))
    V = max(SIMGE.values()) + 1
    cikti = {}
    alt_k = alt_p = None
    for n in range(1, DERECE + 1):
        k, c = sayim[n - 1]
        # bağlam (ilk n-1 simge) toplamı ve farklı devam sayısı — budamadan önce
        bag = k >> np.uint64(6)
        bas = np.flatnonzero(np.r_[True, bag[1:] != bag[:-1]])
        top, cesit = np.add.reduceat(c, bas), np.diff(np.r_[bas, len(k)])
        sira = np.repeat(np.arange(len(bas)), cesit)
        tut = c >= ESIK[n]
        k2, c2, s2 = k[tut], c[tut], sira[tut]
        if n == 1:
            p = (c2 + 0.1) / (c2.sum() + 0.1 * V)
        else:  # Witten–Bell: kısa bağlamla harmanla
            kisa = k2 & np.uint64((1 << (6 * (n - 1))) - 1)
            i = np.minimum(np.searchsorted(alt_k, kisa), len(alt_k) - 1)
            pk = np.where(alt_k[i] == kisa, alt_p[i], 1e-6)
            p = (c2 + cesit[s2] * pk) / (top[s2] + cesit[s2])
            # bağlamın geri çekilme ağırlığı
            b_t = top >= ESIK[n - 1]
            cikti[f"b{n}"] = bag[bas][b_t]
            cikti[f"w{n}"] = np.log(cesit[b_t] / (top[b_t] + cesit[b_t])).astype(np.float16)
        cikti[f"k{n}"], cikti[f"p{n}"] = k2, np.log(p).astype(np.float16)
        alt_k, alt_p = k2, p
        print(n, len(k), "→", len(k2), flush=True)
    (KOK / "models/dil").mkdir(exist_ok=True)
    np.savez(KOK / "models/dil/harf.npz", derece=DERECE, **cikti)
    print(f"{(KOK / 'models/dil/harf.npz').stat().st_size / 1e6:.0f} MB, {time.time() - t:.0f} sn")


if __name__ == "__main__":
    main()
