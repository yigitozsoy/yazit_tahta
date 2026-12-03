"""Görseli panoya hem resim hem dosya olarak koyar.

Gezgin (masaüstü / klasör) panodaki resmi yapıştıramaz, yalnızca dosya yapıştırır. Bu yüzden görsel
%LOCALAPPDATA%\\yazit\\clip\\ altına PNG olarak yazılır ve panoya resim verisiyle birlikte o dosyanın
yolu da konur: Paint / Word / sohbet uygulamaları resmi, Gezgin dosyayı (kopyasını) alır.

Pano doğrudan Win32 ile doldurulur. Qt'nin QMimeData'sı (OLE) 20'den çok biçim ve dosyanın "file://" bağlantısını
da koyuyor (bazı uygulamalar resim yerine onu yapıştırıyor), verileri de ancak yapıştırılırken üretiyordu."""
import ctypes
import os
import struct
import threading
import time
from datetime import datetime

from PyQt6.QtCore import QBuffer, QMimeData, QUrl, Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication

from .config import DATA_DIR

CLIP_DIR = os.path.join(DATA_DIR, "clip")
KEEP_S = 2 * 24 * 3600        # iki günden eski pano dosyaları silinir

PNG_QUALITY = 80             # hızlı sıkıştırma (kayıpsız; varsayılanın yarı süresi)


def _cleanup():
    now = time.time()
    try:
        for n in os.listdir(CLIP_DIR):
            p = os.path.join(CLIP_DIR, n)
            try:
                if now - os.path.getmtime(p) > KEEP_S:
                    os.remove(p)
            except OSError:
                pass
    except OSError:
        pass


def _new_path(stem):
    os.makedirs(CLIP_DIR, exist_ok=True)
    base = f"{stem} {datetime.now().strftime('%Y-%m-%d %H.%M.%S')}"
    path = os.path.join(CLIP_DIR, base + ".png")
    k = 2
    while os.path.exists(path) or path in _pending:
        path = os.path.join(CLIP_DIR, f"{base} ({k}).png")
        k += 1
    return path


_pending = set()       # arka planda yazılmakta olan dosyalar


def _write(img, path):
    """Arka plan iş parçacığı: PNG'yi yazar (kopyalama beklemez), eski pano dosyalarını siler."""
    try:
        tmp = path + ".tmp"
        if img.save(tmp, "PNG", PNG_QUALITY):
            os.replace(tmp, path)
    except OSError:
        pass
    finally:
        _pending.discard(path)
    _cleanup()


def _to_image(img):
    if isinstance(img, QPixmap):
        img = img.toImage()
    img = QImage(img)
    img.setDevicePixelRatio(1.0)
    return img


# --- Win32 panosu
CF_DIB, CF_HDROP = 8, 15
_owner = None


def _dib(img):
    """CF_DIB baytları: 24 bit, alttan üste; saydam yerler beyaz."""
    if img.hasAlphaChannel():
        flat = QImage(img.size(), QImage.Format.Format_RGB32)
        flat.fill(Qt.GlobalColor.white)
        p = QPainter(flat)
        p.drawImage(0, 0, img)
        p.end()
        img = flat
    b = img.convertToFormat(QImage.Format.Format_BGR888).mirrored(False, True)
    n = b.sizeInBytes()
    head = struct.pack("<IiiHHIIiiII", 40, b.width(), b.height(), 1, 24, 0, n, 3780, 3780, 0, 0)
    return head + b.constBits().asstring(n)


def _hdrop(path):
    return struct.pack("<IiiII", 20, 0, 0, 0, 1) + (path + "\0\0").encode("utf-16-le")


def _png(img):
    buf = QBuffer()
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG", PNG_QUALITY)
    return bytes(buf.data())


def _set_native(formats):
    """[(biçim no ya da adı, baytlar)] → pano. Başka program panoyu tutuyorsa kısa süre dener."""
    global _owner
    from ctypes import wintypes as w
    u = ctypes.WinDLL("user32", use_last_error=True)
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    u.OpenClipboard.argtypes = [w.HWND]
    u.SetClipboardData.argtypes = [w.UINT, w.HANDLE]
    u.SetClipboardData.restype = w.HANDLE
    u.RegisterClipboardFormatW.argtypes = [w.LPCWSTR]
    u.RegisterClipboardFormatW.restype = w.UINT
    k.GlobalAlloc.argtypes = [w.UINT, ctypes.c_size_t]
    k.GlobalAlloc.restype = w.HGLOBAL
    for fn in (k.GlobalLock, k.GlobalUnlock, k.GlobalFree):
        fn.argtypes = [w.HGLOBAL]
    k.GlobalLock.restype = ctypes.c_void_p
    if _owner is None:
        # panonun sahibi bir pencere olmalı: görünmez ileti penceresi (QWidget.winId ilk seferde 160 ms sürüyor)
        u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 +             [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        u.CreateWindowExW.restype = w.HWND
        _owner = u.CreateWindowExW(0, "STATIC", "yazit-clip", 0, 0, 0, 0, 0, w.HWND(-3), None, None, None)
        if not _owner:
            _owner = None
            return False
    hwnd = _owner
    for _ in range(20):
        if u.OpenClipboard(hwnd):
            break
        time.sleep(0.01)
    else:
        return False
    ok = False
    try:
        if not u.EmptyClipboard():
            return False
        for fmt, data in formats:
            if isinstance(fmt, str):
                fmt = u.RegisterClipboardFormatW(fmt)
            h = k.GlobalAlloc(0x0002, len(data))      # GMEM_MOVEABLE
            ptr = k.GlobalLock(h) if h else None
            if not ptr:
                continue
            ctypes.memmove(ptr, data, len(data))
            k.GlobalUnlock(h)
            if u.SetClipboardData(fmt, h):
                ok = True
            else:
                k.GlobalFree(h)
    finally:
        u.CloseClipboard()
    return ok


def sequence():
    """Pano değişim sayacı: kopyaladığımız hâlâ panoda mı?"""
    try:
        return ctypes.windll.user32.GetClipboardSequenceNumber()
    except (AttributeError, OSError):
        return 0


def set_image(img, stem="yazıt alıntı", extra=None):
    """Görseli panoya koyar; extra = {mime: baytlar} (tahtanın kendi öğeleri)."""
    img = _to_image(img)
    if img.isNull():
        return
    extra = extra or {}
    try:
        path = _new_path(stem)
        _pending.add(path)
    except OSError:
        path = None
    done = False
    if QGuiApplication.platformName() == "windows":
        fm = [(CF_DIB, _dib(img))]
        if img.hasAlphaChannel():
            fm.insert(0, ("PNG", _png(img)))
        if path:
            fm.append((CF_HDROP, _hdrop(path)))
            fm.append(("Preferred DropEffect", struct.pack("<I", 1)))     # kopyala
        for name, data in extra.items():
            fm.append((name, bytes(data) + b" " * (-len(data) % 16)))     # GlobalSize yuvarlanırsa JSON bozulmasın
        done = _set_native(fm)
    if not done:
        md = QMimeData()
        md.setImageData(img)
        for name, data in extra.items():
            md.setData(name, data)
        if path:
            md.setUrls([QUrl.fromLocalFile(path)])
        QApplication.clipboard().setMimeData(md)
    if path:
        threading.Thread(target=_write, args=(QImage(img), path), name="yazit-clip").start()
