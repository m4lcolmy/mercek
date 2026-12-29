"""Eğitimi izlemek için sayfalardaki tam satırların model girdileri → models/egitim/sinav.pt"""
import json, sys
from pathlib import Path
KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK), str(KOK / "scripts")]
import torch
from waraqa.ocr import scale_to_height, to_gray
from mercek.ocr import Okuyucu, buyut, satir_kes
from olcut import yukle
o = Okuyucu(4); G = {}; K = []
(KOK / "models/egitim/alfabe.json").write_text(json.dumps(o.ocr.alphabet, ensure_ascii=False))
for k in yukle():
    if k["tur"] != "satir": continue
    p = k["sayfa"]
    if p not in G: G[p] = to_gray(KOK / f"deneme/goruntuler/Pasted image ({p}).png")
    r = o.sec(G[p], k["kutu"])
    if r: K.append((p, scale_to_height(satir_kes(buyut(r[0][0]))[0]), k["metin"]))
torch.save(K, KOK / "models/egitim/sinav.pt"); print(len(K))
