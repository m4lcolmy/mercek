"""Yollar, ayarlar ve çeviri geçmişi. Hepsi bu bilgisayarda, düz dosyalarda durur."""

import json
import os
import time
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
UYGULAMA = "io.github.m4lcolmy.Mercek"
AYAR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "mercek/ayarlar.json"
GECMIS = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "mercek/gecmis.jsonl"

VARSAYILAN = {
    "kisayol": "<Super><Shift>a",
    "yazi": 11,  # Türkçe çevirinin boyu (punto)
    "gorunum": "kart",  # çeviri penceresi: "kart" (küçük kart, açılır) ya da "cevap" (yalnız Türkçesi)
    "bellek_dk": 15,  # modeller kullanılmadan bu kadar bekler; 0 = hiç boşaltma
    "model": "Hy-MT3 1.8B",
    "gecmis": True,
}


def _yaz(yol: Path, metin: str):
    """Yarım kalan yazma dosyayı bozmasın: önce yanına yaz, sonra yerine koy."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".yeni")
    gecici.write_text(metin, encoding="utf-8")
    gecici.replace(yol)


class Ayarlar(dict):
    def __init__(self):
        super().__init__(VARSAYILAN)
        try:
            okunan = json.loads(AYAR.read_text(encoding="utf-8"))
            self.update({k: v for k, v in okunan.items() if k in VARSAYILAN and type(v) is type(VARSAYILAN[k])})
        except (OSError, ValueError, AttributeError):
            pass

    def koy(self, ad, deger):
        if self[ad] != deger:
            self[ad] = deger
            _yaz(AYAR, json.dumps(self, ensure_ascii=False, indent=1))


class Gecmis:
    """Her satırı bir çeviri olan dosya; en yenisi sonda."""

    def oku(self) -> list[dict]:
        kayitlar = []
        try:
            for s in GECMIS.read_text(encoding="utf-8").splitlines():
                try:
                    k = json.loads(s)
                    if {"zaman", "arapca", "turkce"} <= k.keys():
                        kayitlar.append(k)
                except (ValueError, AttributeError):
                    continue  # bozuk satır öbürlerini götürmesin
        except OSError:
            pass
        return kayitlar

    def ekle(self, arapca: str, turkce: str, model: str) -> dict:
        k = {"zaman": time.time(), "arapca": arapca, "turkce": turkce, "model": model}
        GECMIS.parent.mkdir(parents=True, exist_ok=True)
        with GECMIS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
        return k

    def sil(self, zaman: float):
        _yaz(GECMIS, "".join(json.dumps(k, ensure_ascii=False) + "\n" for k in self.oku() if k["zaman"] != zaman))

    def temizle(self):
        GECMIS.unlink(missing_ok=True)
