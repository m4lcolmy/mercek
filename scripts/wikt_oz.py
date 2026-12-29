#!/usr/bin/env python3
"""Wiktionary dökümünden (868 MB) yalnız kelime kartına yarayanı alır → models/sozluk/wikt_oz.jsonl"""
import json, re
from multiprocessing import Pool
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "models/sozluk"
AT = {"form-of", "alt-of", "misspelling", "romanization"}
KOK_RE = re.compile(r"^[ء-ي]( [ء-ي]){2,4}$")


def turkce(ds, cikti, ust=()):
    for d in ds or []:
        kod = d.get("lang_code")
        if kod in ("tr", "ota") and d.get("word"):
            cikti.append((kod, d["word"], d.get("roman") or ""))
        turkce(d.get("descendants"), cikti)


def isle(satir):
    d = json.loads(satir)
    if d.get("lang_code") != "ar" or d.get("pos") in ("character", "symbol", "root", "romanization", "letter"):
        return None
    anlam = []
    for s in d.get("senses", []):
        et = set(s.get("tags", []))
        if et & AT or s.get("form_of") or s.get("alt_of") or not s.get("glosses"):
            continue
        anlam.append({"g": s["glosses"], "t": sorted(et), "k": s.get("topics", []), "q": s.get("qualifier", "")})
    tr = []
    turkce(d.get("descendants"), tr)
    if not anlam and not tr:
        return None
    kok = ""
    for e in d.get("etymology_templates", []) + d.get("head_templates", []):
        if e.get("name", "").startswith(("ar-root", "ar-rootbox")):
            kok = " ".join(str(v) for k, v in e.get("args", {}).items() if k.isdigit() and v)
            break
    for k in d.get("categories", []) + [k for s in d.get("senses", []) for k in s.get("categories", [])]:
        m = re.match(r"Arabic terms belonging to the root (.+)$", k["name"] if isinstance(k, dict) else k)
        if m and not kok:
            kok = m[1]
    bicim = {}
    for f in d.get("forms", []):
        t = set(f.get("tags", []))
        for ad, gerek in (("yalin", {"canonical"}), ("cogul", {"plural"}), ("muzari", {"non-past"}), ("masdar", {"noun-from-verb"})):
            if gerek <= t and "construct" not in t and "source" not in f and ad not in bicim:
                bicim[ad] = f["form"]
            elif gerek <= t and ad == "cogul" and ad in bicim and "construct" not in t and re.search("(ون|ات)$", re.sub("[\u064b-\u0652]", "", bicim[ad])) and not re.search("(ون|ات)$", re.sub("[\u064b-\u0652]", "", f["form"])):
                bicim[ad] = f["form"]  # kırık çoğul varsa o daha çok aranır
    return json.dumps({"w": d["word"], "p": d.get("pos"), "kok": kok, "b": bicim, "a": anlam, "tr": tr}, ensure_ascii=False)


if __name__ == "__main__":
    n = 0
    with (D / "wikt.jsonl").open() as f, (D / "wikt_oz.jsonl").open("w") as o, Pool(6) as h:
        for r in h.imap(isle, f, 400):
            if r:
                o.write(r + "\n"); n += 1
    print(n, "madde", (D / "wikt_oz.jsonl").stat().st_size >> 20, "MB")
