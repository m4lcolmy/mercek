#!/usr/bin/env python3
"""CAMeL maddelerini Wiktionary ve Türkçe Vikisözlük ile eşler → models/sozluk/ham.jsonl (İngilizce tanımlar, çevrilecek)"""
import json, re, sqlite3, sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.kok import norm, yalin

D = KOK / "models/sozluk"
TUR = {"noun": "ad", "verb": "fiil", "adj": "sıfat", "name": "özel", "adv": "zarf"}
CAMEL_TUR = {"noun": "ad", "verb": "fiil", "adj": "sıfat", "adj_comp": "sıfat", "adj_num": "ad", "noun_num": "ad", "noun_quant": "ad", "noun_prop": "özel", "adv": "zarf"}
TUREV = re.compile(r"^(alternative|(definite |construct |feminine |masculine |dual |broken )*(verbal noun|active participle|passive participle|plural|feminine|masculine|singulative|diminutive|dual|elative|paucal|noun of|instance noun|female equivalent|nisba|relative adjective|accusative|genitive|nominative|singular|jussive|imperative|collective)\b.*\bof\b)", re.I)
ESKI, YENI = {"obsolete", "archaic", "dated", "Classical", "historical", "Quranic"}, {"Modern", "modern", "neologism", "Modern-Standard-Arabic"}
LEHCE = {"colloquial", "Egyptian", "Levantine", "Moroccan", "Hijazi", "dialectal", "Internet", "slang", "vulgar"}


def iskelet(t):
    """Hareke yazım farklarını siler: عَيْن = عَين, قَالَ = قال, fiil sonu üstünü, tenvin."""
    t = t.replace("\u0670", "").replace("\u0652", "").replace("\u0640", "").replace("ٱِ", "ا").replace("ٱُ", "ا").replace("ٱ", "ا")
    t = re.sub("^ا[\u064e-\u0650]", "ا", t)
    t = "".join(sorted_marks(t))
    t = re.sub("\u064e(?=[اىة])", "", t); t = re.sub("\u0650(?=ي(?![\u064e-\u0651]))", "", t); t = re.sub("\u064f(?=و(?![\u064e-\u0651]))", "", t)
    return re.sub("[\u064b-\u0650]+$", "", t).replace("آ", "أا")


def sorted_marks(t):
    return re.sub("([\u064b-\u0650])\u0651", "\u0651\\1", t)


def temiz(g):
    g = re.sub(r"\([^)]*[\u0600-\u06ffʔʕāīūḥṣḍṭẓḵḡšṯḏ][^)]*\)", "", g)
    g = re.sub(r"\[[^\]]*\]", "", g)
    g = re.sub(r"\s+", " ", g).strip(" .;,:")
    return g


def anlamlar(d):
    c, gor = [], set()
    for a in d["a"]:
        t = set(a["t"])
        if t & LEHCE and not t & ESKI:
            continue
        g = temiz(a["g"][-1])
        if not g or TUREV.match(g) or len(g) > 220 or g.lower() in gor or re.search("[\u0600-\u06ff]", g):
            continue
        gor.add(g.lower())
        o = {"g": g}
        if t & ESKI: o["z"] = "eski"
        elif t & YENI: o["z"] = "yeni"
        k = set(a["k"])
        for ad, kume in (("nahiv", {"grammar"}), ("din", {"Islam"}), ("hukuk", {"law"}), ("matematik", {"mathematics"}), ("aruz", {"prosody", "poetry"})):
            if ad == "din" and "Christianity" in k: continue
            if k & kume: o["alan"] = ad; break
        c.append(o)
    return c


