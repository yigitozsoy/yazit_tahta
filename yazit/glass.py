"""Hafif "liquid glass" yüzeyi: tahtanın üstünde yüzen çubuklar (araç, seçim, rötuş, formül, yakınlaştırma).
Arkadaki çizim bulanık görünür, üstünde temanın rengi, ince bir parlama ve ışık alan kenar vardır.
Ekrana çiz katmanında arka plan (masaüstü) okunamaz: orada bulanıklık yok, yüzey neredeyse opak kalır."""
from PyQt6.QtCore import Qt, QPoint, QRect, QRectF, QSize
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from .theme import qcolor, is_dark

TINT = 0.74        # tema renginin payı: arkada beyaz görüntü varken de simgeler okunsun
DOWN = 4           # arka plan 1/4 boyutta çizilir, 1/16'ya küçültülüp büyütülerek bulanıklaşır
PAD = 24           # kenardaki bulanıklık dışarıdaki çizimi de görsün


def _backdrop(w, board):
    """Çubuğun arkasındaki çizimin bulanık küçük resmi (w'den PAD kadar geniş); arkada bir şey yoksa None."""
    sc = board.scene()
    if sc is None:
        return None
    vp = board.viewport()
    r = QRect(vp.mapFromGlobal(w.mapToGlobal(QPoint(0, 0))), w.rect().size()).adjusted(-PAD, -PAD, PAD, PAD)
    src = board.mapToScene(r).boundingRect()
    if not sc.items(src):
        return None
    size = QSize(max(1, r.width() // DOWN), max(1, r.height() // DOWN))
    img = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(qcolor("bg"))
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    sc.render(p, QRectF(img.rect()), src, Qt.AspectRatioMode.IgnoreAspectRatio)
    p.end()
    smooth, ign = Qt.TransformationMode.SmoothTransformation, Qt.AspectRatioMode.IgnoreAspectRatio
    tiny = img.scaled(max(1, size.width() // 4), max(1, size.height() // 4), ign, smooth)
    return tiny.scaled(size, ign, smooth)


def paint_glass(w, e, board, radius):
    """w'nin paintEvent'inden çağrılır. board: arkasındaki tahta (None = bulanıklık yok)."""
    p = QPainter(w)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    r = QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    rad = min(radius, r.width() / 2, r.height() / 2)
    path = QPainterPath()
    path.addRoundedRect(r, rad, rad)
    tint = qcolor("dock")
    if board is not None and not board.transparent:
        img = _backdrop(w, board)
        if img != getattr(w, "_glass", None):
            w._glass = img
            if e.rect() != w.rect():      # arkası değişti ama yalnızca bir parça boyanıyor: bulanıklık bütün yenilensin
                w.update()
        p.fillPath(path, qcolor("bg"))
        if img is not None:
            p.save()
            p.setClipPath(path)
            p.drawImage(QRectF(w.rect()).adjusted(-PAD, -PAD, PAD, PAD), img)
            p.restore()
        tint.setAlphaF(TINT)
    p.fillPath(path, tint)

    dark = is_dark()
    sheen = QLinearGradient(r.topLeft(), r.bottomLeft())
    sheen.setColorAt(0.0, QColor(255, 255, 255, 20 if dark else 130))
    sheen.setColorAt(0.5, QColor(255, 255, 255, 0))
    p.fillPath(path, sheen)
    if not dark:                          # açık temada beyaz kenar tek başına görünmez
        p.setPen(QPen(QColor(0, 0, 0, 30), 1))
        p.drawPath(path)
    rim = QLinearGradient(r.topLeft(), r.bottomLeft())      # ışık üstten: üst kenar parlak, alt kenar hafif
    for at, a in ((0.0, 88), (0.45, 22), (1.0, 40)) if dark else ((0.0, 230), (0.45, 60), (1.0, 0)):
        rim.setColorAt(at, QColor(255, 255, 255, a))
    p.setPen(QPen(rim, 1))
    if dark:
        p.drawPath(path)
    else:
        inner = QPainterPath()
        inner.addRoundedRect(r.adjusted(1, 1, -1, -1), max(0, rad - 1), max(0, rad - 1))
        p.drawPath(inner)
    p.end()


class GlassBox(QWidget):
    """İçine düğme konan küçük cam kutu (yakınlaştırma)."""

    def __init__(self, board, radius, parent=None):
        super().__init__(parent)
        self.board, self.radius = board, radius

    def paintEvent(self, e):
        paint_glass(self, e, self.board, self.radius)
