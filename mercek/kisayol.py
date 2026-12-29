"""GNOME'un özel klavye kısayollarına Mercek'i ekler, değiştirir, kaldırır."""

import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk

from .ayar import UYGULAMA, VARSAYILAN

ANA = "org.gnome.settings-daemon.plugins.media-keys"
YOL = f"/{ANA.replace('.', '/')}/custom-keybindings/mercek/"
KOMUT = f"gapplication action {UYGULAMA} sec"


def _ayar(yol=YOL):
    return Gio.Settings.new_with_path(ANA + ".custom-keybinding", yol)


def _ayni(a: str, b: str) -> bool:
    x, y = Gtk.accelerator_parse(a), Gtk.accelerator_parse(b)
    return bool(x[0] and y[0]) and (x.accelerator_key, x.accelerator_mods) == (y.accelerator_key, y.accelerator_mods)


def cakisan(tus: str) -> str | None:
    """Bu tuşu kullanan başka bir kısayol varsa adı."""
    kaynak = Gio.SettingsSchemaSource.get_default()
    for sema in ("org.gnome.desktop.wm.keybindings", "org.gnome.shell.keybindings", "org.gnome.mutter.keybindings", ANA):
        s = kaynak.lookup(sema, True)
        if not s:
            continue
        a = Gio.Settings.new(sema)
        for k in s.list_keys():
            if k != "custom-keybindings" and s.get_key(k).get_value_type().dup_string() == "as" and any(_ayni(tus, x) for x in a.get_strv(k)):
                return k
    for yol in Gio.Settings.new(ANA).get_strv("custom-keybindings"):
        if yol != YOL and _ayni(tus, _ayar(yol).get_string("binding")):
            return _ayar(yol).get_string("name")
    return None


def kur(tus: str):
    a = _ayar()
    a.set_string("name", "Mercek: alan seç ve çevir")
    a.set_string("command", KOMUT)
    a.set_string("binding", tus)
    ana = Gio.Settings.new(ANA)
    liste = ana.get_strv("custom-keybindings")
    if YOL not in liste:
        ana.set_strv("custom-keybindings", liste + [YOL])
    Gio.Settings.sync()


def kaldir():
    ana = Gio.Settings.new(ANA)
    ana.set_strv("custom-keybindings", [y for y in ana.get_strv("custom-keybindings") if y != YOL])
    for k in ("name", "command", "binding"):
        _ayar().reset(k)
    Gio.Settings.sync()


if __name__ == "__main__":  # kurulum betikleri için: python -m mercek.kisayol kur|kaldir
    if sys.argv[1] == "kaldir":
        kaldir()
    else:
        from .ayar import Ayarlar

        tus = Ayarlar().get("kisayol", VARSAYILAN["kisayol"])
        if (c := cakisan(tus)):
            sys.exit(f"UYARI: {tus} zaten kullanılıyor ({c}). Mercek'in ayarlarından başka bir kısayol seç.")
        kur(tus)
