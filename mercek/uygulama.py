"""Mercek uygulaması: arka planda bekler, kısayolla alan seçtirir, çeviriyi gösterir."""

import os
import sys

os.environ.setdefault("GDK_BACKEND", "x11")

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from .ayar import KOK, UYGULAMA, Ayarlar, Gecmis
from .isci import Isci


class Uygulama(Adw.Application):
    def __init__(self):
        super().__init__(application_id=UYGULAMA)
        self.ana = self.sonuc = self.secici = None
        self.no, self.parcalar = 0, {}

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
        if self.secici:
            return
        self.isci.isit()
        # Kendi pencerelerimiz yazıyı örtmesin
        acik = [p for p in (self.sonuc, self.ana) if p and p.get_visible()]
        for p in acik:
            p.set_visible(False)
        self.secici = True
        GLib.timeout_add(220 if acik else 1, self._sec)

    def _sec(self):
        from .secim import Secici

        try:
            self.secici = Secici(self, self._secildi, self._vazgecildi)
        except Exception as e:
            self.secici = None
            self._pencere().hata(str(e))
            self.sonuc.goster()
        return False

    def _vazgecildi(self):
        self.secici = None

    def _secildi(self, goruntu, kutu, ekran_kutusu, monitor):
        self.secici = None
        import cv2

        self.parcalar = {}
        self.no = self.isci.cevir(cv2.cvtColor(goruntu, cv2.COLOR_BGRA2GRAY), kutu)
        p = self._pencere()
        p.basla()
        p.goster(ekran_kutusu, monitor)

    # --- sonuç ---
    def _pencere(self):
        from .sonuc import Sonuc

        if self.sonuc:
            self.sonuc.destroy()  # yazı boyu değişmiş olabilir; yenisi ucuz
        self.sonuc = Sonuc(self, self.ayar, self._sonuc_kapandi, lambda *a: self.isci.tikla(self.no, *a))
        return self.sonuc

    def _sonuc_kapandi(self):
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
