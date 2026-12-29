#!/usr/bin/env python3
"""CAMeL calima-msa-r13 (models/sozluk/camel/morphology.db) → models/sozluk/kok.db (SQLite)"""
import json, sqlite3, sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
from mercek.kok import norm

D = KOK / "models/sozluk"
TUT = {"diac", "lex", "gloss", "pos", "per", "num", "gen", "asp", "vox", "mod", "stt", "cas", "enc0", "prc0", "prc1", "prc2", "prc3",
       "form_gen", "form_num", "root", "pos_lex_logprob"}
(D / "kok.db").unlink(missing_ok=True)
db = sqlite3.connect(D / "kok.db")
db.executescript("create table ek(tur,bicim,sinif,oz); create table govde(bicim,sinif,oz); create table uyum(tablo,a,b); create table lemma(lex primary key,pos,kok,gloss,puan)")
bolum, lemma, vars_ = None, {}, {}
for s in (D / "camel/morphology.db").open(encoding="utf-8"):
    s = s.rstrip("\n")
    if s.startswith("###"):
        bolum = s.strip("#")
        continue
    if bolum == "DEFAULTS":
        o = dict(x.split(":", 1) for x in s.split()[1:])
        vars_[o["pos"]] = {a: b for a, b in o.items() if a in TUT and b != "*"}
    elif bolum in ("PREFIXES", "SUFFIXES", "STEMS"):
        bicim, sinif, oz = s.split("\t")
        o = {a: b for a, _, b in (x.partition(":") for x in oz.split(" ")) if a in TUT}
        if bolum == "STEMS":
            o = {**vars_.get(o["pos"], {}), **o}
            o["plp"] = o.pop("pos_lex_logprob", "-99")
            o["gloss"] = o["gloss"].replace("_", " ")
            e = lemma.setdefault((o["lex"], o["pos"]), [o["root"], o["gloss"], float(o["plp"])])
            if o.get("vox") != "p" and "be " in e[1] and "be " not in o["gloss"]:
                e[1] = o["gloss"]
            db.execute("insert into govde values(?,?,?)", (norm(bicim), sinif, json.dumps(o, ensure_ascii=False)))
        else:
            db.execute("insert into ek values(?,?,?,?)", ("on" if bolum == "PREFIXES" else "son", norm(bicim), sinif, json.dumps(o, ensure_ascii=False)))
    elif bolum and bolum.startswith("TABLE"):
        db.execute("insert into uyum values(?,?,?)", (bolum[-2:].lower(), *s.split()))
for (lex, pos), (kok, gloss, p) in lemma.items():
    db.execute("insert or ignore into lemma values(?,?,?,?,?)", (lex + "/" + pos, pos, kok, gloss, p))
db.execute("create index g on govde(bicim)")
db.commit(); db.execute("vacuum"); db.close()
print(len(lemma), "madde", (D / "kok.db").stat().st_size >> 20, "MB")
