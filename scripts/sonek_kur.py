#!/usr/bin/env python3
"""Kelime sonu düzeltme listesi: ت ile bitse yanlış olacak kelimeler (مدرست → مدرسة) ve ى → ي.

Şamile metinlerinde doğru biçimi çok sık, öbür biçimi neredeyse hiç geçmeyenler alınır.
→ models/dil/sonek.txt (düzeltilecek yalın biçimler)
"""
import sys
from collections import Counter
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.dil import sadele

C = Counter()
with (KOK / "models/egitim/metin.txt").open() as f:
    for s in f:
        C.update(sadele(s).split())
L = []
for w, n in C.items():
    if len(w) < 2 or "0" in w:
        continue
    for dogru, yanlis, oran, cok in (("ة", "ت", 100, 50), ("ي", "ى", 30, 20)):
        if w[-1] == dogru and n >= cok and n >= oran * (C.get(w[:-1] + yanlis, 0) + 1):
            L.append(w[:-1] + yanlis)
(KOK / "models/dil/sonek.txt").write_text("\n".join(sorted(L)))
print(len(L), "kelime")
