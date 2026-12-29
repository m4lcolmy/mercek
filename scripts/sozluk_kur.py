#!/usr/bin/env python3
"""Uygulamanın kullandığı sözlük: ham.jsonl + ceviri.jsonl + elle yazılanlar → models/sozluk/sozluk.db"""
import json, re, sqlite3, sys
from collections import Counter, defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK), str(KOK / "scripts")]
from mercek.kok import norm, yalin
from ozel_ad import SURE, KISI, kisi_mi, turkce
from sozluk_ham import iskelet

D = KOK / "models/sozluk"
AD = {"ad", "sıfat", "zarf"}
ALAN = {"din": "din", "hukuk": "hukuk", "nahiv": "nahiv", "matematik": "matematik", "aruz": "aruz"}
BOS = re.compile(r"idafa|enclitic|construct state|modifying|used (as|to|in|with|for|when|after|before)|marker|indicat|introduc|\bas (reflexive|emphatic)|^name of the|^a (male|female) given name|^a surname|particle|preposition|letter of|each other|equivalent (of|to) english|expresses|denot", re.I)


def duzelt(t, tur):
    """Çeviri çıktısını sözlük biçimine sokar."""
    t = re.sub(r"\s+", " ", t).strip(" .;,:")
    if re.search(r"[\u0600-\u06ff]|şu anlam", t) or t.count("(") != t.count(")"):
        t = re.sub(r"\([^)]*$|^[^(]*\)", "", re.sub(r"\([^)]*[\u0600-\u06ff][^)]*\)|[\u0600-\u06ff]+", "", t)).strip(" .;,:")
    if not t or "anlam" in t and "gelir" in t:
        return ""
    if not t.isupper() and tur != "özel":
        t = {"I": "ı", "İ": "i"}.get(t[0], t[0].lower()) + t[1:] if not re.match(r"(Allah|Tanrı|Kur|Müslüman|Hristiyan|Yahudi|İslam|Arap|Muhammed|Peygamber|Hz|Kâbe|Mekke)", t) else t
    cik, gor = [], set()
    for p in re.split(r"\s*[;,]\s*(?![^(]*\))", t):
        a = p.lower().strip()
        if not a or a in gor: continue
        if tur == "fiil" and not re.search(r"m[ea]k\b", a) and len(re.split(r"[;,]", t)) > 1: continue
        gor.add(a); cik.append(p.strip())
    return ", ".join(cik[:4])


def yakin(a, b):
    A, B = ({x[:5] for x in re.findall(r"\w{3,}", s.lower())} for s in (a, b))
    return bool(A) and bool(B) and len(A & B) / min(len(A), len(B)) >= 0.6


def elle_oku():
    E = {}
    adlar = [x.replace("|", "|özel|", 1) for x in (KOK / "veri/ad_elle.txt").read_text().splitlines()]
    for s in (KOK / "veri/sozluk_elle.txt").read_text().splitlines() + adlar:
        if s and s[0] != "#":
            p = s.split("|")
            an = []
            for x in p[2].split(" ; "):
                m = re.search(r"\s*\{([\w ]+)\}\s*$", x)
                an.append([x[: m.start()] if m else x, m[1] if m else ""])
            assert len(p) >= 3 and p[1] in {'ad', 'fiil', 'sıfat', 'edat', 'bağlaç', 'zamir', 'zarf', 'özel'}, s
            E[(iskelet(p[0]), p[1])] = (p[0], an, p[3] if len(p) > 3 else "")
    return E


