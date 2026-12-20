"""Ekran alıntısı: ekran dondurulur, alan sürükleyerek seçilir.
Bırakınca panoya kopyalanır (varsayılan) ve altında küçük bir çubuk çıkar: yazıt'a ekle / iğnele / kopyala / kaydet / video.
mode="record" ile aynı seçim ekranı video kaydı alanı seçmek için kullanılır."""
import os
from datetime import datetime

from PyQt6.QtCore import Qt, QObject, pyqtSignal, QRect, QPoint, QPointF, QTimer, QRectF, QSize
from PyQt6.QtGui import QPainter, QColor, QPen, QGuiApplication, QCursor, QPainterPath, QFont, QIcon, QPixmap
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QLabel

from . import icons
from .config import prefs, snapshot_dir, asset
from .i18n import t

BAR_QSS = """
QWidget#CapBar, QWidget#CapTopBar { background: transparent; }
QPushButton { background: transparent; color: #f3f3f3; border: 1px solid transparent; border-radius: 4px;
              padding: 0px; min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px;
              font-size: 12px; font-weight: 400; }
QPushButton:hover { background: rgba(255,255,255,0.09); }
QPushButton:pressed { background: rgba(255,255,255,0.04); }
QPushButton#CapMain { background: #f3f3f3; color: #1b1b1b; font-weight: 600; border: none; }
QPushButton#CapMain:hover { background: #dcdcdc; }
QPushButton#CapMain:pressed { background: #c8c8c8; }
QPushButton#CapMainText { background: #f3f3f3; color: #1b1b1b; font-weight: 600; border: none;
                          min-width: 0px; max-width: 220px; padding: 0px 12px; }
QPushButton#CapMainText:hover { background: #dcdcdc; }
QLabel { color: #a8a8a8; font-size: 12px; padding: 0 6px; }
QLabel#CapHint { color: #f3f3f3; font-size: 12px; padding: 0 8px; }
QWidget#CapSep { background: rgba(255,255,255,0.10); }
"""


def _logo_icon(color_hex="#1b1b1b", size=16):
    pm = QPixmap(asset("logo.png"))
    if pm.isNull():
        return icons.icon("edit", color_hex, size)
    pm = pm.scaledToHeight(size * 2, Qt.TransformationMode.SmoothTransformation)
    out = QPixmap(pm.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, pm)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(out.rect(), QColor(color_hex))
    p.end()
    out.setDevicePixelRatio(2.0)
    return QIcon(out)


def _cap_sep(parent):
    s = QWidget(parent)
    s.setObjectName("CapSep")
    s.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    s.setFixedSize(1, 18)
    return s


class _FloatingBar(QWidget):
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path.addRoundedRect(r, 8.0, 8.0)
        p.fillPath(path, QColor(38, 38, 38, 245))
        p.setPen(QPen(QColor(255, 255, 255, 24), 1))
        p.drawPath(path)


class TopBar(_FloatingBar):
    """Seçim başlamadan üstte görünen çubuk: ipucu + doğrudan Ekrana çiz + kapat."""

    def __init__(self, overlay):
        super().__init__(overlay)
        self.setObjectName("CapTopBar")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(BAR_QSS)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(2)
        lbl = QLabel(t("rec_hint") if overlay.ctrl.mode == "record" else t("cap_hint"))
        lbl.setObjectName("CapHint")
        lay.addWidget(lbl)
        if overlay.ctrl.mode != "record":
            lay.addSpacing(2)
            lay.addWidget(_cap_sep(self))
            lay.addSpacing(2)
            ba = QPushButton(icons.icon("screen_draw", "#f3f3f3", 16), "")
            ba.setIconSize(QSize(16, 16))
            ba.setToolTip(t("annotate_tip"))
            ba.clicked.connect(overlay.annotate)
            lay.addWidget(ba)
        bc = QPushButton(icons.icon("close", "#f3f3f3", 16), "")
        bc.setIconSize(QSize(16, 16))
        bc.setToolTip(t("close") + " (Esc)")
        bc.clicked.connect(overlay.ctrl.cancel)
        lay.addWidget(bc)
        for w in self.findChildren(QPushButton):
            w.setCursor(Qt.CursorShape.PointingHandCursor)
            w.setFocusPolicy(Qt.FocusPolicy.NoFocus)


