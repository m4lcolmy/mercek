"""Çeviriyi gösteren küçük pencere."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkX11", "4.0")
from gi.repository import Adw, Gdk, GdkX11, GLib, Gtk, Pango

from . import ekran, sozluk
from .kart import kart_yap

EN, EN_DAR, EN_COK_BOY, EN_AZ_YER, BOSLUK = 480, 400, 560, 260, 12


def yazi(boy, sinif=None, **k):
    e = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True, focusable=False, **k)
    o = Pango.AttrList()
    o.insert(Pango.attr_size_new(int(boy * Pango.SCALE)))
    o.insert(Pango.attr_line_height_new(1.25 if sinif is None else 1.1))
    e.set_attributes(o)
    if sinif:
        e.add_css_class(sinif)
    return e


class Sonuc(Adw.Window):
    def __init__(self, app, ayar, kapandi, tiklandi=None):
        super().__init__(application=app, title="Mercek", default_width=EN, width_request=320)
        self.kapandi, self.turkce, self.yer, self.en_cok = kapandi, "", None, EN_COK_BOY

        self.en = EN
        self.boy, self.tiklandi, self.balon, self.arapca_metin, self.basilan = ayar["yazi"], tiklandi, None, "", None
        self.kopya = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="Çeviriyi kopyala (Ctrl+C)", sensitive=False)
        self.kopya.connect("clicked", lambda *_: self.kopyala())
        bas = Adw.HeaderBar(decoration_layout=":close")
        bas.pack_start(self.kopya)

        self.bekle = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=20, margin_bottom=20)
        self.bekle.append(Gtk.Spinner(spinning=True))
        self.durum = Gtk.Label()
        self.bekle.append(self.durum)

        self.ceviri = yazi(ayar["yazi"], xalign=0, halign=Gtk.Align.FILL, visible=False)
        self.arapca = yazi(ayar["yazi"] * 1.35, "mercek-arapca", xalign=1, justify=Gtk.Justification.RIGHT)
        t = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("pressed", lambda _g, n, x, y: setattr(self, "basilan", (n, x, y)))
        self.arapca.add_controller(t)
        # Seçilebilir yazı tıklamayı sahiplenir, "released" gelmez: bırakmayı ham olaydan al
        t = Gtk.EventControllerLegacy(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("event", self._birakma)
        self.arapca.add_controller(t)
        self.kart = Gtk.Box(visible=False)
        kaynak = Gtk.Box(margin_top=8)
        kaynak.add_css_class("mercek-kaynak")
        self.arapca.set_hexpand(True)
        kaynak.append(self.arapca)
        self.acilir = Gtk.Expander(label="Arapça metin  ·  anlamı için kelimeye tıkla", child=kaynak, visible=False, margin_top=14)
        self.acilir.connect("notify::expanded", lambda *_: self._boy())

        self.kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=20, margin_end=20, margin_top=4, margin_bottom=20)
        for w in (self.bekle, self.kart, self.ceviri, self.acilir):
            self.kutu.append(w)
        self.bas = bas
        g = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=self.kutu, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True))
        g.add_top_bar(bas)
        self.bildirim = Adw.ToastOverlay(child=g)
        self.set_content(self.bildirim)

        t = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("key-pressed", self._tus)
        self.add_controller(t)
        self.connect("close-request", lambda *_: self.kapandi())

    def _tus(self, _c, tus, _kod, durum):
        if tus == Gdk.KEY_Escape:
            self.close()
            return True
        if tus in (Gdk.KEY_c, Gdk.KEY_C) and durum & Gdk.ModifierType.CONTROL_MASK:
            for e in (self.ceviri, self.arapca):  # seçili parça varsa yalnız onu
                var, a, b = e.get_selection_bounds() if e.get_selection_bounds() else (False, 0, 0)
                if var and a != b:
                    self.kopyala(e.get_text()[a:b])
                    return True
            self.kopyala()
            return True
        return False

    def kopyala(self, metin=None):
        metin = metin or self.turkce
        if metin:
            self.get_clipboard().set(metin)
            self.bildirim.add_toast(Adw.Toast(title="Kopyalandı", timeout=1))

    # --- içerik ---
    def basla(self):
        self.turkce = ""
        self.durum.set_label("Okunuyor…")
        self.bekle.get_first_child().set_visible(True)
        self.bekle.set_visible(True)
        self.ceviri.set_visible(False)
        self.kart.set_visible(False)
        self.acilir.set_visible(False)
        self.kopya.set_sensitive(False)
        self._boy()

    def arapca_koy(self, metin):
        self.arapca_metin = metin
        self.arapca.set_label(metin)
        self.acilir.set_visible(True)
        self.durum.set_label("Çevriliyor…")
        self._boy()

    def turkce_koy(self, metin, bitti=False):
        self.turkce = metin
        self.bekle.set_visible(not metin and not bitti)
        self.ceviri.set_label(metin)
        self.ceviri.set_visible(bool(metin))
        self.kopya.set_sensitive(bitti and bool(metin))
        self._boy()

    def kart_koy(self, kart):
        """Kelime ya da ibare kartı, çevirinin yerine geçer."""
        c = self.kart.get_first_child()
        if c:
            self.kart.remove(c)
        y = kart_yap(kart, self.boy)
        y.set_hexpand(True)
        self.kart.append(y)
        self.turkce = kart.ozet
        self.bekle.set_visible(False)
        self.ceviri.set_visible(False)
        self.acilir.set_visible(not kart.tek)  # tek kelimede Arapçası zaten kartta
        self.kart.set_visible(True)
        self.kopya.set_sensitive(True)
        self._boy()
        GLib.timeout_add(60, lambda: self._boy() and False)  # yeni yazıların boyu yerleşince kesinleşir

    # --- metindeki kelimeye tıklama ---
    def _birakma(self, c, _olay):
        olay = c.get_current_event()  # PyGObject olayı parametre olarak boş veriyor
        if olay and olay.get_event_type() == Gdk.EventType.BUTTON_RELEASE and self.basilan and self.tiklandi:
            n, x, y = self.basilan
            self.basilan = None
            GLib.idle_add(lambda: n == 1 and self._kelime_tik(x, y) and False)
        return False

    def _kelime_tik(self, x, y):
        s = self.arapca.get_selection_bounds()
        if s and s[0]:  # sürükleyip yazı seçti, kelime sormuyor
            return
        ox, oy = self.arapca.get_layout_offsets()
        icinde, bayt, _ = self.arapca.get_layout().xy_to_index(int((x - ox) * Pango.SCALE), int((y - oy) * Pango.SCALE))
        if not icinde:
            return
        t = self.arapca_metin
        i = len(t.encode()[:bayt].decode(errors="ignore"))
        m = next((m for m in sozluk.KELIME.finditer(t) if m.start() <= i < m.end()), None)
        if not m:
            return
        self.tik_yeri = (x, y)
        self.tiklandi(m.group(), t, self.turkce)

    def balon_ac(self, kelime, kart):
        if self.balon:
            self.balon.unparent()
        ic = kart_yap(kart, self.boy * 0.93) if kart else Gtk.Label(label="Bu kelime sözlükte yok.")
        for y in ("top", "bottom", "start", "end"):
            getattr(ic, f"set_margin_{y}")(10)
        ic.set_size_request(300 if kart else -1, -1)
        self.balon = Gtk.Popover(child=ic, position=Gtk.PositionType.TOP)
        self.balon.set_parent(self.arapca)
        d = Gdk.Rectangle()
        d.x, d.y, d.width, d.height = int(self.tik_yeri[0]), int(self.tik_yeri[1]) - 12, 1, 24
        self.balon.set_pointing_to(d)
        self.balon.popup()

    def hata(self, metin):
        self.bekle.get_first_child().set_visible(False)
        self.durum.set_label(metin)
        self.bekle.set_visible(True)
        self._boy()

    def _boy(self):
        """Pencereyi içeriği kadar yapar, çok uzarsa kaydırma çubuğu çıkar."""
        en = max(self.get_width(), self.en) if self.get_mapped() else self.en
        boy = self.kutu.measure(Gtk.Orientation.VERTICAL, en)[1] + self.bas.measure(Gtk.Orientation.VERTICAL, -1)[1]
        boy = min(boy, self.en_cok)
        self.set_default_size(en, boy)
        if self.yer and self.get_mapped():
            self._tasi(boy)

    # --- yer ---
    def goster(self, kutu=None, monitor=None):
        """Pencereyi seçimin altına, sığmazsa üstüne koyar."""
        Gtk.Widget.realize(self)
        y = self.get_surface()
        y.set_user_time(GdkX11.x11_get_server_time(y))
        self.yer, self.en = None, EN
        if kutu:
            x, ust, w, h = kutu
            self.en = EN if w > 260 or h > 90 else EN_DAR  # birkaç kelimeye dar pencere yeter
            alt_bosluk = monitor.y + monitor.height - (ust + h) - 2 * BOSLUK
            ust_bosluk = ust - monitor.y - 2 * BOSLUK - 32  # GNOME'un üst çubuğu
            sol = min(max(x + w - self.en, monitor.x + BOSLUK), monitor.x + monitor.width - self.en - BOSLUK)
            if alt_bosluk >= EN_AZ_YER or alt_bosluk >= ust_bosluk:
                self.yer, self.en_cok = (sol, ust + h + BOSLUK, False), max(EN_AZ_YER, min(EN_COK_BOY, alt_bosluk))
            else:  # üstte: alt kenarı seçimin üstünde sabit kalır, yukarı doğru büyür
                self.yer, self.en_cok = (sol, ust - BOSLUK, True), min(EN_COK_BOY, ust_bosluk)
        self.present()
        self._boy()
        GLib.timeout_add(60, lambda: self._boy() and False)

    def _tasi(self, boy):
        sol, y, yukari = self.yer
        golge_x, golge_y = self.get_surface_transform()  # pencerenin gölge payı
        o = self.get_scale_factor()
        ekran.tasi(self.get_surface().get_xid(), round((sol - golge_x) * o), round((y - (boy if yukari else 0) - golge_y) * o))
