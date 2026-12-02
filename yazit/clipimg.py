"""Görseli panoya hem resim hem dosya olarak koyar.

Gezgin (masaüstü / klasör) panodaki resmi yapıştıramaz, yalnızca dosya yapıştırır. Bu yüzden görsel
%LOCALAPPDATA%\\yazit\\clip\\ altına PNG olarak yazılır ve panoya resim verisiyle birlikte o dosyanın
bağlantısı da konur: Paint / Word / sohbet uygulamaları resmi, Gezgin dosyayı (kopyasını) alır."""
import os
import time
from datetime import datetime

from PyQt6.QtCore import QMimeData, QUrl
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import QApplication

from .config import DATA_DIR

CLIP_DIR = os.path.join(DATA_DIR, "clip")
KEEP_S = 2 * 24 * 3600        # iki günden eski pano dosyaları silinir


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


def write_file(img, stem="yazıt alıntı"):
    """Görseli pano klasörüne PNG yazar; yolu döndürür (olmazsa None)."""
    try:
        os.makedirs(CLIP_DIR, exist_ok=True)
    except OSError:
        return None
    _cleanup()
    base = f"{stem} {datetime.now().strftime('%Y-%m-%d %H.%M.%S')}"
    path = os.path.join(CLIP_DIR, base + ".png")
    k = 2
    while os.path.exists(path):
        path = os.path.join(CLIP_DIR, f"{base} ({k}).png")
        k += 1
    return path if img.save(path, "PNG") else None


def mime_for(img, stem="yazıt alıntı", md=None):
    """Resim + dosya bağlantısı taşıyan QMimeData (md verilirse ona eklenir)."""
    if isinstance(img, QPixmap):
        img = img.toImage()
    img = QImage(img)
    img.setDevicePixelRatio(1.0)
    md = md or QMimeData()
    md.setImageData(img)
    path = write_file(img, stem)
    if path:
        md.setUrls([QUrl.fromLocalFile(path)])
    return md


def set_image(img, stem="yazıt alıntı"):
    QApplication.clipboard().setMimeData(mime_for(img, stem))
