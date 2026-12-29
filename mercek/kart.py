"""Kelime ve ibare kartı: bakan kişinin aradığı sırayla — anlam, okunuş, kök, çekim, Türkçedeki akrabalar."""

import re

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango

ARAPCA = "Noto Naskh Arabic, Amiri, serif"  # stil.css ile aynı


def _e(metin, boy, *sinif, ar=False, bicimli=False, **k):
    """Yazı etiketi. Kelime ortasından bölmez, tire koymaz."""
    e = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD, selectable=True, focusable=False, xalign=1 if ar else 0, **k)
    (e.set_markup if bicimli else e.set_text)(metin)
    o = Pango.AttrList()
    o.insert(Pango.attr_size_new(int(boy * Pango.SCALE)))
    o.insert(Pango.attr_insert_hyphens_new(False))
    e.set_attributes(o)
    for s in (*sinif, *(("mercek-arapca",) if ar else ())):
        e.add_css_class(s)
    return e


def _kacir(t):
    return GLib.markup_escape_text(t)


def _soluk(t):
    return f'<span alpha="58%" size="88%">{_kacir(t)}</span>'


def _ar(t, oran=125):
    """Türkçe satırın içinde Arapça parça; yönü satırı karıştırmasın diye yalıtılır."""
    return f'\u2068<span font_family="{ARAPCA}" size="{oran}%">{_kacir(t).replace(' ', chr(0xA0))}</span>\u2069'


def _anlam(a):
    """Anlam, varsa küçük işaretiyle (fıkıh, nahiv, eski, bugün…)."""
    metin, isaret = a
    return _kacir(metin) + (f"\u00a0{_soluk(isaret)}" if isaret else "")


def _bilgi(*ikili):
    """'Tekili أسلوب   Kökü س ل ب' — boşlar atlanır, sığmazsa aradan bölünür."""
    return "\u2003 ".join(f"{_soluk(ad)}\u00a0\u00a0{deger}" for ad, deger in ikili if deger)


def _madde(m, akraba, boy):
    """Tek kelimenin asıl maddesi."""
    k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    anlamlar = m.anlamlar
    ust = Gtk.Box(spacing=16)
    ust.append(_e(_anlam(anlamlar[0]), boy * 1.35, "mercek-asil", bicimli=True, hexpand=True, valign=Gtk.Align.CENTER))
    okunus = _e(m.okunus or m.yazi, boy * 1.9, ar=True, valign=Gtk.Align.CENTER)
    okunus.set_wrap(False)
    ust.append(okunus)
    k.append(ust)
    if anlamlar[1:]:
        k.append(_e("; ".join(map(_anlam, anlamlar[1:6])), boy, bicimli=True))

    kok = _ar(" ".join(m.kok)) if m.kok else ""
    if m.cekim in ("çoğul", "ikil"):
        bicim = ("İkil, tekili" if m.cekim == "ikil" else "Tekili", _ar(m.yazi))
    else:
        bicim = ("Çekimi" if m.tur == "fiil" else "Çoğulu", _ar(m.bicimler) if m.bicimler else "")
    ekler = "  ·  ".join(f"{_ar(h)} {_kacir(a)}" for h, a in m.ekler if h not in "وف")  # "ve" herkesçe bilinir
    cekim = _kacir(m.cekim) if m.cekim not in ("çoğul", "ikil") else ""
    gorunen = set(re.findall(r"\w+", " ".join(a for a, _ in anlamlar[:6]).lower()))
    akraba = [x for x in akraba if x.lower() not in gorunen][:4]  # anlamda zaten yazan yeniden yazılmaz
    satirlar = [s for s in (_bilgi(("Kökü", kok), bicim), _bilgi(("Ekleri", ekler), ("Kişi", cekim)),
                            _bilgi(("Türkçede", _kacir(", ".join(akraba))))) if s]
    if satirlar:
        k.append(_e("\n".join("\u200e" + s for s in satirlar), boy * 0.93, bicimli=True, margin_top=8))
    return k


def _kisa_satir(m, boy, okunus):
    """Başka okunuş ya da ibaredeki kelime: Arapçası ve iki anlamı."""
    s = Gtk.Box(spacing=12)
    s.append(_e("; ".join(map(_anlam, m.anlamlar[:2])), boy * 0.93, bicimli=True, hexpand=True, valign=Gtk.Align.CENTER))
    a = _e(okunus, boy * 1.3, ar=True, valign=Gtk.Align.CENTER)
    a.set_wrap(False)
    s.append(a)
    return s


def kart_yap(kart, boy) -> Gtk.Widget:
    k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    if kart.anlam or not kart.tek:  # kalıp ya da ibare
        ust = kart.anlam.split(" ; ") if kart.anlam else [kart.ceviri]
        k.append(_e(ust[0], boy * 1.25, "mercek-asil"))
        if ust[1:]:
            k.append(_e("; ".join(ust[1:]), boy))
        if kart.maddeler and len(kart.maddeler) > (1 if kart.anlam else 0):
            k.append(Gtk.Separator(margin_top=8, margin_bottom=2))
            for m in kart.maddeler:
                k.append(_kisa_satir(m, boy, m.okunus or m.yazi))
        return k
    k.append(_madde(kart.maddeler[0], kart.akraba, boy))
    if len(kart.maddeler) > 1:
        k.append(Gtk.Separator(margin_top=8, margin_bottom=2))
        k.append(_e("Şöyle de okunabilir", boy * 0.82, "dim-label"))
        for m in kart.maddeler[1:]:
            k.append(_kisa_satir(m, boy, m.okunus or m.yazi))
    return k