class CapBar(_FloatingBar):
    def __init__(self, overlay):
        super().__init__(overlay)
        self.setObjectName("CapBar")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(BAR_QSS)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 5, 6, 5)
        lay.setSpacing(2)
        self.info = QLabel("")
        lay.addWidget(self.info)
        if overlay.ctrl.mode == "record":
            b = QPushButton(icons.icon("videocam", "#1b1b1b", 16), " " + t("rec_start"))
            b.setObjectName("CapMainText")
            b.setIconSize(QSize(16, 16))
            b.setToolTip(t("rec_start_tip"))
            b.clicked.connect(overlay.record)
            lay.addWidget(b)
        else:
            b = QPushButton(_logo_icon("#1b1b1b", 16), "")
            b.setObjectName("CapMain")
            b.setIconSize(QSize(16, 16))
            b.setToolTip(t("cap_to_yazit") + " — " + t("cap_to_yazit_tip"))
            b.clicked.connect(overlay.send)
            lay.addWidget(b)
            lay.addSpacing(3)
            lay.addWidget(_cap_sep(self))
            lay.addSpacing(3)
            for ic, fn, tip in (
                ("pin", overlay.pin, t("pin") + " — " + t("pin_snip_tip")),
                ("text", overlay.ocr, t("ocr") + " — " + t("ocr_tip")),
                ("copy", overlay.copy, t("copy") + " (Ctrl+C)"),
                ("save", overlay.save, t("save") + " (Ctrl+S)"),
                ("videocam", overlay.record, t("rec_video") + " — " + t("rec_video_tip")),
                ("screen_draw", overlay.annotate, t("annotate_tip")),
            ):
                bb = QPushButton(icons.icon(ic, "#f3f3f3", 16), "")
                bb.setIconSize(QSize(16, 16))
                bb.setToolTip(tip)
                bb.clicked.connect(fn)
                lay.addWidget(bb)
        lay.addSpacing(3)
        lay.addWidget(_cap_sep(self))
        lay.addSpacing(3)
        bc = QPushButton(icons.icon("close", "#f3f3f3", 16), "")
        bc.setIconSize(QSize(16, 16))
        bc.setToolTip(t("close") + " (Esc)")
        bc.clicked.connect(overlay.ctrl.cancel)
        lay.addWidget(bc)
        for w in self.findChildren(QPushButton):
            w.setCursor(Qt.CursorShape.PointingHandCursor)
            w.setFocusPolicy(Qt.FocusPolicy.NoFocus)


