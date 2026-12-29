"""Ekranın donmuş görüntüsü üstünde kare seçtiren örtü (her monitöre bir tane).

GNOME'un ekran görüntüsü aracı gibi davranır: pencere yöneticisi örtüyü görmez, klavye seçim bitene kadar bizdedir.
Böylece Süper, Alt+Tab, Alt+F4 seçimi arkaya atamaz."""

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
BOS_SURE = 60  # sn; fare bu kadar durursa vazgeçilir, yoksa klavye bizdeyken ekran kilitlenemez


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
        self.acik, self.son = True, GLib.get_monotonic_time()
        self.goruntu = ekran.yakala()
        monitorler = list(Gdk.Display.get_default().get_monitors())
        k = [m.get_geometry() for m in monitorler]
        # X11'de bütün monitörler aynı tam sayı ölçeği kullanır
        self.olcek = self.goruntu.shape[1] / max(g.x + g.width for g in k)
        try:
            for g in k:
                self._pencere(app, g)
        except Exception:
            self.kapat()
            raise
        if self._tut():  # kısayolun tuşları hâlâ basılıysa bırakılana kadar yeniden dene
            GLib.timeout_add(15, self._tut)
        GLib.timeout_add_seconds(5, self._bos_mu)

    def _tut(self):
        return self.acik and not ekran.klavyeyi_tut(lambda tus: tus == Gdk.KEY_Escape and self.birak())

    def _bos_mu(self):
        if self.acik and GLib.get_monotonic_time() - self.son > BOS_SURE * 1_000_000:
            self.birak()
        return self.acik

    def birak(self):
        if self.acik:
            self.kapat()
            self.vazgecildi()

    def _pencere(self, app, g):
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
        sag = Gtk.GestureClick(button=3)
        sag.connect("pressed", lambda *_: self.birak())
        p.add_controller(sag)
        fare = Gtk.EventControllerMotion()
        fare.connect("motion", lambda *_: setattr(self, "son", GLib.get_monotonic_time()))
        p.add_controller(fare)
        p.connect("close-request", lambda *_: self.birak() or True)
        p.set_size_request(g.width, g.height)  # GTK yoksa ekranın %80'ine küçültüyor
        Gtk.Widget.realize(p)
        self.pencereler.append(p)
        xid = p.get_surface().get_xid()
        p.get_display().sync()  # pencere sunucuda gerçekten oluşsun; ekran.py ayrı bağlantı kullanıyor
        yer = xid, *(round(v * o) for v in (g.x, g.y, g.width, g.height))
        ekran.ortu_yap(xid)
        ekran.yerlestir(*yer)
        p.present()
        p.get_display().sync()
        ekran.yerlestir(*yer)

    def _sec(self, kutu, g):
        x, y, w, h = kutu
        x, y = x + g.x, y + g.y
        self.kapat()
        o = self.olcek
        self.secildi(self.goruntu, tuple(round(v * o) for v in (x, y, x + w, y + h)), (x, y, w, h), g)

    def kapat(self):
        self.acik = False
        ekran.klavyeyi_birak()
        for p in self.pencereler:
            p.destroy()
        self.pencereler = []