def kokler(L):
    """CAMeL kökündeki # yerine gerçek harfi koyar; emin olunamazsa boş bırakır."""
    Q = defaultdict(Counter)
    for l in (D / "kuran.txt").open():
        p = l.rstrip().split("\t")
        r, m = (re.search(a + ":([^|]+)", p[3]) if len(p) > 3 else None for a in ("ROOT", "LEM"))
        if r and m: Q[iskelet(m[1])][r[1]] += 1
    W = defaultdict(Counter)
    for l in (D / "wikt_oz.jsonl").open():
        d = json.loads(l)
        if d["kok"]: W[iskelet(d["b"].get("yalin", d["w"]))][d["kok"].replace(" ", "").split(",")[0]] += 1
    def uyar(k, r):
        h = k.split(".")
        return len(h) == len(r) and all(a == b or a == "#" and b in "أءؤئإآاويى" or norm(a) == norm(b) for a, b in zip(h, r))
    G, once = defaultdict(Counter), {}
    for c in L:
        k = c["kok"]
        if not k or c["p"] == "özel" or "NTWS" in k: continue
        if "#" not in k: once[c["lex"]] = k.replace(".", ""); continue
        for T, g in ((W, 1), (Q, 1)):
            for r, _ in T.get(iskelet(c["y"]), Counter()).most_common(1):
                r = r.replace("ء", "أ").replace("ا", "أ") if "#" in k else r
                if uyar(k, r) and c["lex"] not in once: once[c["lex"]] = r; G[k][r] += 1
    for c in L:
        g = G.get(c["kok"])
        if c["lex"] not in once and g and c["p"] != "özel":
            (r, n), top = g.most_common(1)[0], sum(g.values())
            if n / top >= 0.85: once[c["lex"]] = r
        if c["lex"] not in once and c["kok"].count("#") == 1 and re.search("[أإؤئء]", c["y"][1:] if c["y"][0] in "أإ" and c["p"] != "fiil" else c["y"]) and c["p"] != "özel":
            once[c["lex"]] = c["kok"].replace(".", "").replace("#", "أ")
    return once


