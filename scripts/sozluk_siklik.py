#!/usr/bin/env python3
"""Klasik metinde hangi madde ne sıklıkta geçiyor → models/sozluk/siklik.json (kelime sayımı 6 süreçle)"""
import json, re, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.kok import Cozucu, yalin
def say(p): return Counter(yalin(w) for s in p for w in re.findall("[ء-يٱ\u064b-\u0652\u0670]{2,}", s))
def coz(ws):
    c = Cozucu(); o = []
    for w, n in ws:
        r = c.coz(w)
        o.append((w, n, r[0]["lex"] + "/" + r[0]["pos"] if r else None))
    return o
if __name__ == "__main__":
    S = (KOK / "models/egitim/metin.txt").read_text().splitlines()
    with Pool(6) as h:
        C = sum(h.map(say, [S[i::6] for i in range(6)]), Counter())
        L = [x for x in C.items() if x[1] >= 3]
        M, Y = Counter(), Counter()
        for p in h.imap_unordered(coz, [L[i::60] for i in range(60)]):
            for w, n, m in p:
                (M if m else Y)[m or w] += n
    n = sum(C.values()); print(f"{n/1e6:.1f} milyon kelime, {len(C)} biçim, {len(M)} madde; çözülemeyen %{100*sum(Y.values())/n:.1f}")
    t, k = 0, 0
    for i, (_, b) in enumerate(M.most_common(), 1):
        t += b
        if i in (300, 500, 1000, 2000, 5000, 10000, 15000): print(i, f"%{100*t/sum(M.values()):.1f}")
    print("çözülemeyen:", " ".join(w for w, _ in Y.most_common(150)))
    json.dump({"madde": M, "yok": dict(Y.most_common(20000)), "bicim": dict(C.most_common(200000))}, (KOK / "models/sozluk/siklik.json").open("w"), ensure_ascii=False)
