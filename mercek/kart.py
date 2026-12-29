"""Kelime ve ibare kartı: bakan kişinin aradığı sırayla — anlam, okunuş, kök, çekim, Türkçedeki akrabalar.

Üç hâli var: "cevap" (yalnız Türkçesi), "kapali" (anlam ve harekeli yazılış), "acik" (hepsi)."""

import re

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk, Pango

GENIS = 40  # harf; kart bundan geniş olmaz, yazı alta geçer
ARAPCA = "Noto Naskh Arabic, Amiri, serif"  # stil.css ile aynı


def _e(metin, boy, *sinif, ar=False, bicimli=False, **k):
    """Yazı etiketi. Kelime ortasından bölmez, tire koymaz."""
    e = Gtk.Label(wrap=True, wrap_mode=Pango.WrapMode.WORD, focusable=False, xalign=1 if ar else 0,
                  **{"selectable": True, "max_width_chars": GENIS, **k})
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


def _bas(anlam, boy, okunus="", araclar=()):
    """Kartın ilk satırı: anlam solda, harekeli yazılış sağda. araclar: (kopyala düğmesi, ok)."""
    u = Gtk.Box(spacing=6)
    u.append(_e(anlam, boy * 1.15, "mercek-asil", bicimli=True, hexpand=True, valign=Gtk.Align.CENTER, max_width_chars=28))
    for d in araclar[:1]:
        u.append(d)
    if okunus:
        o = _e(okunus, boy * 1.45, ar=True, valign=Gtk.Align.CENTER)
        o.set_wrap(False)
        u.append(o)
    for d in araclar[1:]:
        u.append(d)
    return u


def _ayrinti(m, akraba, boy):
    """Kök, çekim, ekler, akrabalar: her biri varsa."""
    kok = _ar(" ".join(m.kok)) if m.kok else ""
    if m.cekim in ("çoğul", "ikil"):
        bicim = ("İkil, tekili" if m.cekim == "ikil" else "Tekili", _ar(m.yazi))
    else:
        bicim = ("Çekimi" if m.tur == "fiil" else "Çoğulu", _ar(m.bicimler) if m.bicimler else "")
    ekler = "  ·  ".join(f"{_ar(h)} {_kacir(a)}" for h, a in m.ekler if h not in "وف")  # "ve" herkesçe bilinir
    cekim = _kacir(m.cekim) if m.cekim not in ("çoğul", "ikil") else ""
    gorunen = set(re.findall(r"\w+", " ".join(a for a, _ in m.anlamlar[:6]).lower()))
    akraba = [x for x in akraba if x.lower() not in gorunen][:4]  # anlamda zaten yazan yeniden yazılmaz
    satirlar = [s for s in (_bilgi(("Kökü", kok), bicim), _bilgi(("Ekleri", ekler), ("Kişi", cekim)),
                            _bilgi(("Türkçede", _kacir(", ".join(akraba))))) if s]
    return _e("\n".join("\u200e" + s for s in satirlar), boy * 0.93, bicimli=True, margin_top=3) if satirlar else None


def _kisa_satir(m, boy, okunus):
    """Başka okunuş ya da ibaredeki kelime: Arapçası ve iki anlamı."""
    s = Gtk.Box(spacing=10)
    s.append(_e("; ".join(map(_anlam, m.anlamlar[:2])), boy * 0.93, bicimli=True, hexpand=True, valign=Gtk.Align.CENTER, max_width_chars=30))
    a = _e(okunus, boy * 1.2, ar=True, valign=Gtk.Align.CENTER)
    a.set_wrap(False)
    s.append(a)
    return s


def _cizgi():
    return Gtk.Separator(margin_top=4, margin_bottom=2)


def kart_yap(kart, boy, hal="acik", araclar=()) -> tuple[Gtk.Widget, bool]:
    """(kart, açınca gösterilecek başka bilgi var mı). Ok, yalnız açılacak bir şey varsa görünür."""
    k = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    tek = kart.tek and not kart.anlam
    m = kart.maddeler[0] if kart.maddeler else None
    if tek:
        bas, *baska = map(_anlam, m.anlamlar[:6])
        okunus, alt = m.okunus or m.yazi, _ayrinti(m, kart.akraba, boy)
        satirlar = kart.maddeler[1:]
    else:  # kalıp ya da ibare
        bas, *baska = map(_kacir, kart.anlam.split(" ; ") if kart.anlam else [kart.ceviri])
        okunus, alt = "", None
        satirlar = kart.maddeler if len(kart.maddeler) > (1 if kart.anlam else 0) else []
    fazlasi = bool(alt or satirlar or baska[2:] or not kart.tek)
    if hal == "cevap":
        yazi = f'<b>{bas}</b>' + (f'<span alpha="65%"> · {baska[0]}</span>' if baska else "")
        u = Gtk.Box(spacing=4)
        u.append(_e(yazi, boy, bicimli=True, selectable=False, hexpand=True, valign=Gtk.Align.CENTER))
        for d in araclar[:1]:
            u.append(d)
        k.append(u)
        return k, True
    if araclar:
        araclar[1].set_visible(fazlasi)
    k.append(_bas(bas, boy, okunus, araclar))
    if baska:
        k.append(_e("; ".join(baska if hal == "acik" else baska[:2]), boy * 0.95, bicimli=True))
    if hal == "acik":
        if alt:
            k.append(alt)
        if satirlar:
            k.append(_cizgi())
            if tek:
                k.append(_e("Şöyle de okunabilir", boy * 0.82, "dim-label"))
            for x in satirlar:
                k.append(_kisa_satir(x, boy, x.okunus or x.yazi))
    return k, fazlasi