def main():
    L = [json.loads(l) for l in (D / "ham.jsonl").open()]
    C = dict(json.loads(l) for l in (D / "ceviri.jsonl").open())
    E, R = elle_oku(), kokler(L)
    akr = defaultdict(Counter)
    for c in L:
        r = R.get(c["lex"])
        for kod, w, _ in c["osm"]:
            if r and kod == "tr" and w[0].islower(): akr[r][w] += c["n"] + 1
    for s in (KOK / "veri/akraba_elle.txt").read_text().splitlines() if (KOK / "veri/akraba_elle.txt").exists() else []:
        if s and s[0] != "#":
            k, w = s.split("|"); k = k.replace(" ", "")
            akr[k] = Counter({x.strip(): 10**9 - i for i, x in enumerate(w.split(","))})
    (D / "sozluk.db").unlink(missing_ok=True)
    db = sqlite3.connect(D / "sozluk.db")
    db.executescript("""create table madde(lex primary key, yazi, norm, tur, kok, n, anlam, bicim, elle, isk);
        create table oncelik(yazi primary key, isk); create table terim(anahtar primary key, tr);
        create table ibare(norm primary key, yazi, anlam); create table akraba(kok primary key, sozler);""")
    kul, st = set(), Counter()
    for c in L:
        i = iskelet(c["y"])
        e = E.get((i, c["p"])) or (c["p"] in AD and next((E[(i, t)] for t in ("ad", "sıfat", "zarf") if (i, t) in E), None)) or (c["p"] not in ("ad", "fiil", "sıfat", "özel") and next((E[(i, t)] for t in ("edat", "bağlaç", "zamir", "zarf", "ad") if (i, t) in E), None)) or None
        if e:
            an, yazi, kaynak = e[1], e[0] if len(yalin(e[0])) != len(yalin(c["y"])) else c["y"], 1
            kul.add(i)
        else:
            cv, an, yazi, kaynak = C.get(c["lex"]), [], c["y"], 0
            for g in c["tr"]:
                g = duzelt(g, c["p"])
                if g and not any(yakin(g, a[0]) for a in an): an.append([g, ""])
            if cv:
                for a, t in zip(c["a"] or [{"g": c["camel"]}], cv):
                    if BOS.search(a["g"]): continue
                    t = duzelt(t, c["p"])
                    if re.fullmatch(r"bir (erkek|kız|kadın)?\W*(soy)?(adı|ismi|isim|soyadı)", t.lower()): continue
                    if not t or len(t) > 90 or any(yakin(t, x[0]) for x in an): continue
                    an.append([t, {"eski": "eski", "yeni": "bugün"}.get(a.get("z")) or a.get("alan", "")])
            if c["p"] == "özel" and (ad := turkce(c["y"])):
                for a, x in zip(c["a"], cv or []):  # "Kur'an'ın 20. bölümü" → "Tâhâ suresi (20. sure)"
                    if s := SURE.search(a["g"]):
                        an = [y for y in an if not re.search(r"\b(sure|bölüm|sûre)", y[0].lower())] + [[f"{ad} suresi ({s[1]}. sure)", ""]]
                if kisi_mi(c):
                    kalan = [y for y in an if c["a"] and not re.search(r"(erkek|kız|kadın|soy) ?(adı|ismi)|soyad", y[0].lower())]
                    yer = 0 if not c["a"] or KISI.search(c["a"][0]["g"]) else 1  # asıl anlam ad değilse ad arkadan gelir
                    an = kalan[:yer] + [[ad, "kişi adı" if c["a"] else "özel ad"]] + kalan[yer:]
            an = an[:5]
        if an and an[0][0] == "-":  # elle "bu maddeyi gösterme" denmiş
            continue
        if not an:
            st["anlamsız"] += c["n"]; continue
        st["elle" if kaynak else "oto"] += c["n"]
        b = {a: v for a, v in c["b"].items() if a != "yalin"}
        db.execute("insert or ignore into madde values(?,?,?,?,?,?,?,?,?,?)", (c["lex"], yazi, norm(c["y"]), c["p"], R.get(c["lex"], ""), c["n"],
                   json.dumps(an, ensure_ascii=False), json.dumps(b, ensure_ascii=False), kaynak, i))
    yok = []
    for (i, tur), (y, an, k) in E.items():  # hiçbir sözlükte bulunmayanlar
        if i not in kul and an[0][0] != "-":
            yok.append(y)
            db.execute("insert or ignore into madde values(?,?,?,?,?,?,?,?,1,?)", (y + "/e", y, norm(y), tur, k.replace(".", ""), 500, json.dumps(an, ensure_ascii=False), "{}", i))
    for s in (KOK / "veri/ibare_elle.txt").read_text().splitlines():
        if s and s[0] != "#":
            y, a = s.split("|"); db.execute("insert or replace into ibare values(?,?,?)", (norm(y), y, a))
    for s in (KOK / "veri/oncelik.txt").read_text().splitlines():
        if s and s[0] != "#":
            y, m = s.split("|"); db.execute("insert or replace into oncelik values(?,?)", (y, iskelet(m)))
    for s in (KOK / "veri/terim.txt").read_text().splitlines():
        if s and s[0] != "#":  # harekeliler maddeyle, harekesizler yazılışla aranır
            y, a = s.split("|"); db.execute("insert or replace into terim values(?,?)", (iskelet(y) if y != yalin(y) else "=" + re.sub("(^| )(?:ال|لل)", lambda m: m[1], norm(y)), a))
    n = 0
    for c in L:  # sözlükteki çok kelimeli maddeler
        if " " in c["y"] and c["p"] != "özel" and C.get(c["lex"]):
            if re.match("(فعل|اسم|حرف|حروف|جمله|ضمير|جمع|همزه|لام|واو|تاء|الف|نون|ياء|مفعول|فاعل|نائب|بدل|عطف|حديث|صيغه|لا|ما|كان|ان) ", norm(c["y"])):
                continue  # nahiv ve hadis terimlerini model kelime kelime çeviriyor (فعل أجوف → "boş fiil"); bunlar elle yazılır
            a = " ; ".join(dict.fromkeys(filter(None, (duzelt(x, "") for x in C[c["lex"]][:3]))))
            if a and len(a) < 120: n += db.execute("insert or ignore into ibare values(?,?,?)", (norm(c["y"]), c["y"], a)).rowcount
    for k, s in akr.items():
        db.execute("insert into akraba values(?,?)", (k, json.dumps([w for w, _ in s.most_common(8)], ensure_ascii=False)))
    db.execute("create index mn on madde(norm)")
    db.commit(); db.execute("vacuum"); db.close()
    top = sum(c["n"] for c in L)
    print({a: f"%{100*b/top:.1f}" for a, b in st.items()}, "ibare +", n, "akrabalı kök", len(akr), (D / "sozluk.db").stat().st_size >> 20, "MB")
    print("yeni madde:", len(yok), " ".join(yok))


if __name__ == "__main__":
    main()
