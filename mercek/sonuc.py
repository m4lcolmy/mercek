"""Çeviriyi gösteren küçük pencere.

Başlığı ve kapatma düğmesi yok: Esc ya da başka yere tıklamak kapatır, boş yerinden tutulup taşınır.
Eni ve boyu yazıya göre değişir. Ayrıntı (kök, Arapça metin…) kapalı gelir."""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkX11", "4.0")
from gi.repository import Adw, Gdk, GdkX11, GLib, Gtk, Pango

from . import ekran, sozluk
from .kart import GENIS, kart_yap

EN_COK_BOY, EN_AZ_YER, BOSLUK = 560, 200, 8
YERLESME = 400_000  # mikrosaniye; açılırken GNOME pencereyi kendi yerine koyabilir, o sürede yer yinelenir


def yazi(boy, sinif=None, **k):
    e = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, focusable=False, max_width_chars=GENIS, **{"selectable": True, **k})
    o = Pango.AttrList()
    o.insert(Pango.attr_size_new(int(boy * Pango.SCALE)))
    o.insert(Pango.attr_line_height_new(1.15 if sinif is None else 1.05))
    o.insert(Pango.attr_insert_hyphens_new(False))
    e.set_attributes(o)
    if sinif:
        e.add_css_class(sinif)
    return e


def dugme(simge, ipucu, tiklandi, *sinif):
    d = Gtk.Button(icon_name=simge, tooltip_text=ipucu, valign=Gtk.Align.CENTER, focusable=False)
    for c in ("flat", "mercek-dugme", *sinif):
        d.add_css_class(c)
    d.connect("clicked", lambda *_: tiklandi())
    return d


