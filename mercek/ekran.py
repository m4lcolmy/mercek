"""X11 işleri: ekranın görüntüsü, pencerelerin yeri, seçim örtüsü ve klavyenin tutulması."""

import ctypes
import ctypes.util

import mss
import numpy as np
from gi.repository import GLib

_x = ctypes.CDLL(ctypes.util.find_library("X11"))
_P, _UL, _I, _UI = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_uint
for _ad, _sonuc, _gir in (
    ("XOpenDisplay", _P, [ctypes.c_char_p]),
    ("XDefaultRootWindow", _UL, [_P]),
    ("XConnectionNumber", _I, [_P]),
    ("XSync", _I, [_P, _I]),
    ("XPending", _I, [_P]),
    ("XNextEvent", _I, [_P, _P]),
    ("XSelectInput", _I, [_P, _UL, ctypes.c_long]),
    ("XInternAtom", _UL, [_P, ctypes.c_char_p, _I]),
    ("XFree", _I, [_P]),
    ("XMoveWindow", _I, [_P, _UL, _I, _I]),
    ("XMoveResizeWindow", _I, [_P, _UL, _I, _I, _UI, _UI]),
    ("XRaiseWindow", _I, [_P, _UL]),
    ("XChangeWindowAttributes", _I, [_P, _UL, _UL, _P]),
    ("XTranslateCoordinates", _I, [_P, _UL, _UL, _I, _I, _P, _P, _P]),
    ("XChangeProperty", _I, [_P, _UL, _UL, _UL, _I, _I, _P, _I]),
    ("XDeleteProperty", _I, [_P, _UL, _UL]),
    ("XGetWindowProperty", _I, [_P, _UL, _UL, ctypes.c_long, ctypes.c_long, _I, _UL, _P, _P, _P, _P, _P]),
    ("XGrabKeyboard", _I, [_P, _UL, _I, _I, _I, _UL]),
    ("XUngrabKeyboard", _I, [_P, _UL]),
    ("XLookupKeysym", _UL, [_P, _I]),
):
    getattr(_x, _ad).restype, getattr(_x, _ad).argtypes = _sonuc, _gir

TUS_BASILDI, OZELLIK_DEGISTI = 2, 28  # KeyPress, PropertyNotify
OZELLIK_MASKESI, ORTU_BAYRAGI = 1 << 22, 1 << 9  # PropertyChangeMask, CWOverrideRedirect


class _Nitelik(ctypes.Structure):  # XSetWindowAttributes
    _fields_ = [("bp", _UL), ("bpx", _UL), ("kp", _UL), ("kpx", _UL), ("bg", _I), ("wg", _I), ("bs", _I), ("bpl", _UL), ("bpi", _UL),
                ("su", _I), ("em", ctypes.c_long), ("dnp", ctypes.c_long), ("override_redirect", _I), ("cm", _UL), ("cu", _UL)]


class _TusOlayi(ctypes.Structure):  # XEvent'in baş kısmı; XPropertyEvent'te 'pencere'den sonra atom gelir
    _fields_ = [("tur", _I), ("serial", _UL), ("send", _I), ("ekran", _P), ("pencere", _UL), ("atom", _UL)]


_ekran = _tus = _aktif = None


def _baglan():
    global _ekran
    if _ekran is None:
        d = _x.XOpenDisplay(None)
        if not d:
            raise RuntimeError("Mercek şimdilik yalnız X11 oturumunda çalışıyor.")
        _ekran = _P(d)
        GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, _x.XConnectionNumber(_ekran), GLib.IOCondition.IN, lambda *_: _oku() or True)
    return _ekran


def _esitle():
    _x.XSync(_ekran, 0)
    if _x.XPending(_ekran):  # XSync olayları kuyruğa almış olabilir; o zaman bağlantı "okunur" görünmez
        GLib.idle_add(_oku)


