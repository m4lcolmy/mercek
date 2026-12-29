"""X11 işleri: ekranın görüntüsü ve pencerelerin yeri."""

import ctypes
import ctypes.util

import mss
import numpy as np

_x = ctypes.CDLL(ctypes.util.find_library("X11"))
_x.XOpenDisplay.restype = ctypes.c_void_p
_x.XMoveWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
_x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
_ekran = None


def _baglan():
    global _ekran
    if _ekran is None:
        _ekran = ctypes.c_void_p(_x.XOpenDisplay(None))
        if not _ekran:
            raise RuntimeError("Mercek şimdilik yalnız X11 oturumunda çalışıyor.")
    return _ekran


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
    _x.XSync(d, 0)