class Sonuc(Adw.Window):
    def __init__(self, app, ayar, kapandi, tiklandi=None):
        super().__init__(application=app, title="Mercek")
        self.add_css_class("mercek-sonuc")
        self.kapandi, self.turkce, self.yer, self.en_cok = kapandi, "", None, EN_COK_BOY
        self.one_geldi, self.konan, self.hedef, self.acilis = False, None, None, 0
        self.boy, self.tiklandi, self.balon, self.arapca_metin, self.basilan = ayar["yazi"], tiklandi, None, "", None
        self.kucuk = "cevap" if ayar["gorunum"] == "cevap" else "kapali"
        self.acik, self.veri = False, None  # veri: gösterilen kelime kartı, cümlede None

        self.bekle = Gtk.Box(spacing=8)
        self.bekle.append(Gtk.Spinner(spinning=True))
        self.durum = Gtk.Label(wrap=True, max_width_chars=GENIS, xalign=0)
        self.bekle.append(self.durum)

        # Cümle: çeviri, sağ altta düğmeler
        self.ceviri = yazi(self.boy, xalign=0, hexpand=True)
        self.cumle = Gtk.Box(spacing=4, visible=False)
        self.cumle.append(self.ceviri)
        self.cumle_arac = self._araclar()
        for d in self.cumle_arac:
            d.set_valign(Gtk.Align.END)
            self.cumle.append(d)
        self.kart = Gtk.Box(visible=False)

        # Sağdan sola yazıda Pango yönü çevirir: LEFT, kısa satırları sağa yaslar
        self.arapca = yazi(self.boy * 1.3, "mercek-arapca", xalign=1, justify=Gtk.Justification.LEFT)
        t = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("pressed", lambda _g, n, x, y: setattr(self, "basilan", (n, x, y)))
        self.arapca.add_controller(t)
        # Seçilebilir yazı tıklamayı sahiplenir, "released" gelmez: bırakmayı ham olaydan al
        t = Gtk.EventControllerLegacy(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("event", self._birakma)
        self.arapca.add_controller(t)
        self.kaynak = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, visible=False)
        self.kaynak.append(Gtk.Separator(margin_top=5, margin_bottom=3))
        self.kaynak.append(self.arapca)

        self.kutu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=11, margin_end=9, margin_top=6, margin_bottom=7)
        for w in (self.bekle, self.kart, self.cumle, self.kaynak):
            self.kutu.append(w)
        zemin = self.zemin = Gtk.ScrolledWindow(child=self.kutu, vexpand=True)
        self.boyut, self.denetim = (0, 0), 0
        self.set_content(zemin)

        t = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("key-pressed", self._tus)
        self.add_controller(t)
        t = Gtk.GestureClick(button=0, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("pressed", self._disina_tik)
        self.add_controller(t)
        t = Gtk.GestureDrag()  # başlık yok: boş yerden tutup taşı, "yalnız cevap"ta tıklayınca aç
        t.connect("drag-update", self._surukle)
        t.connect("drag-end", self._birakti)
        zemin.add_controller(t)
        t = Gtk.EventControllerMotion()
        t.connect("enter", lambda *_: self._kopya_goster(True))
        t.connect("leave", lambda *_: self._kopya_goster(False))
        self.add_controller(t)
        self.connect("close-request", self._kapaniyor)

    # --- düğmeler, tıklama, taşıma ---
    def _araclar(self):
        """(kopyala, aç/kapa). Kopyala yalnız fare penceredeyken görünür, yeri hep ayrılıdır."""
        return (dugme("edit-copy-symbolic", "Kopyala (Ctrl+C)", self.kopyala, "gizli"),
                dugme("pan-up-symbolic" if self.acik else "pan-down-symbolic", None if self.acik else "Ayrıntı", self.ac_kapa))

    def _kopyalar(self):
        return [d for d in (self.cumle_arac[0], getattr(self, "kart_arac", (None,))[0]) if d]

    def _kopya_goster(self, acik):
        for d in self._kopyalar():
            (d.remove_css_class if acik and self.turkce else d.add_css_class)("gizli")

    def ac_kapa(self):
        self.balonu_kaldir()
        self.acik = not self.acik
        self._ciz()

    def _surukle(self, g, x, y):
        if max(abs(x), abs(y)) < 6 or not g.get_current_event():
            return
        olay, (_, bx, by) = g.get_current_event(), g.get_start_point()
        _, px, py = olay.get_position()
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        self.yer = None  # artık yerini kullanıcı belirler
        self.get_surface().begin_move(olay.get_device(), 1, px - x, py - y, olay.get_time())
        g.reset()

    def _birakti(self, _g, x, y):
        if max(abs(x), abs(y)) < 6 and self.kucuk == "cevap" and not self.acik and self.turkce:
            self.ac_kapa()

    def _kapaniyor(self, *_):
        self.balonu_kaldir()
        if self.get_mapped():  # GNOME'un kapanış canlandırması görünmesin; hemen yeni seçim yapılırsa görüntüye girer
            ekran.saydam(self.get_surface().get_xid(), True)
        self.kapandi()
        return False

    def _disina_tik(self, g, *_):
        """Kelime kartının dışına, pencerenin herhangi bir yerine basınca kart kapanır."""
        olay = g.get_current_event()
        if self.balon and olay and olay.get_surface() == self.get_surface():
            self.balon.popdown()

    def _tus(self, _c, tus, _kod, durum):
        if tus == Gdk.KEY_Escape:
            if self.balon and self.balon.get_mapped():  # önce kelime kartı kapanır
                self.balon.popdown()
            else:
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
        if not metin:
            return
        self.get_clipboard().set(metin)
        for d in self._kopyalar():  # kopyalandığı simgeden belli olur
            d.remove_css_class("gizli")
            d.set_icon_name("object-select-symbolic")

            def eski(d=d):
                d.set_icon_name("edit-copy-symbolic")
                d.add_css_class("gizli")
            GLib.timeout_add(1200, eski)

    # --- içerik ---
    def basla(self):
        self.turkce, self.veri = "", None
        self.durum.set_label("Okunuyor…")
        self._ciz()

    def arapca_koy(self, metin):
        self.arapca_metin = metin
        self.arapca.set_label(metin)
        self.durum.set_label("Çevriliyor…")
        self._ciz()

    def turkce_koy(self, metin, bitti=False):
        self.turkce = metin
        self.ceviri.set_label(metin)
        # Çeviri akarken en değişip durmasın; bitince yazıya göre daralır
        self.ceviri.set_width_chars(-1 if bitti else GENIS)
        self._ciz()

    def kart_koy(self, kart):
        """Kelime ya da ibare kartı, çevirinin yerine geçer."""
        if not self.veri and not kart.tek and self.kucuk != "cevap":
            self.acik = True  # ibarede kelimelerin anlamı hemen görünsün; kullanıcı kapattıysa yeniden açılmaz
        self.veri, self.turkce = kart, kart.ozet
        self._ciz()

    def _ciz(self):
        """Eldeki sonucu, açık ya da kapalı hâline göre yerleştirir."""
        var, kucuk = bool(self.turkce or self.veri), self.kucuk == "cevap" and not self.acik
        self.bekle.set_visible(not var)
        self.cumle.set_visible(var and not self.veri)
        self.kart.set_visible(bool(self.veri))
        if self.veri:
            c = self.kart.get_first_child()
            if c:
                self.kart.remove(c)
            self.kart_arac = self._araclar()
            y, _ = kart_yap(self.veri, self.boy, "acik" if self.acik else self.kucuk, self.kart_arac)
            y.set_hexpand(True)
            self.kart.append(y)
        else:
            self.ceviri.set_selectable(not kucuk)
            ok = self.cumle_arac[1]
            ok.set_visible(not kucuk and bool(self.arapca_metin))
            ok.set_icon_name("pan-up-symbolic" if self.acik else "pan-down-symbolic")
            ok.set_tooltip_text(None if self.acik else "Arapça metin (anlamı için kelimeye tıkla)")
        # tek kelimede Arapçası zaten kartta
        self.kaynak.set_visible(var and self.acik and bool(self.arapca_metin) and not (self.veri and self.veri.tek))
        for m, a in (("top", 3 if kucuk or not var else 6), ("bottom", 4 if kucuk or not var else 7)):
            getattr(self.kutu, f"set_margin_{m}")(a)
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

    def balonu_kaldir(self):
        if self.balon:
            self.balon.unparent()
            self.balon = None

    def balon_ac(self, kelime, kart):
        self.balonu_kaldir()
        ic = kart_yap(kart, self.boy * 0.95)[0] if kart else Gtk.Label(label="Bu kelime sözlükte yok.")
        for y in ("top", "bottom", "start", "end"):
            getattr(ic, f"set_margin_{y}")(4)
        # autohide klavyeyi kilitler: kart açıkken Süper de Mercek'in kısayolu da çalışmaz
        self.balon = Gtk.Popover(child=ic, position=Gtk.PositionType.TOP, autohide=False)
        self.balon.set_parent(self.arapca)
        d = Gdk.Rectangle()
        d.x, d.y, d.width, d.height = int(self.tik_yeri[0]), int(self.tik_yeri[1]) - 12, 1, 24
        self.balon.set_pointing_to(d)
        self.balon.popup()

    def hata(self, metin):
        self.turkce, self.veri = "", None
        self.bekle.get_first_child().set_visible(False)
        self.durum.set_label(metin)
        self._ciz()

    def _boy(self):
        """Pencereyi içeriği kadar yapar, çok uzarsa kaydırma çubuğu çıkar."""
        en = self.kutu.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
        boy = self.kutu.measure(Gtk.Orientation.VERTICAL, en)[1]
        # Kaydırma çubuğu yalnız gerekince: boşta bile en az 50 piksel yer istiyor
        self.zemin.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC if boy > self.en_cok else Gtk.PolicyType.EXTERNAL)
        if boy > self.en_cok:
            en, boy = en + 8, self.en_cok
        self.boyut = en, boy
        self.set_default_size(en, boy)
        if self.get_mapped():
            if not self.denetim:
                self.denetim = GLib.timeout_add(60, self._boy_denetle, 8)
            if self.yer:
                self._tasi(en, boy)

    def _boy_denetle(self, kalan):
        """GTK, önceki boy değişimi bitmeden gelen isteği bazen yutuyor; pencere küçük kalmasın."""
        self.denetim = 0
        if self.get_mapped() and (self.get_width(), self.get_height()) != self.boyut:
            en, boy = self.boyut
            self.set_default_size(en, boy + 1)
            self.set_default_size(en, boy)
            if kalan:
                self.denetim = GLib.timeout_add(60, self._boy_denetle, kalan - 1)
        return False

    # --- yer ---
    def goster(self, kutu=None, monitor=None):
        """Pencereyi seçimin altına, sığmazsa üstüne koyar."""
        Gtk.Widget.realize(self)
        y = self.get_surface()
        y.set_user_time(GdkX11.x11_get_server_time(y))
        self.yer = None
        if kutu:
            x, ust, w, h = kutu
            alt_bosluk = monitor.y + monitor.height - (ust + h) - 2 * BOSLUK
            ust_bosluk = ust - monitor.y - 2 * BOSLUK - 32  # GNOME'un üst çubuğu
            yukari = alt_bosluk < EN_AZ_YER and alt_bosluk < ust_bosluk
            # sağ kenarı seçiminkiyle aynı hizada; üstteyse alt kenarı sabit kalır, yukarı doğru büyür
            self.yer = (x + w, ust - BOSLUK if yukari else ust + h + BOSLUK, yukari, monitor)
            self.en_cok = min(EN_COK_BOY, max(120, ust_bosluk if yukari else alt_bosluk))
        self.acilis, self.konan = GLib.get_monotonic_time(), None
        self.present()
        self._boy()
        GLib.timeout_add(60, lambda: self._boy() and False)

    def _tasi(self, en, boy):
        """Pencereyi yerine koyar. Kullanıcı elle taşıdıysa bir daha dokunmaz."""
        xid, simdi = self.get_surface().get_xid(), GLib.get_monotonic_time()
        sag, y, yukari, m = self.yer
        sol = max(min(sag, m.x + m.width - BOSLUK) - en, m.x + BOSLUK)
        hedef = (sol, y - (boy if yukari else 0))
        if simdi - self.acilis > YERLESME:
            if self.konan and max(abs(a - b) for a, b in zip(ekran.yeri(xid), self.konan)) > 3:
                self.yer = None
                return
            if hedef == self.hedef:
                return
        golge_x, golge_y = self.get_surface_transform()  # pencerenin gölge payı
        o = self.get_scale_factor()
        self.hedef = hedef
        self.konan = (round((hedef[0] - golge_x) * o), round((hedef[1] - golge_y) * o))
        ekran.tasi(xid, *self.konan)
