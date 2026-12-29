#!/usr/bin/env python3
"""Ek eğitilmiş ağırlıkları özgün modelle harmanlayıp ONNX'e yazar.

    .venv-egitim/bin/python scripts/disa_aktar.py ek1 0.5   → models/egitim/ek1_50.onnx
Harmanlamak, yeni öğrenileni alırken özgün modelin gerçek taramalardaki becerisini korur.
"""
import json, sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK / "scripts")]
import torch
from waraqa_reader import Reader, save_checkpoint, load_file

ad, oran = sys.argv[1], float(sys.argv[2])
A = json.loads((KOK / "models/egitim/alfabe.json").read_text())
a, b = (load_file(str(KOK / f"models/egitim/{x}.safetensors")) for x in ("v1", ad))
m = Reader(len(A) + 1, d=384, heads=6, line_height=64)
m.load_state_dict({k: torch.lerp(a[k].float(), b[k].float(), oran) if a[k].is_floating_point() else a[k] for k in a})
yol = KOK / f"models/egitim/{ad}_{round(oran * 100)}.onnx"
save_checkpoint(m, A, 64, 2048, yol, f"mercek-{ad}-{oran}")
yol.with_suffix(".safetensors").unlink(missing_ok=True)
print(yol, round(yol.stat().st_size / 1e6), "MB")
