"""Mac görünümü (prefs ui_style = "mac"): trafik ışıkları, başlık çubuğunda araçlar, seçili araca göre
ayar satırı, alt durum çubuğu ve bölmeli sekmeler. Windows görünümü (yüzen araç çubuğu, sağda – □ ×) bozulmaz:
MainWindow.apply_ui_style ikisi arasında yeniden başlatmadan geçer."""
from PyQt6.QtCore import Qt, QObject, QPointF, QRectF, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton, QButtonGroup, QSizePolicy

from .config import prefs
from .i18n import t
from .theme import is_dark
from .tools import state, SHAPES
from .widgets import IconButton

STYLES = ("fluent", "mac")


class _Bus(QObject):
    changed = pyqtSignal(str)


bus = _Bus()


def ui_style():
    v = prefs.get("ui_style", "fluent")
    return v if v in STYLES else "fluent"


def is_mac():
    return ui_style() == "mac"


def is_fluent():
    return True


def set_ui_style(v):
    if v in STYLES and v != ui_style():
        prefs.set("ui_style", v)
        bus.changed.emit(v)


def restyle(w, name):
    """Nesne adını değiştirip stil sayfasını yeniden uygular (QSS #ad seçicileri)."""
    w.setObjectName(name)
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()


# ---------------------------------------------------------------- trafik ışıkları
class TrafficLights(QWidget):
    """Kapat / küçült / büyüt: macOS'taki gibi üç renkli daire; üstüne gelince işaretleri görünür."""
    close = pyqtSignal()
    minimize = pyqtSignal()
    maximize = pyqtSignal()
    D, GAP = 12, 8
    COLORS = (("#ff5f57", "#e0443e"), ("#febc2e", "#dea123"), ("#28c840", "#1aab29"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(3 * self.D + 2 * self.GAP + 8, 28)
        self.setMouseTracking(True)
        self._hover = False
        self._down = -1
        self._tips = (t("close"), t("mac_minimize"), t("mac_zoom"))

    def _rect(self, i):
        y = (self.height() - self.D) / 2
        return QRectF(4 + i * (self.D + self.GAP), y, self.D, self.D)

    def _at(self, pos):
        for i in range(3):
            if self._rect(i).adjusted(-3, -6, 3, 6).contains(QPointF(pos)):
                return i
        return -1

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self._down = -1
        self.setToolTip("")
        self.update()

    def mouseMoveEvent(self, e):
        i = self._at(e.position())
        self.setToolTip(self._tips[i] if i >= 0 else "")

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._down = self._at(e.position())
            self.update()

    def mouseReleaseEvent(self, e):
        i = self._at(e.position())
        down, self._down = self._down, -1
        self.update()
        if e.button() == Qt.MouseButton.LeftButton and i >= 0 and i == down:
            (self.close, self.minimize, self.maximize)[i].emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        active = self.window().isActiveWindow() or self._hover
        for i, (fill, edge) in enumerate(self.COLORS):
            r = self._rect(i)
            if active:
                c = QColor(fill)
                if self._down == i:
                    c = c.darker(118)
                p.setBrush(c)
                p.setPen(QPen(QColor(edge), 0.8))
            else:                                    # pencere arka plandayken gri (macOS gibi)
                p.setBrush(QColor("#4a4a4a" if is_dark() else "#d6d6d6"))
                p.setPen(QPen(QColor("#5a5a5a" if is_dark() else "#c4c4c4"), 0.8))
            p.drawEllipse(r)
            if self._hover:
                p.setPen(QPen(QColor(0, 0, 0, 150), 1.3, cap=Qt.PenCapStyle.RoundCap))
                c = r.center()
                k = 2.6
                if i == 0:
                    p.drawLine(QPointF(c.x() - k, c.y() - k), QPointF(c.x() + k, c.y() + k))
                    p.drawLine(QPointF(c.x() - k, c.y() + k), QPointF(c.x() + k, c.y() - k))
                elif i == 1:
                    p.drawLine(QPointF(c.x() - 3.2, c.y()), QPointF(c.x() + 3.2, c.y()))
                else:
                    p.drawLine(QPointF(c.x() - 3, c.y()), QPointF(c.x() + 3, c.y()))
                    p.drawLine(QPointF(c.x(), c.y() - 3), QPointF(c.x(), c.y() + 3))


# ---------------------------------------------------------------- bölmeli seçici
class Segmented(QWidget):
    """macOS'taki bölmeli denetim: [ Notlar | Katmanlar ]. changed(anahtar)."""
    changed = pyqtSignal(str)

    def __init__(self, items, current=None, parent=None):
        super().__init__(parent)
        self.setObjectName("Segmented")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for key, label in items:
            b = QPushButton(label)
            b.setObjectName("SegBtn")
            b.setCheckable(True)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self.group.addButton(b)
            lay.addWidget(b, 1)
            self.buttons[key] = b
        self.set_current(current or items[0][0])

    def set_current(self, key):
        b = self.buttons.get(key)
        if b is not None:
            b.setChecked(True)

    def current(self):
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return None


# ---------------------------------------------------------------- seçili araca göre ayar satırı
_HINTS = {"select": "mh_select", "pen": "mh_pen", "hl": "mh_pen", "laser": "mh_laser", "eraser": "mh_eraser",
          "text": "mh_text", "picker": "mh_picker", "fill": "mh_fill"}


def tool_title(tool):
    return t("shapes") if tool in SHAPES and tool not in ("line", "arrow", "rect", "ellipse") else t("tool_" + tool)


class OptionsBar(QWidget):
    """Tuvalin üstünde ince satır: araç adı + ipucu, renkler, kalınlık, çizgi türü; sağda geri al / yinele."""
    HEIGHT = 38

    def __init__(self, toolbar, parent=None):
        super().__init__(parent)
        self.setObjectName("MacOptions")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(self.HEIGHT)
        g = toolbar.groups()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 10, 0)
        lay.setSpacing(2)
        self.title = QLabel()
        self.title.setObjectName("MacOptTitle")
        lay.addWidget(self.title)
        lay.addSpacing(8)
        self.colors = []
        for w in g["colors"]:
            toolbar.take(w)
            w.setFixedSize(26, 30)
            lay.addWidget(w)
            self.colors.append(w)
        self.sep1 = _vsep()
        lay.addWidget(self.sep1)
        self.width_slider, self.dash_btn = g["width"]
        for w in g["width"]:
            toolbar.take(w)
        self.width_slider.setFixedSize(104, 30)
        self.width_slider.set_vertical = lambda v: None     # Mac satırında hep yatay
        self.width_label = QLabel()
        self.width_label.setObjectName("MacOptMuted")
        self.width_label.setFixedWidth(44)
        lay.addWidget(self.width_slider)
        lay.addWidget(self.width_label)
        _small(self.dash_btn, 28, 18)
        restyle(self.dash_btn, "MacTool")
        lay.addWidget(self.dash_btn)
        lay.addSpacing(10)
        self.hint = QLabel()
        self.hint.setObjectName("MacOptMuted")
        self.hint.setMinimumWidth(0)       # dar pencerede yer açsın (kırpılır)
        self.hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lay.addWidget(self.hint, 1)
        for w in g["history"]:
            toolbar.take(w)
            _small(w, 28, 18)
            restyle(w, "MacTool")
            lay.addWidget(w)
        state.changed.connect(self.sync)
        self.sync()

    def sync(self):
        tool = state.tool
        self.title.setText(tool_title(tool))
        key = _HINTS.get(tool)
        self.hint.setText(t(key) if key else (t("shift_hint") if tool in SHAPES else ""))
        width_on = tool in ("pen", "hl", "eraser") or tool in SHAPES
        dash_on = tool in ("pen", "hl") or tool in SHAPES
        self.width_slider.setVisible(width_on)
        self.width_label.setVisible(width_on)
        v = state.eraser_size if tool == "eraser" else state.width
        self.width_label.setText(f"{v:g} px")
        self.dash_btn.setVisible(dash_on)
        colors_on = tool not in ("eraser", "laser")
        for w in self.colors:
            w.setVisible(colors_on)
        self.sep1.setVisible(colors_on and width_on)
        self.width_label.setVisible(width_on and self.width() >= 640)     # dar pencerede yer açsın

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.sync()


def _vsep():
    w = QWidget()
    w.setObjectName("MacVSep")
    w.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    w.setFixedSize(1, 18)
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(8, 0, 8, 0)
    lay.addWidget(w)
    return box


def _small(b, size, icon):
    b.setFixedSize(size, size)
    b._icon_size = icon
    if getattr(b, "_ticon", None):
        b.set_icon_name(b._ticon[0])


# ---------------------------------------------------------------- başlık çubuğundaki araçlar
class ToolStrip(QWidget):
    """Başlık çubuğunun ortasındaki araç grubu (hafif zeminli, yuvarlak köşeli)."""

    def __init__(self, toolbar, parent=None):
        super().__init__(parent)
        self.setObjectName("MacToolStrip")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(1)
        tools = toolbar.groups()["tools"]
        for i, b in enumerate(tools):
            toolbar.take(b)
            _small(b, 30, 18)
            restyle(b, "MacTool")
            lay.addWidget(b)
            if i in (4, 9):                  # çizim | ekle | renk araçları
                s = QWidget()
                s.setObjectName("MacVSep")
                s.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
                s.setFixedSize(1, 16)
                lay.addSpacing(3)
                lay.addWidget(s)
                lay.addSpacing(3)
        self.setMinimumWidth(self.sizeHint().width())


# ---------------------------------------------------------------- durum çubuğu
class StatusBar(QWidget):
    """Alt satır: yakınlaştırma, nesne / seçim sayısı, kayıt durumu."""
    HEIGHT = 26

    def __init__(self, win, parent=None):
        super().__init__(parent)
        self.win = win
        self.setObjectName("MacStatus")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(self.HEIGHT)
        board = win.board
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 12, 0)
        lay.setSpacing(2)
        self.b_out = IconButton("minus", t("zoom_out"), 22, 14, obj="MacTool")
        self.b_out.clicked.connect(lambda: board.zoom_by(1 / 1.2, under_mouse=False))
        self.zoom = QPushButton("100%")
        self.zoom.setObjectName("MacZoom")
        self.zoom.setCursor(Qt.CursorShape.PointingHandCursor)
        self.zoom.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.zoom.setToolTip(t("zoom_reset_tip"))
        self.zoom.clicked.connect(lambda: board.set_zoom(1.0))
        self.b_in = IconButton("plus", t("zoom_in"), 22, 14, obj="MacTool")
        self.b_in.clicked.connect(lambda: board.zoom_by(1.2, under_mouse=False))
        self.b_fit = IconButton("fit", t("fit_all") + " (Home)", 22, 14, obj="MacTool")
        self.b_fit.clicked.connect(board.fit_all)
        for w in (self.b_out, self.zoom, self.b_in, self.b_fit):
            lay.addWidget(w)
        lay.addSpacing(12)
        self.info = QLabel()
        self.info.setObjectName("MacStatusText")
        lay.addWidget(self.info)
        lay.addStretch(1)
        self.saved = QLabel()
        self.saved.setObjectName("MacStatusText")
        lay.addWidget(self.saved)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self.refresh)
        board.zoom_changed.connect(lambda z: self.zoom.setText(f"{round(z * 100)}%"))
        board.content_changed.connect(self._timer.start)
        board.selection_changed.connect(self._timer.start)
        win.store.list_changed.connect(self._timer.start)
        self._tick = QTimer(self)                    # "kaydedildi" yazısı: otomatik kayıt bitince güncellensin
        self._tick.setInterval(3000)
        self._tick.timeout.connect(self.refresh)
        self._tick.start()
        self.refresh()

    def refresh(self):
        if not self.isVisible():
            return
        board, page, store = self.win.board, self.win.page, self.win.store
        sc = board.scene()
        n = len([it for it in sc.content_items() if it.isVisible()]) if sc is not None else 0
        sel = len(board.selected())
        parts = [t("mac_items", n=n)] if n else [t("mac_empty")]
        if sel:
            parts.append(t("mac_selected", n=sel))
        if page is not None and page.folder:
            f = store.folder(page.folder)
            if f is not None:
                parts.insert(0, f["name"])
        self.info.setText("  ·  ".join(parts))
        if page is None or (not page.saved_once and page.is_empty()):
            self.saved.setText(t("mac_not_saved"))
        elif page.id in getattr(store, "_dirty", ()):
            self.saved.setText(t("mac_saving"))
        else:
            from .pages import fmt_date
            self.saved.setText(t("mac_saved", d=fmt_date(page.modified)))

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()
