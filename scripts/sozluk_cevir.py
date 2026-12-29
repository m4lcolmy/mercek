#!/usr/bin/env python3
"""ham.jsonl'deki İngilizce tanımları Hy-MT3 ile Türkçeleştirir → models/sozluk/ceviri.jsonl (kaldığı yerden sürer)

Önce llama-server açılmalı (8391). Kullanım: sozluk_cevir.py [en az sıklık]
"""
import json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "models/sozluk"
TUR = {"ad": "noun", "fiil": "verb", "sıfat": "adjective", "zarf": "adverb", "özel": "proper noun", "phrase": "phrase"}
EN_AZ = int(sys.argv[1]) if sys.argv[1:] else 0


def sor(q):
    r = urllib.request.Request("http://127.0.0.1:8391/v1/chat/completions", json.dumps({
        "messages": [{"role": "user", "content": q}], "temperature": 0, "max_tokens": 350}).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=120))["choices"][0]["message"]["content"]


def cevir(c):
    g = [a["g"] for a in c["a"]] or [c["camel"]]
    y = sor(f"Translate the following segment into Turkish, without additional explanation. Keep the line numbers.\n\n"
            f"The Arabic {TUR.get(c['p'], 'word')} {c['y']} means:\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(g, 1)))
    s = {int(m[1]): m[2].strip() for m in re.finditer(r"^\s*(\d+)\.\s*(.+)$", y, re.M)}
    return c["lex"], [s.get(i, "") for i in range(1, len(g) + 1)]


F = D / "ceviri.jsonl"
var = {json.loads(l)[0] for l in F.open()} if F.exists() else set()
L = [c for c in map(json.loads, (D / "ham.jsonl").open()) if c["lex"] not in var and c["n"] >= EN_AZ and (c["a"] or c["camel"])]
L.sort(key=lambda c: -c["n"])
print(len(L), "madde", flush=True)
with F.open("a") as o, ThreadPoolExecutor(8) as h:
    for i, r in enumerate(h.map(cevir, L), 1):
        o.write(json.dumps(r, ensure_ascii=False) + "\n")
        if i % 500 == 0:
            o.flush(); print(i, flush=True)
