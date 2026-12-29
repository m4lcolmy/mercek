#!/usr/bin/env python3
"""Waraqa'nın satır okuyucusunu sentetik ekran satırlarıyla kısa süre ek eğitir (RTX 3050 Ti, ~20 dk).

    .venv-egitim/bin/python scripts/egit.py --dakika 20 --lr 4e-5 --ad ek1
→ models/egitim/<ad>.safetensors (ağırlıkların üstel ortalaması)
"""
import argparse, json, math, sys, time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, IterableDataset, get_worker_info

KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK), str(KOK / "scripts")]
from waraqa.bidi import paragraph_base, visual_label
from waraqa_reader import Reader, load_file, save_file

p = argparse.ArgumentParser()
p.add_argument("--dakika", type=float, default=20)
p.add_argument("--lr", type=float, default=4e-5)
p.add_argument("--ad", default="ek1")
p.add_argument("--isci", type=int, default=11)
arg = p.parse_args()
UST = json.loads((KOK / "models/egitim/alfabe.json").read_text())


class Akis(IterableDataset):
    def __iter__(self):
        import cv2
        cv2.setNumThreads(1)
        from egitim_uret import Uretici
        u = Uretici(UST, 1000 + get_worker_info().id)
        no = {c: i + 1 for i, c in enumerate(UST)}
        while True:
            hav = []
            while len(hav) < 96:
                x, e = u.girdi()
                try:
                    h = [no[c] for c in visual_label(e, base=paragraph_base(e))]
                except KeyError:
                    continue
                if x.shape[1] // 4 > len(h) + sum(a == b for a, b in zip(h, h[1:])) + 1:
                    hav.append((x, h))
            hav.sort(key=lambda a: a[0].shape[1])
            grup, en = [], []
            for o in hav:
                if grup and (len(grup) + 1) * o[0].shape[1] > 14000:
                    en.append(grup); grup = []
                grup.append(o)
            en.append(grup)
            for g in u.r.sample(en, len(en)):
                W = -(-(max(x.shape[1] for x, _ in g) + 16) // 4) * 4
                X = np.zeros((len(g), 1, 64, W), np.float32)
                for i, (x, _) in enumerate(g):
                    X[i, 0, :, : x.shape[1]] = x
                yield (torch.from_numpy(X), torch.tensor([x.shape[1] for x, _ in g]),
                       torch.tensor([c for _, h in g for c in h]), torch.tensor([len(h) for _, h in g]))


def sinav(model, kume):
    """Kullanıcının sayfalarındaki satırlarda harf hatası (yalnız izleme; eğitime girmez)."""
    from olcut import islemler, yalin
    from waraqa.bidi import logical_from_visual
    model.eval()
    t = {}
    for sayfa, x, d in kume:
        X = torch.zeros(1, 1, 64, -(-(x.shape[1] + 16) // 4) * 4)
        X[0, 0, :, : x.shape[1]] = torch.from_numpy(x)
        with torch.no_grad(), torch.autocast("cuda", torch.float16):
            lp, n = model(X.cuda(), torch.tensor([x.shape[1]]).cuda())
        k = lp[0, : n[0]].argmax(-1).tolist()
        s = "".join(UST[a - 1] for i, a in enumerate(k) if a and (i == 0 or k[i - 1] != a))
        o = logical_from_visual(s).replace("ؓ", "\ufd41")
        v = t.setdefault(sayfa, [0, 0])
        y, d = yalin(o, sayfa), yalin(d, sayfa)
        v[0] += len(islemler(y, d)); v[1] += len(d)
    return "  ".join(f"s{s} {100 * a / b:.2f}%" for s, (a, b) in t.items()) + f"  toplam {sum(a for a, _ in t.values())}"


def main():
    d = load_file(str(KOK / "models/egitim/v1.safetensors"))
    model = Reader(len(UST) + 1, d=384, heads=6, line_height=64, time_mask_prob=0.15).cuda()
    eksik = model.load_state_dict(d, strict=False)
    print("yüklenmeyen:", eksik, flush=True)
    kume = torch.load(KOK / "models/egitim/sinav.pt", weights_only=False)
    print("başlangıç:", sinav(model, kume), flush=True)
    ema = {k: v.detach().clone() for k, v in model.state_dict().items()}
    opt = torch.optim.AdamW(model.parameters(), lr=arg.lr, weight_decay=0.01, betas=(0.9, 0.98))
    olcek = torch.amp.GradScaler("cuda", init_scale=1024)
    yuk = iter(DataLoader(Akis(), batch_size=None, num_workers=arg.isci, prefetch_factor=6, pin_memory=True))
    t0 = son = time.time(); adim = 0; kayip = []
    while True:
        gecen = (time.time() - t0) / 60 / arg.dakika
        if gecen >= 1:
            break
        X, w, h, hn = next(yuk)
        model.train()
        for m in model.modules():
            if isinstance(m, torch.nn.BatchNorm2d):
                m.eval()  # gerçek sayfalardan öğrenilmiş istatistikler korunur
        for g in opt.param_groups:
            g["lr"] = arg.lr * min(1, (adim + 1) / 200) * (0.05 + 0.95 * 0.5 * (1 + math.cos(math.pi * gecen)))
        with torch.autocast("cuda", torch.float16):
            lp, n = model(X.cuda(non_blocking=True), w.cuda())
        L = F.ctc_loss(lp.float().transpose(0, 1), h, n.cpu(), hn, zero_infinity=True)
        opt.zero_grad(set_to_none=True)
        olcek.scale(L).backward()
        olcek.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        olcek.step(opt); olcek.update()
        adim += 1; kayip.append(L.item())
        b = min(0.9995, (1 + adim) / (10 + adim))
        with torch.no_grad():
            for k, v in model.state_dict().items():
                ema[k].lerp_(v, 1 - b) if v.is_floating_point() else ema[k].copy_(v)
        if time.time() - son > 120:
            son = time.time()
            simdi = {k: v.clone() for k, v in model.state_dict().items()}
            model.load_state_dict(ema)
            print(f"{adim} adım, {gecen * arg.dakika:.0f} dk, kayıp {np.nanmean(kayip[-300:]):.4f} (ilk {np.mean(kayip[:100]):.4f})  {sinav(model, kume)}", flush=True)
            save_file({k: v.contiguous().cpu() for k, v in ema.items()}, str(KOK / f"models/egitim/{arg.ad}.safetensors"))
            model.load_state_dict(simdi)
    model.load_state_dict(ema)
    save_file({k: v.contiguous().cpu() for k, v in ema.items()}, str(KOK / f"models/egitim/{arg.ad}.safetensors"))
    print(f"bitti: {adim} adım  {sinav(model, kume)}", flush=True)


if __name__ == "__main__":
    main()
