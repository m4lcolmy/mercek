"""Menüden açılınca gelen pencere: ayarlar ve geçmiş."""

import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from . import ceviri, kisayol
from .ayar import UYGULAMA

BELLEK = [(5, "5 dakika"), (15, "15 dakika"), (60, "1 saat"), (0, "Hep açık kalsın")]
MODEL_NOTU = {"Hy-MT3 1.8B": "Önerilen · 2,2 GB bellek", "Hy-MT2 1.8B": "2,2 GB bellek",
              "NLLB-200 1.3B": "Daha hızlı, daha hatalı · 1,6 GB bellek", "NLLB-200 600M": "En hızlı, en hatalı · 0,9 GB bellek"}
GORUNUM = [("kart", "Küçük kart", "Anlam ve Arapçası; gerisi oka tıklayınca"), ("cevap", "Yalnız cevap", "En küçüğü; gerisi pencereye tıklayınca")]
OTOMATIK = GLib.get_user_config_dir() + f"/autostart/{UYGULAMA}.desktop"


def zaman(t):
    d, b = time.localtime(t), time.localtime()
    if d[:3] == b[:3]:
        return time.strftime("Bugün %H:%M", d)
    return time.strftime("%d.%m.%Y %H:%M", d)


class Ana(Adw.ApplicationWindow):
    def __init__(self, app, ayar, gecmis):
        super().__init__(application=app, title="Mercek", default_width=620, default_height=640)
        self.app, self.ayar, self.gecmis = app, ayar, gecmis
        self.yigin = Adw.ViewStack()
        self.yigin.add_titled_with_icon(self._ayarlar(), "ayarlar", "Ayarlar", "emblem-system-symbolic")
        self.gecmis_yer = Adw.Bin()
        self.yigin.add_titled_with_icon(self.gecmis_yer, "gecmis", "Geçmiş", "document-open-recent-symbolic")
        bas = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=self.yigin, policy=Adw.ViewSwitcherPolicy.WIDE))
        sec = Gtk.Button(label="Alan seç", action_name="app.sec")
        sec.add_css_class("suggested-action")
        bas.pack_start(sec)
        menu = Gio.Menu()
        menu.append("Mercek'i tamamen kapat", "app.kapat")
        bas.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menü"))
        g = Adw.ToolbarView(content=self.yigin)
        g.add_top_bar(bas)
        self.bildirim = Adw.ToastOverlay(child=g)
        self.set_content(self.bildirim)
        self.yenile()

    # --- ayarlar ---
    def _ayarlar(self):
        s = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(title="Kullanım")
        self.tus = Gtk.ShortcutLabel(accelerator=self.ayar["kisayol"], valign=Gtk.Align.CENTER)
        r = Adw.ActionRow(title="Kısayol", subtitle="Basınca alan seçimi açılır", activatable=True)
        r.add_suffix(self.tus)
        r.connect("activated", lambda *_: self._tus_sor())
        g.add(r)
        r = Adw.ComboRow(title="Çeviri penceresi", model=Gtk.StringList.new([ad for _, ad, _ in GORUNUM]))
        r.set_selected(next((i for i, g_ in enumerate(GORUNUM) if g_[0] == self.ayar["gorunum"]), 0))
        r.set_subtitle(GORUNUM[r.get_selected()][2])

        def gorunum(r, _):
            self.ayar.koy("gorunum", GORUNUM[r.get_selected()][0])
            r.set_subtitle(GORUNUM[r.get_selected()][2])
        r.connect("notify::selected", gorunum)
        g.add(r)
        r = Adw.SpinRow.new_with_range(9, 32, 1)
        r.set_title("Çeviri yazı boyu")
        r.set_value(self.ayar["yazi"])
        r.connect("notify::value", lambda r, _: self.ayar.koy("yazi", int(r.get_value())))
        g.add(r)
        s.add(g)

        g = Adw.PreferencesGroup(title="Çeviri modeli", description="Hepsi bu bilgisayarda, internetsiz çalışır.")
        adlar = ceviri.kurulu() or [self.ayar["model"]]
        r = Adw.ComboRow(title="Model", model=Gtk.StringList.new(adlar))
        if self.ayar["model"] in adlar:
            r.set_selected(adlar.index(self.ayar["model"]))
        r.set_subtitle(MODEL_NOTU.get(adlar[r.get_selected()], ""))

        def model(r, _):
            self.ayar.koy("model", adlar[r.get_selected()])
            r.set_subtitle(MODEL_NOTU.get(self.ayar["model"], ""))
        r.connect("notify::selected", model)
        g.add(r)
        r = Adw.ComboRow(title="Bellekte kalma süresi", subtitle="Kullanılmayınca modeller bellekten çıkar",
                         model=Gtk.StringList.new([a for _, a in BELLEK]))
        r.set_selected(next((i for i, (d, _) in enumerate(BELLEK) if d == self.ayar["bellek_dk"]), 1))
        r.connect("notify::selected", lambda r, _: self.ayar.koy("bellek_dk", BELLEK[r.get_selected()][0]))
        g.add(r)
        s.add(g)

        g = Adw.PreferencesGroup(title="Diğer")
        r = Adw.SwitchRow(title="Oturum açılınca hazır beklesin", subtitle="Modeller ilk kullanımda yüklenir",
                          active=GLib.file_test(OTOMATIK, GLib.FileTest.EXISTS))
        r.connect("notify::active", lambda r, _: otomatik(r.get_active()))
        g.add(r)
        r = Adw.SwitchRow(title="Geçmişe kaydet", subtitle="Yalnız bu bilgisayarda durur", active=self.ayar["gecmis"])
        r.connect("notify::active", lambda r, _: self.ayar.koy("gecmis", r.get_active()))
        g.add(r)
        s.add(g)
        return s

    def _tus_sor(self):
        d = Adw.AlertDialog(heading="Yeni kısayol", body="İstediğin tuşlara birlikte bas.\nVazgeçmek için Esc.")
        d.add_response("vazgec", "Vazgeç")
        yuzey = self.get_surface()
        yuzey.inhibit_system_shortcuts(None)
        d.connect("closed", lambda *_: yuzey.restore_system_shortcuts())
        t = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)

        def basildi(_c, tus, _kod, durum):
            durum &= Gtk.accelerator_get_default_mod_mask()
            if tus == Gdk.KEY_Escape and not durum:
                return False
            tus = Gdk.keyval_to_lower(tus)
            if not Gtk.accelerator_valid(tus, durum) or not durum & ~Gdk.ModifierType.SHIFT_MASK and not Gdk.KEY_F1 <= tus <= Gdk.KEY_F35:
                return True  # yalnız Shift/Ctrl… basılı ya da tek harf: beklemeye devam
            self._tus_koy(Gtk.accelerator_name(tus, durum))
            d.close()
            return True
        t.connect("key-pressed", basildi)
        d.add_controller(t)
        d.present(self)

    def _tus_koy(self, tus):
        if (c := kisayol.cakisan(tus)):
            self.bildirim.add_toast(Adw.Toast(title=f"Bu kısayol başka bir işte kullanılıyor: {GLib.markup_escape_text(c)}"))
            return
        kisayol.kur(tus)
        self.ayar.koy("kisayol", tus)
        self.tus.set_accelerator(tus)

    # --- geçmiş ---
    def yenile(self):
        kayitlar = self.gecmis.oku()[::-1]
        if not kayitlar:
            self.gecmis_yer.set_child(Adw.StatusPage(icon_name="document-open-recent-symbolic", title="Henüz çeviri yok",
                                                     description="Yaptığın çeviriler burada durur."))
            return
        s = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(title=f"{len(kayitlar)} çeviri")
        d = Gtk.Button(label="Hepsini sil", valign=Gtk.Align.CENTER)
        d.add_css_class("flat")
        d.connect("clicked", lambda *_: self._temizle_sor())
        g.set_header_suffix(d)
        for k in kayitlar[:300]:
            r = Adw.ActionRow(title=k["turkce"].replace("\n", " "), subtitle=zaman(k["zaman"]), use_markup=False, title_lines=2, activatable=True)
            a = Gtk.Label(label=k["arapca"].replace("\n", " "), ellipsize=Pango.EllipsizeMode.END, max_width_chars=22, xalign=1)
            a.add_css_class("mercek-arapca")
            r.add_suffix(a)
            x = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Sil")
            x.add_css_class("flat")
            x.connect("clicked", lambda _b, z=k["zaman"]: (self.gecmis.sil(z), self.yenile()))
            r.add_suffix(x)
            r.connect("activated", lambda _r, k=k: self.app.eskiyi_goster(k))
            g.add(r)
        s.add(g)
        self.gecmis_yer.set_child(s)

    def _temizle_sor(self):
        d = Adw.AlertDialog(heading="Geçmiş silinsin mi?", body="Bütün çeviriler silinir. Geri alınamaz.")
        d.add_response("vazgec", "Vazgeç")
        d.add_response("sil", "Hepsini sil")
        d.set_response_appearance("sil", Adw.ResponseAppearance.DESTRUCTIVE)
        d.connect("response", lambda _d, y: y == "sil" and (self.gecmis.temizle(), self.yenile()))
        d.present(self)


def otomatik(acik: bool):
    """Oturum açılınca arka planda başlama dosyasını koyar ya da kaldırır."""
    from pathlib import Path

    yol = Path(OTOMATIK)
    if not acik:
        yol.unlink(missing_ok=True)
        return
    yol.parent.mkdir(parents=True, exist_ok=True)
    from .ayar import KOK
    yol.write_text(f"[Desktop Entry]\nType=Application\nName=Mercek\nExec=\"{KOK}/mercek.sh\" --gapplication-service\n"
                   f"Icon={UYGULAMA}\nNoDisplay=true\nX-GNOME-Autostart-enabled=true\n", encoding="utf-8")
