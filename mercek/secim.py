"""Ekranın donmuş görüntüsü üstünde kare seçtiren pencereler (her monitöre bir tane)."""

import gi

for ad, surum in (("Gtk", "4.0"), ("Gdk", "4.0"), ("GdkX11", "4.0"), ("Gsk", "4.0"), ("Graphene", "1.0")):
    gi.require_version(ad, surum)
from gi.repository import Gdk, GdkX11, GLib, Graphene, Gsk, Gtk

from . import ekran



def renk(ad):
    r = Gdk.RGBA()
    r.parse(ad)
    return r


KARARTMA, CIZGI = renk("rgba(0,0,0,0.42)"), renk("#ffc233")
EN_AZ = 6  # piksel; bundan küçük sürükleme seçim sayılmaz


def dikdortgen(x, y, w, h):
    return Graphene.Rect().init(x, y, w, h)


class Tuval(Gtk.Widget):
    def __init__(self, doku, secildi):
        super().__init__(hexpand=True, vexpand=True, cursor=Gdk.Cursor.new_from_name("crosshair"))
        self.doku, self.secildi, self.kutu = doku, secildi, None
        s = Gtk.GestureDrag()
        s.connect("drag-begin", lambda g, x, y: self._ciz(x, y, 0, 0))
        s.connect("drag-update", lambda g, w, h: self._ciz(*g.get_start_point()[1:], w, h))
        s.connect("drag-end", self._bitti)
        self.add_controller(s)

    def _ciz(self, x, y, w, h):
        x1, y1 = min(max(x + w, 0), self.get_width()), min(max(y + h, 0), self.get_height())
        self.kutu = (min(x, x1), min(y, y1), abs(x1 - x), abs(y1 - y))
        self.queue_draw()

    def _bitti(self, g, w, h):
        self._ciz(*g.get_start_point()[1:], w, h)
        if self.kutu[2] >= EN_AZ and self.kutu[3] >= EN_AZ:
            self.secildi(self.kutu)
        else:
            self.kutu = None
            self.queue_draw()

    def do_snapshot(self, s):
        W, H = self.get_width(), self.get_height()
        s.append_texture(self.doku, dikdortgen(0, 0, W, H))
        if not self.kutu:
            s.append_color(KARARTMA, dikdortgen(0, 0, W, H))
            return
        x, y, w, h = self.kutu
        for d in ((0, 0, W, y), (0, y + h, W, H - y - h), (0, y, x, h), (x + w, y, W - x - w, h)):
            s.append_color(KARARTMA, dikdortgen(*d))
        cerceve = Gsk.RoundedRect()
        cerceve.init_from_rect(dikdortgen(x - 2, y - 2, w + 4, h + 4), 3)
        s.append_border(cerceve, [2] * 4, [CIZGI] * 4)


class Secici:
    """secildi(goruntu, piksel kutusu, ekran kutusu) ya da vazgecildi() bir kez çağrılır."""

    def __init__(self, app, secildi, vazgecildi):
        self.secildi, self.vazgecildi, self.pencereler = secildi, vazgecildi, []
        self.goruntu = ekran.yakala()
        monitorler = list(Gdk.Display.get_default().get_monitors())
        k = [m.get_geometry() for m in monitorler]
        # X11'de bütün monitörler aynı tam sayı ölçeği kullanır
        self.olcek = self.goruntu.shape[1] / max(g.x + g.width for g in k)
        for m, g in zip(monitorler, k):
            self._pencere(app, m, g)

    def _pencere(self, app, monitor, g):
        o = self.olcek
        parca = self.goruntu[round(g.y * o) : round((g.y + g.height) * o), round(g.x * o) : round((g.x + g.width) * o)]
        doku = Gdk.MemoryTexture.new(parca.shape[1], parca.shape[0], Gdk.MemoryFormat.B8G8R8A8_PREMULTIPLIED,
                                     GLib.Bytes.new(parca.tobytes()), parca.shape[1] * 4)
        p = Gtk.Window(application=app, decorated=False, title="Mercek — alan seç")
        p.add_css_class("mercek-secim")
        ust = Gtk.Overlay(child=Tuval(doku, lambda kutu: self._sec(kutu, g)))
        ipucu = Gtk.Label(label="Arapça yazıyı kare içine al  ·  Esc: vazgeç", halign=Gtk.Align.CENTER, valign=Gtk.Align.START,
                          margin_top=28, can_target=False)
        ipucu.add_css_class("mercek-ipucu")
        ust.add_overlay(ipucu)
        p.set_child(ust)
        t = Gtk.EventControllerKey()
        t.connect("key-pressed", lambda _c, tus, *_: tus == Gdk.KEY_Escape and (self.kapat(), self.vazgecildi()) and True)
        p.add_controller(t)
        sag = Gtk.GestureClick(button=3)
        sag.connect("pressed", lambda *_: (self.kapat(), self.vazgecildi()))
        p.add_controller(sag)
        p.set_default_size(g.width, g.height)  # boysuz pencere X11'de tam ekran olmuyor
        p.fullscreen_on_monitor(monitor)
        Gtk.Widget.realize(p)
        yuzey = p.get_surface()
        yuzey.set_skip_taskbar_hint(True)
        yuzey.set_user_time(GdkX11.x11_get_server_time(yuzey))  # GNOME odağı versin
        p.present()
        self.pencereler.append(p)

    def _sec(self, kutu, g):
        x, y, w, h = kutu
        x, y = x + g.x, y + g.y
        self.kapat()
        o = self.olcek
        self.secildi(self.goruntu, tuple(round(v * o) for v in (x, y, x + w, y + h)), (x, y, w, h), g)

    def kapat(self):
        for p in self.pencereler:
            p.destroy()
        self.pencereler = []
