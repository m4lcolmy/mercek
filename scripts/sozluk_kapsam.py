#!/usr/bin/env python3
"""Sözlüklerin kapsamı: kullanıcının sayfaları ve Şamile'den rastgele satırlar."""
import json, random, re, sys
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.kok import Cozucu, norm, yalin

D = KOK / "models/sozluk"
c = Cozucu()
W = {}
for l in (D / "wikt_oz.jsonl").open():
    d = json.loads(l)
    if d["a"]:
        W.setdefault(norm(d["w"]), []).append(d)
T = {norm(json.loads(l)["word"]) for l in (D / "trwikt.jsonl").open()}
R = set((D / "klasik_kok.txt").read_text().split()) if (D / "klasik_kok.txt").exists() else set()


def kelimeler(t):
    return re.findall("[ء-يٱ\u064b-\u0652\u0670]{2,}", t)


sayfa = kelimeler("\n".join(s for s in (KOK / "deneme/sayfa_dogru.txt").read_text().splitlines() if not s.startswith("#")))
random.seed(5)
sat = random.sample((KOK / "models/egitim/metin.txt").read_text().splitlines(), 500)
klasik = [w for s in sat for w in kelimeler(s)][:20000]
for ad, L in (("sayfalar", sayfa), ("klasik", klasik)):
    C = Counter(map(yalin, L)); n = sum(C.values()); s = Counter(); yok = Counter(); yokw = Counter()
    for w, k in C.items():
        r = c.coz(w)
        s["camel"] += k * bool(r)
        lem = {norm(x["yalin"]) for x in r[:12]}
        s["wikt"] += k * any(l in W for l in lem)
        s["wikt (en muhtemel)"] += k * bool(r and norm(r[0]["yalin"]) in W)
        s["trwikt"] += k * any(l in T for l in lem)
        s["hiçbiri"] += k * (not r and norm(w) not in W)
        if not r: yok[w] += k
        elif not any(l in W for l in lem): yokw[r[0]["yalin"]] += k
    print(ad, n, {a: f"%{100 * b / n:.1f}" for a, b in s.items()})
    print("  camel yok:", " ".join(f"{a}" for a, b in yok.most_common(70)))
    print("  wikt yok:", " ".join(f"{a}" for a, b in yokw.most_common(40)))
