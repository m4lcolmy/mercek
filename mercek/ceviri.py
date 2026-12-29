"""Arapçadan Türkçeye çeviri. Modeller bu bilgisayarda, yalnız işlemcide çalışır."""

import ctypes
import http.client
import json
import re
import signal
import socket
import subprocess
import time
from pathlib import Path

from .ayar import KOK

M = KOK / "models/ceviri"
_NLLB600 = Path.home() / ".cache/huggingface/hub/models--JustFrederik--nllb-200-distilled-600M-ct2-int8/snapshots"
MODELLER = {
    "Hy-MT3 1.8B": M / "Hy-MT3-1.8B-Q4_K_M.gguf",
    "Hy-MT2 1.8B": M / "Hy-MT2-1.8B-Q4_K_M.gguf",
    "NLLB-200 1.3B": M / "nllb-1.3b",
    "NLLB-200 600M": M / "nllb-600m" if (M / "nllb-600m").exists() else next(_NLLB600.glob("*"), M / "nllb-600m"),
}
CEKIRDEK = 8
YONERGE = ("Translate the following segment from a classical Arabic Islamic book into Turkish. Use the usual Turkish "
           "religious terms. Output only the translation, without additional explanation.\n\n")

_ACILIM = {"ﷺ": "صلى الله عليه وسلم", "\ufd41": "رضي الله عنه", "\ufd40": "رحمه الله", "\ufd47": "عليه السلام", "ﷻ": "جل جلاله"}
_HAREKE = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")


def kurulu() -> list[str]:
    return [ad for ad, yol in MODELLER.items() if yol.exists()]


def okunur(t: str) -> str:
    """Çoğu yazı tipinde bulunmayan işaretleri açık yazar (kutu görünmesin)."""
    for a in "\ufd41\ufd40\ufd47":
        t = re.sub(f" ?{a}", f" {_ACILIM[a]}", t)
    return t.strip()


def hazirla(t: str) -> str:
    """Çevirmene giden metin: işaretler açılır, hareke ve keşide çıkar (harekeli metni daha kötü çeviriyorlar)."""
    for a, b in _ACILIM.items():
        t = t.replace(a, f" {b} ")
    return re.sub(r"\s+", " ", _HAREKE.sub("", t)).strip()


def cumleler(metin: str, en_cok: int = 45) -> list[str]:
    """Satırları birleştirir, cümlelere böler. Noktasız uzun metni virgülden, o da yoksa kelimeden böler."""
    t = re.sub(r"\s+", " ", metin).strip()
    parcalar, bas = [], 0
    for m in re.finditer(r"[.؟?!][.؟?!»\")\]]*\s+", t):
        once = t[bas : m.start()].split()
        if once and not re.fullmatch(r"[\d/()\[\]-]+|\w", once[-1]):  # "٥٢٦. " ve "د. " cümle sonu değil
            parcalar.append(t[bas : m.end()])
            bas = m.end()
    parcalar.append(t[bas:])
    sonuc = []
    for p in parcalar:
        k = p.split()
        while len(k) > en_cok:
            aday = [i for i in range(en_cok // 3, en_cok) if k[i - 1][-1] in "؛،,:;"]
            i = aday[-1] if aday else en_cok
            sonuc.append(" ".join(k[:i]))
            k = k[i:]
        if not k:
            continue
        if sonuc and not re.search(r"[^\W\d_]", " ".join(k)):  # yalnız dipnot sayısı kaldıysa
            sonuc[-1] += " " + " ".join(k)
        else:
            sonuc.append(" ".join(k))
    return sonuc


def _ebeveynle_ol():
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # uygulama çökerse sunucu geride kalmasın


class Hy:
    """llama.cpp'nin sunucusu; yalnız bu bilgisayardan erişilir.

    Aynı iş parçacığından kurulmalı ve o iş parçacığı yaşamalı (bkz. _ebeveynle_ol).
    """

    def __init__(self, yol: Path):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        sunucu = next((KOK / "vendor").rglob("llama-server"))
        self.p = subprocess.Popen(
            [sunucu, "-m", yol, "--host", "127.0.0.1", "--port", str(self.port), "-t", str(CEKIRDEK), "-c", "2048",
             "-np", "1", "-ngl", "0", "--jinja", "--offline"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=_ebeveynle_ol)
        self.hazir = False

    def bekle(self):
        son = time.monotonic() + 60
        while not self.hazir:
            if self.p.poll() is not None:
                raise RuntimeError("Çeviri modeli açılamadı.")
            if time.monotonic() > son:
                raise RuntimeError("Çeviri modeli bir dakikada açılmadı.")
            try:
                b = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
                b.request("GET", "/health")
                self.hazir = b.getresponse().status == 200
            except OSError:
                pass
            if not self.hazir:
                time.sleep(0.05)

    def sor(self, istek: str):
        """Yanıtı geldikçe parça parça verir. Üreteç kapatılırsa sunucu da durur."""
        self.bekle()
        b = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        try:
            b.request("POST", "/v1/chat/completions", json.dumps({
                "messages": [{"role": "user", "content": istek}], "temperature": 0, "repeat_penalty": 1.05,
                "max_tokens": 700, "stream": True}), {"Content-Type": "application/json"})
            y = b.getresponse()
            if y.status != 200:
                raise RuntimeError(f"Çeviri modeli yanıt vermedi ({y.status}).")
            for satir in y:
                if satir.startswith(b"data: {"):
                    yield json.loads(satir[6:])["choices"][0]["delta"].get("content") or ""
        finally:
            b.close()

    def cevir(self, cumle: str, terimler: dict | None = None):
        on = "Refer to the following translations:\n" + "\n".join(f"{a} → {b}" for a, b in terimler.items()) + "\n\n" if terimler else ""
        yield from self.sor(on + YONERGE + hazirla(cumle))

    def kapat(self):
        self.p.terminate()
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()


class Nllb:
    def __init__(self, yol: Path):
        import ctranslate2
        from tokenizers import Tokenizer

        self.model = ctranslate2.Translator(str(yol), device="cpu", compute_type="int8", intra_threads=CEKIRDEK)
        self.tok = Tokenizer.from_file(str(yol / "tokenizer.json"))

    def cevir(self, cumle: str, terimler: dict | None = None):  # NLLB terim almaz
        girdi = ["arb_Arab"] + self.tok.encode(hazirla(cumle), add_special_tokens=False).tokens + ["</s>"]
        s = self.model.translate_batch([girdi], target_prefix=[["tur_Latn"]], beam_size=4, max_decoding_length=512, no_repeat_ngram_size=4)
        yield self.tok.decode([self.tok.token_to_id(x) for x in s[0].hypotheses[0][1:]]).replace(" &amp; apos; ", "'").strip()

    def kapat(self):
        self.model.unload_model()


def ac(ad: str):
    yol = MODELLER[ad]
    if not yol.exists():
        raise RuntimeError(f"{ad} kurulu değil.")
    return (Hy if yol.suffix == ".gguf" else Nllb)(yol)