def main():
    W, TR = {}, {}
    for l in (D / "wikt_oz.jsonl").open():
        d = json.loads(l)
        d["isk"] = iskelet(d["b"].get("yalin", d["w"])); d["an"] = anlamlar(d)
        W.setdefault(norm(d["w"]), []).append(d)
    for l in (D / "trwikt.jsonl").open():
        d = json.loads(l)
        y = next((f["form"] for f in d.get("forms", []) if "canonical" in f.get("tags", [])), d["word"])
        g = [s["glosses"][-1].strip(" .") for s in d["senses"] if s.get("glosses")]
        g = [x for x in g if not re.search(r"[\u0600-\u06ff]|kelimesinin|sözcüğünün|çekimi", x) and len(x) < 120]
        if g:
            TR.setdefault(norm(d["word"]), []).append((iskelet(y), TUR.get(d["pos"], d["pos"]), g))
    S = json.loads((D / "siklik.json").read_text())
    db = sqlite3.connect(D / "kok.db")
    kul, cikti, st = set(), [], {"wikt": 0, "camel": 0}
    satir = [(l, p, k, g, S["madde"].get(l, 0)) for l, p, k, g, _ in db.execute("select * from lemma")]
    for lexpos, pos, kok, gloss, n in sorted(satir, key=lambda x: -x[4]):
        if pos in ("abbrev", "punc", "digit", "latin", "foreign") or (pos == "noun_prop" and n < 3):
            continue
        lex = lexpos.split("/")[0].split("_")[0].split("-")[0]
        tur, isk, k = CAMEL_TUR.get(pos, pos), iskelet(lex), norm(lex)
        ad = [d for d in W.get(k, []) if d["isk"] == isk]
        esit = [d for d in ad if TUR.get(d["p"], d["p"]) == tur] or [d for d in ad if {TUR.get(d["p"], d["p"]), tur} <= {"ad", "sıfat", "zarf"}] or (ad if tur not in ("ad", "sıfat", "fiil", "özel") else [])
        an = [a for d in esit for a in d["an"]]
        tr = [g for i, t, gs in TR.get(k, []) if i == isk and (t == tur or {t, tur} <= {"ad", "sıfat", "zarf"}) for g in gs]
        for d in esit: kul.add(id(d))
        camel = re.sub(r"\(be done\)|\(do\)", "", gloss).replace(";", "; ")
        st["wikt" if an else "camel"] += n
        b = {}
        for d in esit:
            for a, v in d["b"].items(): b.setdefault(a, v)
        cikti.append({"lex": lexpos, "y": b.get("yalin") or lex, "p": tur, "kok": kok, "n": n, "b": b, "a": an[:8], "camel": camel, "tr": tr[:5],
                      "osm": list({tuple(x) for d in ad for x in d["tr"]})})
    n0 = len(cikti)
    for k, L in W.items():  # CAMeL'de olmayanlar
        for d in L:
            if id(d) in kul or d["p"] in ("suffix", "prefix", "punct", "interfix") or not d["an"]:
                continue
            tr = [g for i, t, gs in TR.get(k, []) if i == d["isk"] for g in gs]
            tekrar = "/w" + str(len(cikti))
            cikti.append({"lex": d["b"].get("yalin", d["w"]) + tekrar, "y": d["b"].get("yalin", d["w"]), "p": TUR.get(d["p"], d["p"]), "kok": d["kok"].replace(" ", "."),
                          "n": S["yok"].get(yalin(d["w"]), 0), "b": d["b"], "a": d["an"][:8], "camel": "", "tr": tr[:5], "osm": [tuple(x) for x in d["tr"]], "w": 1})
    with (D / "ham.jsonl").open("w") as f:
        for c in cikti: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    top = sum(st.values())
    print(n0, "camel maddesi +", len(cikti) - n0, "yalnız wikt;", {a: f"%{100*b/top:.1f}" for a, b in st.items()}, "tr'li:", f"%{100*sum(c['n'] for c in cikti if c['tr'])/top:.1f}")
    print("metinde geçen madde:", sum(c["n"] >= 3 for c in cikti), "çevrilecek anlam:", sum(max(1, len(c["a"])) for c in cikti if c["n"] >= 3), "/ hepsi", sum(max(1, len(c["a"])) for c in cikti))


if __name__ == "__main__":
    main()