class CaptureOverlay(QWidget):
    def __init__(self, ctrl, screen, pixmap):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.ctrl = ctrl
        self.scr = screen
        self.pix = pixmap
        self.dpr = pixmap.width() / max(1, screen.geometry().width())
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.sel = QRect()
        self._start = None
        self._clip = None         # (seçim, pano sayacı): en son panoya konan
        self._mouse = QPoint(-1, -1)
        self.bar = CapBar(self)
        self.bar.hide()
        self.topbar = TopBar(self)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self._place_topbar()

    def _place_topbar(self):
        self.topbar.adjustSize()
        x = (self.width() - self.topbar.width()) // 2
        self.topbar.move(max(8, x), 22)
        self.topbar.setVisible(self.sel.isNull())
        if self.topbar.isVisible():
            self.topbar.raise_()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_topbar()

    # --- çizim
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap(self.rect(), self.pix)
        dim = QColor(0, 0, 0, 120)
        if self.sel.isNull():
            p.fillRect(self.rect(), dim)
            if self._mouse.x() >= 0:
                pen = QPen(QColor(255, 255, 255, 90), 1, Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.drawLine(0, self._mouse.y(), self.width(), self._mouse.y())
                p.drawLine(self._mouse.x(), 0, self._mouse.x(), self.height())
            return
        s = self.sel
        path = QPainterPath()
        path.addRect(QRectF(self.rect()))
        inner = QPainterPath()
        inner.addRect(QRectF(s))
        p.fillPath(path.subtracted(inner), dim)
        p.setPen(QPen(QColor("#ffffff"), 1.5))
        p.drawRect(QRectF(s).adjusted(0.5, 0.5, -0.5, -0.5))
        # köşe tutamaçları
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor(0, 0, 0, 140), 1))
        for c in (s.topLeft(), s.topRight(), s.bottomLeft(), s.bottomRight()):
            p.drawEllipse(QPointF(c), 4.0, 4.0)
        txt = f"{round(s.width() * self.dpr)} × {round(s.height() * self.dpr)}"
        f = QFont("Segoe UI Variable Text")
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(txt) + 14
        y = s.top() - 28 if s.top() > 32 else s.top() + 6
        r = QRectF(s.left(), y, tw, 22)
        p.setBrush(QColor(38, 38, 38, 240))
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.drawRoundedRect(r, 4, 4)
        p.setPen(QColor("#f3f3f3"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, txt)

    # --- fare
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.ctrl.clear_others(self)
            self._start = e.position().toPoint()
            self.sel = QRect(self._start, self._start)
            self.bar.hide()
            self.topbar.hide()
            self.update()
        elif e.button() == Qt.MouseButton.RightButton:
            if not self.sel.isNull():
                self.sel = QRect()
                self.bar.hide()
                self._place_topbar()
                self.update()
            else:
                self.ctrl.cancel()

    def mouseMoveEvent(self, e):
        self._mouse = e.position().toPoint()
        if self._start is not None:
            a, b = self._start, self._mouse
            self.sel = QRect(min(a.x(), b.x()), min(a.y(), b.y()), abs(b.x() - a.x()),
                             abs(b.y() - a.y())).intersected(self.rect())
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self._start is None:
            return
        self._start = None
        if self.sel.width() < 5 or self.sel.height() < 5:
            self.sel = QRect(self.rect())  # tek tık: tüm ekran
        self.update()
        self._selected()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and not self.sel.isNull() and self.sel.contains(
                e.position().toPoint()):
            self.record() if self.ctrl.mode == "record" else self.send()

    def keyPressEvent(self, e):
        k = e.key()
        ctrl = e.modifiers() & Qt.KeyboardModifier.ControlModifier
        if k == Qt.Key.Key_Escape:
            self.ctrl.cancel()
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.sel.isNull():
                self.sel = QRect(self.rect())
            self.record() if self.ctrl.mode == "record" else self.send()
        elif ctrl and e.modifiers() & Qt.KeyboardModifier.ShiftModifier and k == Qt.Key.Key_C                 and not self.sel.isNull() and self.ctrl.mode != "record":
            self.ocr()
        elif ctrl and k == Qt.Key.Key_C and not self.sel.isNull():
            self.copy()
        elif ctrl and k == Qt.Key.Key_S and not self.sel.isNull():
            self.save()
        elif ((ctrl and k == Qt.Key.Key_T) or k == Qt.Key.Key_F3) and not self.sel.isNull()                 and self.ctrl.mode != "record":
            self.pin()

    # --- sonuç
    def cropped(self):
        s = self.sel
        r = QRect(round(s.x() * self.dpr), round(s.y() * self.dpr), round(s.width() * self.dpr),
                  round(s.height() * self.dpr))
        pm = self.pix.copy(r)
        pm.setDevicePixelRatio(self.dpr)
        return pm

    def _selected(self):
        self.topbar.hide()
        if self.ctrl.mode == "record":
            from .recorder import summary, rec_config
            self.bar.info.setText(summary(rec_config()))
            self.bar.info.setToolTip(t("rec_mic_tip"))
        else:
            auto = bool(prefs.get("capture_autocopy", True))
            if auto:
                self._to_clipboard()
            self.bar.info.setText("✓ " + t("copied") if auto else "")
            self.bar.info.setVisible(auto)
        self.bar.adjustSize()
        bw, bh = self.bar.width(), self.bar.height()
        s = self.sel
        x = min(max(8, s.right() - bw), self.width() - bw - 8)
        y = s.bottom() + 10
        if y + bh > self.height() - 8:
            y = s.top() - bh - 10
            if y < 8:
                y = s.bottom() - bh - 10
        self.bar.move(int(x), int(y))
        self.bar.show()
        self.bar.raise_()

    @staticmethod
    def _plain(pm):
        q = pm.copy()
        q.setDevicePixelRatio(1.0)
        return q

    def send(self):
        if self.sel.isNull():
            return
        pm = self.cropped()
        self.ctrl.finish("send", pm)

    def record(self):
        if self.sel.isNull():
            return
        self.ctrl.finish("record", (self.scr, QRect(self.sel), self.dpr))

    def pin(self):
        if self.sel.isNull():
            return
        self.ctrl.finish("pin", (self.cropped(), self.mapToGlobal(self.sel.topLeft())))

    def ocr(self):
        if self.sel.isNull():
            return
        self.ctrl.finish("ocr", self._plain(self.cropped()))

    def annotate(self):
        self.ctrl.finish("annotate", None)

    def _to_clipboard(self):
        """Bu seçim zaten panodaysa (bırakınca kopyalandı, sonra Ctrl+C) yeniden kopyalamaz."""
        from . import clipimg
        if self._clip == (QRect(self.sel), clipimg.sequence()) and clipimg.sequence():
            return
        clipimg.set_image(self._plain(self.cropped()))
        self._clip = (QRect(self.sel), clipimg.sequence())

    def copy(self):
        self._to_clipboard()
        self.ctrl.finish("copy", None)

    def save(self):
        pm = self._plain(self.cropped())
        path = os.path.join(snapshot_dir(), "yazit " + datetime.now().strftime("%Y-%m-%d %H.%M.%S") + ".png")
        pm.save(path, "PNG")
        self.ctrl.finish("save", path)


class CaptureController(QObject):
    to_yazit = pyqtSignal(object)      # QPixmap (devicePixelRatio ayarlı)
    saved = pyqtSignal(str)
    copied = pyqtSignal()
    record = pyqtSignal(object)        # (ekran, mantıksal seçim, dpr)
    pinned = pyqtSignal(object)        # (QPixmap, genel konum)
    ocr_req = pyqtSignal(object)       # QPixmap: yazısı okunacak
    annotate_req = pyqtSignal()        # ekrana çiz katmanını aç
    finished = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.overlays = []
        self.mode = "snip"   # snip | record

    def active(self):
        return bool(self.overlays)

    def start(self, delay=0, mode="snip"):
        if self.overlays:
            return
        self.mode = mode
        QTimer.singleShot(delay, self._grab)

    def _grab(self):
        if self.overlays:
            return
        under = QGuiApplication.screenAt(QCursor.pos())
        for scr in QGuiApplication.screens():
            pm = scr.grabWindow(0)
            if pm.isNull():
                continue
            ov = CaptureOverlay(self, scr, pm)
            self.overlays.append(ov)
            ov.show()
            ov.raise_()
        for ov in self.overlays:
            if ov.scr is under:
                ov.activateWindow()
                ov.setFocus()
        if self.overlays and under is None:
            self.overlays[0].activateWindow()

    def clear_others(self, keep):
        for ov in self.overlays:
            if ov is not keep and not ov.sel.isNull():
                ov.sel = QRect()
                ov.bar.hide()
                ov.update()

    def _close_all(self):
        ovs, self.overlays = self.overlays, []
        for ov in ovs:
            ov.close()

    def cancel(self):
        self._close_all()
        self.finished.emit()

    def finish(self, what, data):
        self._close_all()
        if what == "send":
            self.to_yazit.emit(data)
        elif what == "save":
            self.saved.emit(data)
        elif what == "copy":
            self.copied.emit()
        elif what == "record":
            self.record.emit(data)
        elif what == "pin":
            self.pinned.emit(data)
        elif what == "ocr":
            self.ocr_req.emit(data)
        elif what == "annotate":
            self.annotate_req.emit()
        self.finished.emit()