def _oku():
    olay = ctypes.create_string_buffer(256)
    while _x.XPending(_ekran):
        _x.XNextEvent(_ekran, olay)
        o = ctypes.cast(olay, ctypes.POINTER(_TusOlayi)).contents
        if o.tur == TUS_BASILDI and _tus:
            _tus(_x.XLookupKeysym(olay, 0))
        elif o.tur == OZELLIK_DEGISTI and _aktif and o.atom == _atom("_NET_ACTIVE_WINDOW"):
            _aktif(aktif())
    return False


def _atom(ad):
    return _x.XInternAtom(_baglan(), ad.encode(), 0)


def aktif() -> int:
    """Öndeki pencerenin kimliği; yoksa (ör. genel görünüm) 0."""
    d, tur, bicim, n, kalan, veri = _baglan(), _UL(), _I(), _UL(), _UL(), _P()
    _x.XGetWindowProperty(d, _x.XDefaultRootWindow(d), _atom("_NET_ACTIVE_WINDOW"), 0, 1, 0, 0, *map(ctypes.byref, (tur, bicim, n, kalan, veri)))
    if not veri:
        return 0
    w = ctypes.cast(veri, ctypes.POINTER(_UL))[0] if n.value else 0
    _x.XFree(veri)
    return w


def aktifi_dinle(f):
    """Öne başka pencere geçince f(kimlik) çağrılır."""
    global _aktif
    d, _aktif = _baglan(), f
    _x.XSelectInput(d, _x.XDefaultRootWindow(d), OZELLIK_MASKESI)
    _esitle()


def klavyeyi_tut(f) -> bool:
    """Bütün tuşlar (Süper, Alt+Tab da) yalnız f(tuş)'a gelir. Klavye o an başkasındaysa False.

    Mercek çökerse bağlantı kapanır, klavye kendiliğinden serbest kalır."""
    global _tus
    d = _baglan()
    if _x.XGrabKeyboard(d, _x.XDefaultRootWindow(d), 0, 1, 1, 0):
        return False
    _tus = f
    _esitle()
    return True


def klavyeyi_birak():
    global _tus
    _tus = None
    if _ekran:
        _x.XUngrabKeyboard(_ekran, 0)
        _esitle()


def ortu_yap(xid: int):
    """Pencere yöneticisi bu pencereye karışmaz: canlandırma, odak, genel görünüm yok. Gösterilmeden çağrılır."""
    a = _Nitelik(override_redirect=1)
    _x.XChangeWindowAttributes(_baglan(), xid, ORTU_BAYRAGI, ctypes.byref(a))
    _esitle()


def yerlestir(xid: int, x: int, y: int, w: int, h: int):
    d = _baglan()
    _x.XMoveResizeWindow(d, xid, x, y, w, h)
    _x.XRaiseWindow(d, xid)
    _esitle()


def saydam(xid: int, acik: bool):
    """Pencereyi kapatmadan görünmez yapar: yeri, sırası ve odağı bozulmaz."""
    d, ad = _baglan(), _atom("_NET_WM_WINDOW_OPACITY")
    if acik:
        _x.XChangeProperty(d, xid, ad, 6, 32, 0, ctypes.byref(_UL(0)), 1)  # 6: CARDINAL
    else:
        _x.XDeleteProperty(d, xid, ad)
    _esitle()


def yeri(xid: int) -> tuple[int, int]:
    d, x, y, c = _baglan(), _I(), _I(), _UL()
    _x.XTranslateCoordinates(d, xid, _x.XDefaultRootWindow(d), 0, 0, ctypes.byref(x), ctypes.byref(y), ctypes.byref(c))
    return x.value, y.value


def yakala() -> np.ndarray:
    """Bütün monitörlerin görüntüsü (BGRA)."""
    with mss.mss() as s:
        r = s.grab(s.monitors[0])
        g = np.frombuffer(r.raw, np.uint8).reshape(r.height, r.width, 4).copy()
    g[..., 3] = 255
    return g


def tasi(xid: int, x: int, y: int):
    d = _baglan()
    _x.XMoveWindow(d, xid, x, y)
    _esitle()
