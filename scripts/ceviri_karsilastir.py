#!/usr/bin/env python3
"""Onaylı Arapça metni bütün modellerle çevirir; süre, bellek ve çeviriyi yan yana yazar.

    .venv/bin/python scripts/ceviri_karsilastir.py deneme/onayli.json      # {"ad": "metin", ...}

Her model ayrı süreçte, tek başına ve yalnız işlemcide çalışır.
"""
import html, json, re, socket, subprocess, sys, time, urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
M = KOK / "models/ceviri"
NLLB600 = next((Path.home() / ".cache/huggingface/hub/models--JustFrederik--nllb-200-distilled-600M-ct2-int8/snapshots").glob("*"), None)
MODELLER = {
    "Hy-MT2 1.8B": M / "Hy-MT2-1.8B-Q4_K_M.gguf",
    "Hy-MT3 1.8B": M / "Hy-MT3-1.8B-Q4_K_M.gguf",
    "NLLB-200 600M": NLLB600,
    "NLLB-200 1.3B": M / "nllb-1.3b",
}
HAREKE = re.compile("[\u064b-\u0652\u0670]")
CEKIRDEK = 8


def bellek(pid):
    """Sürecin en yüksek bellek kullanımı (MB)."""
    return int(re.search(r"VmHWM:\s+(\d+)", Path(f"/proc/{pid}/status").read_text())[1]) / 1024


def hy(yol, metinler):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    sunucu = next((KOK / "vendor").rglob("llama-server"))
    t = time.perf_counter()
    p = subprocess.Popen([sunucu, "-m", yol, "--host", "127.0.0.1", "--port", str(port), "-t", str(CEKIRDEK), "-c", "4096",
                          "-np", "1", "-ngl", "0", "--jinja"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    kok = f"http://127.0.0.1:{port}"
    try:
        while True:
            try:
                urllib.request.urlopen(kok + "/health", timeout=1)
                break
            except OSError:
                if p.poll() is not None or time.perf_counter() - t > 60:
                    raise SystemExit("llama-server açılmadı")
                time.sleep(0.05)
        yukleme, sonuc = time.perf_counter() - t, []
        for m in ["مرحبا"] + metinler:  # ilki ısınma
            istek = {"messages": [{"role": "user", "content": "Translate the following text into Turkish. Note that you should only output "
                                   "the translated result without any additional explanation:\n\n" + m}],
                     "temperature": 0, "repeat_penalty": 1.05, "max_tokens": 1024}
            t = time.perf_counter()
            r = urllib.request.urlopen(urllib.request.Request(kok + "/v1/chat/completions", json.dumps(istek).encode(),
                                                              {"Content-Type": "application/json"}), timeout=120)
            sonuc.append((json.load(r)["choices"][0]["message"]["content"].strip(), time.perf_counter() - t))
        return yukleme, bellek(p.pid), sonuc[1:]
    finally:
        p.terminate()
        p.wait()


def nllb(yol, metinler):
    import ctranslate2
    from tokenizers import Tokenizer

    t = time.perf_counter()
    model = ctranslate2.Translator(str(yol), device="cpu", compute_type="int8", intra_threads=CEKIRDEK)
    tok = Tokenizer.from_file(str(yol / "tokenizer.json"))
    yukleme, sonuc = time.perf_counter() - t, []
    for m in ["مرحبا"] + metinler:
        t = time.perf_counter()
        girdi = ["arb_Arab"] + tok.encode(m, add_special_tokens=False).tokens + ["</s>"]
        cikti = model.translate_batch([girdi], target_prefix=[["tur_Latn"]], beam_size=4, max_decoding_length=512)[0].hypotheses[0][1:]
        sonuc.append((tok.decode([tok.token_to_id(x) for x in cikti]).strip(), time.perf_counter() - t))
    return yukleme, bellek("self"), sonuc[1:]


def main():
    if sys.argv[1] == "--tek":  # alt süreç: tek model
        ad, dosya = sys.argv[2:]
        metinler = list(json.loads(Path(dosya).read_text()).values())
        yol = MODELLER[ad]
        print(json.dumps((hy if yol.suffix == ".gguf" else nllb)(yol, metinler)))
        return
    dosya = sys.argv[1]
    girdi = json.loads(Path(dosya).read_text())
    sonuc = {}
    for ad in MODELLER:
        r = subprocess.run([sys.executable, __file__, "--tek", ad, dosya], capture_output=True, text=True)
        if r.returncode:
            print(f"{ad}: HATA\n{r.stderr[-800:]}")
            continue
        sonuc[ad] = json.loads(r.stdout.splitlines()[-1])
        y, b, s = sonuc[ad]
        sure = [x[1] for x in s]
        print(f"\n== {ad}: yükleme {y:.1f} sn, bellek {b:.0f} MB, kare başına ort. {sum(sure) / len(sure):.2f} sn, en uzun {max(sure):.2f} sn")
        for (m, t), a in zip(s, girdi.values()):
            print(f"  {t:.2f} sn  {a[:50]}  →  {m}")
    bas = "".join(f"<th>{ad}<br><small>{b:.0f} MB bellek<br>ort. {sum(x[1] for x in s) / len(s):.2f} sn</small></th>" for ad, (y, b, s) in sonuc.items())
    govde = "".join(f'<tr><td dir="rtl" lang="ar">{html.escape(a)}</td>' + "".join(f"<td>{html.escape(s[i][0])}<br><small>{s[i][1]:.2f} sn</small></td>" for _, _, s in sonuc.values()) + "</tr>"
                    for i, a in enumerate(girdi.values()))
    cikti = KOK / "deneme/sonuc/ceviri.html"
    cikti.write_text('<!doctype html><html lang="tr"><meta charset="utf-8"><title>Çeviri karşılaştırması</title><style>body{font:16px sans-serif;margin:1.5em;background:#fff;color:#222}'
                     "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.6em;vertical-align:top;text-align:left}td[lang]{font:24px 'Amiri',serif;text-align:right}small{color:#666}</style>"
                     f"<table><tr><th>Arapça</th>{bas}</tr>{govde}</table>", encoding="utf-8")
    print(f"\n{cikti}")


main()
