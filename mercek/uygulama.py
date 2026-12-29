"""Mercek uygulaması: arka planda bekler, kısayolla alan seçtirir, çeviriyi gösterir."""

import os
import sys

os.environ.setdefault("GDK_BACKEND", "x11")

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import ekran
from .ayar import KOK, UYGULAMA, Ayarlar, Gecmis
from .isci import Isci


class Uygulama(Adw.Application):
    def __init__(self):
        super().__init__(application_id=UYGULAMA)
        self.ana = self.sonuc = self.secici = None
        self.no, self.parcalar, self.gizli, self.kapanis = 0, {}, [], 0

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.ayar, self.gecmis = Ayarlar(), Gecmis()
        self.isci = Isci(self.ayar, self.gecmis, lambda *a: GLib.idle_add(self._haber, *a))
        for ad, is_ in (("sec", self.sec), ("kapat", self.quit)):
            e = Gio.SimpleAction.new(ad, None)
            e.connect("activate", lambda *_a, is_=is_: is_())
            self.add_action(e)
        c = Gtk.CssProvider()
        c.load_from_path(str(KOK / "veri/stil.css"))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), c, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        Gtk.Window.set_default_icon_name(UYGULAMA)
        try:
            ekran.aktifi_dinle(self._one_gecen)
        except RuntimeError as e:  # X11 yok: ayarlar yine açılsın, seçimde söylenir
            print(e)
        self.hold()  # pencereler kapansa da kısayol için beklesin

    def do_activate(self):
        if not self.ana:
            from .ana import Ana

            self.ana = Ana(self, self.ayar, self.gecmis)
            self.ana.connect("close-request", lambda *_: setattr(self, "ana", None))
        self.ana.yenile()
        self.ana.present()

    def do_shutdown(self):
        self.isci.kapat()
        Adw.Application.do_shutdown(self)

    # --- seçim ---
    def sec(self):
        if self.secici is True:  # açılmak üzere
            return
        if self.secici:  # açık kalmış seçim yeni basışı engellemesin
            self.secici.kapat()
        self.isci.isit()
        # Kendi pencerelerimiz yazıyı örtmesin
        if self.sonuc:
            self.sonuc.balonu_kaldir()
        for p in (self.sonuc, self.ana):
            if p and p.get_mapped():
                ekran.saydam(p.get_surface().get_xid(), True)
                self.gizli.append(p)
        yeni_kapandi = GLib.get_monotonic_time() - self.kapanis < 300_000
        bekle = 100 if self.gizli or self.secici or yeni_kapandi else 1
        self.secici = True
        GLib.timeout_add(bekle, self._sec)

    def _sec(self):
        from .secim import Secici

        try:
            self.secici = Secici(self, self._secildi, self._vazgecildi)
        except Exception as e:
            self._vazgecildi()
            self._pencere().hata(str(e))
            self.sonuc.goster()
        return False

    def _vazgecildi(self):
        self.secici = None
        for p in self.gizli:
            if p.get_mapped():
                ekran.saydam(p.get_surface().get_xid(), False)
        self.gizli = []
        if self.sonuc:  # seçim sürerken öne başka pencere geçmiş olabilir
            self._one_gecen(ekran.aktif())

    def _one_gecen(self, xid):
        """Başka pencereye geçilince çeviri penceresi kapanır; genel görünüm (Süper) kapatmaz."""
        s = self.sonuc
        if not xid or self.secici or not s or not s.get_mapped():
            return
        if xid == s.get_surface().get_xid():
            s.one_geldi = True
        elif s.one_geldi:
            s.close()

    def _secildi(self, goruntu, kutu, ekran_kutusu, monitor):
        import cv2

        if self.sonuc:  # yenisi gelecek; eskisi bir an görünmesin
            self.gizli = [x for x in self.gizli if x is not self.sonuc]
        self._vazgecildi()

        self.parcalar = {}
        self.no = self.isci.cevir(cv2.cvtColor(goruntu, cv2.COLOR_BGRA2GRAY), kutu)
        p = self._pencere()
        p.basla()
        p.goster(ekran_kutusu, monitor)

    # --- sonuç ---
    def _pencere(self):
        from .sonuc import Sonuc

        if self.sonuc:
            self.sonuc.balonu_kaldir()
            self.sonuc.destroy()  # yazı boyu değişmiş olabilir; yenisi ucuz
        self.sonuc = Sonuc(self, self.ayar, self._sonuc_kapandi, lambda *a: self.isci.tikla(self.no, *a))
        return self.sonuc

    def _sonuc_kapandi(self):
        self.kapanis = GLib.get_monotonic_time()
        self.isci.vazgec()
        self.no, self.sonuc = 0, None

    def _haber(self, no, tur, veri):
        if no != self.no or not self.sonuc:
            return False
        if tur == "arapca":
            self.sonuc.arapca_koy(veri)
        elif tur == "parca":
            self.parcalar[veri[0]] = veri[1]
            self.sonuc.turkce_koy("\n".join(self.parcalar.values()))
        elif tur == "kart":
            self.sonuc.kart_koy(veri)
        elif tur == "tik":
            self.sonuc.balon_ac(*veri)
        elif tur == "kart_bitti":
            if self.ana:
                self.ana.yenile()
        elif tur == "bitti":
            self.sonuc.turkce_koy(veri, bitti=True)
            if self.ana:
                self.ana.yenile()
        else:
            self.sonuc.hata(veri)
        return False

    def eskiyi_goster(self, k):
        self.isci.vazgec()
        self.no = 0
        p = self._pencere()
        p.arapca_koy(k["arapca"])
        p.turkce_koy(k["turkce"], bitti=True)
        if k.get("model") == "sözlük":  # kelime kartı kısa hâliyle saklanır, yeniden kurulur
            self.no = self.isci.kart(k["arapca"])
        p.goster()


def main():
    GLib.set_application_name("Mercek")
    GLib.set_prgname(UYGULAMA)
    return Uygulama().run(sys.argv)
