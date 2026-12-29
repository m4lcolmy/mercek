"""Modelleri arka planda hazır tutan tek iş parçacığı.

Okuma ve çeviri hep burada yapılır; arayüz hiç beklemez. Yeni bir seçim eskisini iptal eder.
"""

import ctypes
import gc
import queue
import threading
import time
import traceback

from . import ceviri, sozluk
from .ayar import Ayarlar, Gecmis


class Isci:
    def __init__(self, ayar: Ayarlar, gecmis: Gecmis, bildir):
        """bildir(no, tür, veri): türler 'arapca', 'kart' (sozluk.Kart), 'parca' (sıra, metin), 'bitti', 'hata', 'tik' (Kart)."""
        self.ayar, self.gecmis, self.bildir = ayar, gecmis, bildir
        self.no = 0  # son isteğin numarası; küçük numaralı işler bırakılır
        self.okuyucu = self.cevirmen = self.cevirmen_ad = self.sozluk = None
        self.sira = queue.Queue()
        self.son = time.monotonic()
        self.is_parcacigi = threading.Thread(target=self._dongu, daemon=True)
        self.is_parcacigi.start()

    # --- arayüzün çağırdıkları ---
    def isit(self):
        """Kullanıcı alanı seçerken modelleri yükle."""
        self.sira.put((self._yukle, ()))

    def cevir(self, gri, kutu) -> int:
        self.no += 1
        self.sira.put((self._cevir, (self.no, gri, kutu)))
        return self.no

    def tikla(self, no, kelime, cumle, ceviri):
        """Arapça metinde tıklanan kelimenin kartı; süren çeviriyi bölmez, sıraya girer."""
        self.sira.put((self._tikla, (no, kelime, cumle, ceviri)))

    def kart(self, arapca, cumle="") -> int:
        self.no += 1
        self.sira.put((self._kart_goster, (self.no, arapca)))
        return self.no

    def vazgec(self):
        self.no += 1

    def kapat(self):
        self.no += 1
        self.sira.put(None)
        self.is_parcacigi.join(8)

    # --- iş parçacığı ---
    def _dongu(self):
        while True:
            try:
                is_ = self.sira.get(timeout=5)
            except queue.Empty:
                dk = self.ayar["bellek_dk"]
                if dk and (self.okuyucu or self.cevirmen) and time.monotonic() - self.son > dk * 60:
                    self._bosalt()
                continue
            if is_ is None:
                self._bosalt()
                return
            try:
                is_[0](*is_[1])
            except Exception as e:
                traceback.print_exc()
                if is_[1]:
                    self.bildir(is_[1][0], "hata", str(e) if isinstance(e, RuntimeError) else "Beklenmeyen bir hata oldu.")
            self.son = time.monotonic()

    def _yukle(self):
        if self.cevirmen and self.cevirmen_ad != self.ayar["model"] or isinstance(self.cevirmen, ceviri.Hy) and self.cevirmen.p.poll() is not None:
            self.cevirmen.kapat()
            self.cevirmen = None
        if self.cevirmen is None:
            self.cevirmen, self.cevirmen_ad = ceviri.ac(self.ayar["model"]), self.ayar["model"]  # Hy arka planda yüklenir
        self._okuyucu_yukle()

    def _okuyucu_yukle(self):
        if self.okuyucu is None:
            from .ocr import Okuyucu

            self.okuyucu = Okuyucu()

    def _sozluk(self):
        if self.sozluk is None and sozluk.kurulu():
            self.sozluk = sozluk.Sozluk()
        return self.sozluk

    def _tikla(self, no, kelime, cumle, ceviri):
        s = self._sozluk()
        k = s and s.kart(kelime, cumle, ceviri)
        self.bildir(no, "tik", (kelime, k))

    def _kart_goster(self, no, arapca):
        s = self._sozluk()
        k = s and s.kart(arapca)
        if k:
            self.bildir(no, "kart", k)

    def _tek_cumle(self, no, cumle, terimler=None):
        """Bir cümleyi çevirir; iş iptal edilirse None."""
        t, akis = "", self.cevirmen.cevir(cumle, terimler)
        for p in akis:
            if no != self.no:
                akis.close()
                return None
            t += p
        return t.strip()

    def _kisa(self, no, arapca, cevre) -> bool:
        """Kelime ya da ibare kartı. Sözlükte yoksa False: o zaman model çevirir."""
        s = self._sozluk()
        n = sozluk.kelime_sayisi(arapca)
        if not s or not 1 <= n <= sozluk.IBARE_EN_COK:
            return False
        k = s.kart(arapca)
        if not k:
            return False
        if n > 1 and not k.anlam:  # kalıp değil: ibareyi model çevirir, kelimeler altta durur
            self._yukle()
            k.ceviri = self._tek_cumle(no, " ".join(arapca.split()), s.terimler(arapca))
            if k.ceviri is None:
                return True
        self.bildir(no, "kart", k)
        if not k.anlam and sozluk.kelime_sayisi(cevre) >= n + 2:  # satırın çevirisi doğru anlamı seçtirir
            self._yukle()
            c = self._tek_cumle(no, " ".join(cevre.split()), s.terimler(cevre))
            if c is None:
                return True
            yeni = s.kart(arapca, cevre, c)
            if yeni:
                yeni.ceviri = k.ceviri
                k = yeni
            self.bildir(no, "kart", k)
        if self.ayar["gecmis"]:
            self.gecmis.ekle(arapca, k.ozet, "sözlük" if not k.ceviri else self.cevirmen_ad)
        self.bildir(no, "kart_bitti", k.ozet)
        return True

    def _cevir(self, no, gri, kutu):
        if no != self.no:
            return
        self._okuyucu_yukle()
        arapca, cevre = map(ceviri.okunur, self.okuyucu.oku_cevreli(gri, kutu))
        if not any("ء" <= c <= "ي" for c in arapca):
            self.bildir(no, "hata", "Bu alanda Arapça yazı bulunamadı.")
            return
        self.bildir(no, "arapca", arapca)
        if no != self.no or self._kisa(no, arapca, cevre):
            return
        self._yukle()
        s, cumleler = self._sozluk(), []
        for i, c in enumerate(ceviri.cumleler(arapca)):
            cumleler.append("")
            akis = self.cevirmen.cevir(c, s.terimler(c) if s else None)
            for p in akis:
                if no != self.no:
                    akis.close()
                    return
                cumleler[i] += p
                self.bildir(no, "parca", (i, cumleler[i].strip()))
        turkce = "\n".join(c.strip() for c in cumleler)
        if self.ayar["gecmis"]:
            self.gecmis.ekle(arapca, turkce, self.cevirmen_ad)
        self.bildir(no, "bitti", turkce)

    def _bosalt(self):
        if self.cevirmen:
            self.cevirmen.kapat()
        self.okuyucu = self.cevirmen = None
        gc.collect()
        ctypes.CDLL(None).malloc_trim(0)
