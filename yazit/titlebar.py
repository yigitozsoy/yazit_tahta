"""Üst çubuk (kamug ile aynı düzen): solda logo + yazıt + •••, ortada not başlığı, sağda işlemler ve pencere düğmeleri."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QLineEdit, QToolButton

from .i18n import t
from .theme import theme, tinted_logo, current_name
from .widgets import IconButton


class NoteTitle(QLineEdit):
    """Not başlığı: yazı kadar geniş, kilitli. Tek tıkla sürükleyince pencere taşınır (yanlışlıkla düzenlenmez);
    çift tık ya da F2 ile adı değiştirilir."""
    MIN_W, MAX_W = 90, 300

    def __init__(self, parent):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.textChanged.connect(self._fit)
        self._fit()

    def natural_width(self):
        fm = self.fontMetrics()
        txt = self.text() or self.placeholderText()
        return max(self.MIN_W, min(self.MAX_W, fm.horizontalAdvance(txt) + 36))

    def _fit(self, *_):
        self.setFixedWidth(min(self.natural_width(), getattr(self, "limit", 10 ** 6)))

    def setPlaceholderText(self, text):
        super().setPlaceholderText(text)
        self._fit()

    def editing(self):
        return not self.isReadOnly()

    def begin_edit(self):
        self.setReadOnly(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self.setMaximumWidth(self.MAX_W)
        self.setMinimumWidth(self.MAX_W)   # düzenlerken uzun ad yazılabilsin
        self.setFocus()
        self.selectAll()

    def end_edit(self):
        self.setReadOnly(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.deselect()
        self.setCursorPosition(0)
        self._fit()

    def mousePressEvent(self, e):
        if not self.editing():
            if e.button() == Qt.MouseButton.LeftButton and not self.window().isFullScreen():
                h = self.window().windowHandle()
                if h:
                    h.startSystemMove()
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if not self.editing() and e.button() == Qt.MouseButton.LeftButton:
            self.begin_edit()
            return
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.editing():
            self.setText(self._orig if hasattr(self, "_orig") else self.text())
            self.clearFocus()
            return
        super().keyPressEvent(e)

    def focusInEvent(self, e):
        self._orig = self.text()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if self.editing():
            self.end_edit()


class TitleBar(QWidget):
    prefs_clicked = pyqtSignal()
    new_note = pyqtSignal()
    research = pyqtSignal()
    capture = pyqtSignal()
    annotate = pyqtSignal()
    record = pyqtSignal()
    theme_clicked = pyqtSignal()
    pin_clicked = pyqtSignal()
    panel_clicked = pyqtSignal()
    inspector_clicked = pyqtSignal()
    title_edited = pyqtSignal(str)
    minimize = pyqtSignal()
    maximize = pyqtSignal()
    close = pyqtSignal()

    HEIGHT = 56

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(self.HEIGHT)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 0, 0)
        lay.setSpacing(4)

        self.mac = False
        self.fluent = True
        from .macui import TrafficLights
        self.lights = TrafficLights(self)
        self.lights.close.connect(self.close.emit)
        self.lights.minimize.connect(self.minimize.emit)
        self.lights.maximize.connect(self.maximize.emit)
        self.lights.hide()
        brand = QWidget(self)
        self.brand = brand
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(8, 0, 4, 0)
        bl.setSpacing(5)
        self.logo = QLabel()
        theme.bind(self.logo, lambda l: l.setPixmap(tinted_logo(20, l.devicePixelRatioF())))
        bl.addWidget(self.logo)
        self.wordmark = QLabel(t("app_name"))
        self.wordmark.setObjectName("Wordmark")
        bl.addWidget(self.wordmark)
        self.btn_prefs = IconButton("more_horiz", t("preferences"), 36, 24)
        self.btn_prefs.clicked.connect(self.prefs_clicked.emit)
        self.prefs_box = QWidget(self)
        box = QHBoxLayout(self.prefs_box)
        box.setContentsMargins(0, 6, 0, 0)  # "yazıt" küçük harflerinin görsel ortasıyla hizalı
        box.addWidget(self.btn_prefs)
        # Mac görünümünde başlığın ortasına araçlar gelir (macui.ToolStrip, MainWindow koyar)
        self.tool_slot = QWidget(self)
        self.tool_slot.setObjectName("MacToolSlot")
        sl = QHBoxLayout(self.tool_slot)
        sl.setContentsMargins(0, 0, 0, 0)
        self.tool_slot.hide()
        self.title = NoteTitle(self)
        self.title.setObjectName("NoteTitle")
        self.title.setFixedHeight(32)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setToolTip(t("rename_tip"))
        self.title.editingFinished.connect(self._title_done)
        self.title.returnPressed.connect(lambda: self.title.clearFocus())

        self.btn_research = IconButton("research", t("rs_mode_tip"), 40, 22, checkable=True)
        self.btn_research.clicked.connect(self.research.emit)
        self.btn_new = IconButton("note_add", t("new_note") + " (Ctrl+N)", 40, 22)
        self.btn_new.clicked.connect(self.new_note.emit)
        self.btn_cap = IconButton("capture", t("capture_tip"), 40, 22)
        self.btn_cap.clicked.connect(self.capture.emit)
        self.btn_cap.hide()
        self.btn_rec = IconButton("videocam", t("record_tip"), 40, 22)
        self.btn_rec.clicked.connect(self.record.emit)
        self.btn_rec.hide()
        self.btn_ann = IconButton("screen_draw", t("annotate_tip"), 40, 22)
        self.btn_ann.clicked.connect(self.annotate.emit)
        self.btn_ann.hide()
        self.btn_theme = IconButton("moon", t("theme_tip"), 40, 22)
        self.btn_theme.clicked.connect(self.theme_clicked.emit)
        self.btn_theme.hide()
        self.btn_pin = IconButton("pin_outline", t("pin_tip"), 40, 21, checkable=True)
        self.btn_pin.clicked.connect(self.pin_clicked.emit)
        self.btn_panel = IconButton("queue", t("toggle_panel"), 40, 22, checkable=True)
        self.btn_panel.clicked.connect(self.panel_clicked.emit)
        self.btn_insp = IconButton("side_right", t("ins_toggle"), 40, 22, checkable=True)
        self.btn_insp.clicked.connect(self.inspector_clicked.emit)
        self.btn_insp.hide()
        self.btn_min = self._win_btn("win_min", "WinBtn", self.minimize)
        self.btn_max = self._win_btn("win_max", "WinBtn", self.maximize)
        self.btn_close = self._win_btn("close", "WinClose", self.close)
        self._arrange()
        self.update_theme_icon()
        theme.changed.connect(lambda _: self.update_theme_icon())

    def actions(self):
        return [self.btn_research, self.btn_new, self.btn_pin]

    def set_mac(self, on):
        self.set_style("mac" if on else "fluent")

    def set_style(self, style):
        """Arayüz stili: fluent (Windows 11, sağda – □ ×) | mac (solda trafik ışıkları)."""
        mac = style == "mac"
        if mac == self.mac and getattr(self, "_styled", False):
            return
        self._styled = True
        self.mac = mac
        self.fluent = True
        self._arrange()

    def fit_actions(self):
        research = self.btn_research.isChecked()
        self.title.limit = 10 ** 6
        self.title._fit()
        self.btn_new.setVisible(not research)

    def resizeEvent(self, e):
        super().resizeEvent(e)

    def _arrange(self):
        lay = self.layout()
        while lay.count():
            lay.takeAt(0)
        mac = self.mac
        self.tool_slot.hide()
        self.btn_insp.hide()
        self.lights.setVisible(mac)
        self.brand.setVisible(True)
        for w in (self.btn_min, self.btn_max, self.btn_close):
            w.setVisible(not mac)
        h = 48
        for b in (self.btn_min, self.btn_max, self.btn_close):
            b.setFixedSize(46, h)
        for b in self.actions() + [self.btn_panel]:
            b.setFixedSize(36, 32)
            b._icon_size = 17 if b is self.btn_pin else 18
            b.set_icon_name(b._ticon[0])
        from .macui import restyle
        for b in self.actions() + [self.btn_panel, self.btn_prefs]:
            restyle(b, "IconBtn")
        self.btn_panel.set_icon_name("queue")
        self.btn_prefs.setFixedSize(36, 32)
        self.btn_prefs._icon_size = 18
        self.btn_prefs.set_icon_name(self.btn_prefs._ticon[0])
        self.prefs_box.layout().setContentsMargins(0, 0, 0, 0)
        self.setFixedHeight(h)
        self.title.setFixedHeight(30)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setContentsMargins(12, 0, 10 if mac else 0, 0)
        lay.setSpacing(2)
        if mac:
            lay.addWidget(self.lights)
            lay.addSpacing(8)
        lay.addWidget(self.brand)
        lay.addWidget(self.prefs_box)
        lay.addStretch(1)
        lay.addWidget(self.title, 0)
        lay.addStretch(1)
        for b in self.actions() + [self.btn_panel]:
            lay.addWidget(b)
        if not mac:
            lay.addSpacing(6)
            for b in (self.btn_min, self.btn_max, self.btn_close):
                lay.addWidget(b, 0, Qt.AlignmentFlag.AlignVCenter)
        self.fit_actions()

    def _title_done(self):
        if self.title.editing() or self.title.hasFocus():
            self.title_edited.emit(self.title.text())

    def set_title(self, text, placeholder):
        if not self.title.hasFocus():
            self.title.setText(text)
        self.title.setPlaceholderText(placeholder)

    def set_hotkey_tips(self, cap, ann, rec=""):
        self.btn_cap.setToolTip(t("capture_tip") + (f" ({cap})" if cap else ""))
        self.btn_rec.setToolTip(t("record_tip") + (f" ({rec})" if rec else ""))
        self.btn_ann.setToolTip(t("annotate_tip") + (f" ({ann})" if ann else ""))

    def is_drag_area(self, widget):
        return (widget is self or widget is None or widget is self.wordmark or widget is self.logo
                or widget is self.tool_slot or widget is self.prefs_box
                or (widget is not None and widget.objectName() == "MacToolStrip"))

    def _win_btn(self, icon_name, obj, sig):
        b = QToolButton(self)
        b.setObjectName(obj)
        b.setFixedSize(46, 34)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        theme.icon(b, icon_name, "text", 16)
        b.clicked.connect(sig.emit)
        return b

    def update_theme_icon(self):
        dark = current_name() == "dark"
        self.btn_theme.set_icon_name("sun" if dark else "moon")
        self.btn_theme.setToolTip(t("light_mode") if dark else t("dark_mode"))

    def set_pinned(self, on):
        self.btn_pin.setChecked(on)
        self.btn_pin.set_icon_name("pin" if on else "pin_outline")
        self.btn_pin.setToolTip(t("unpin_tip") if on else t("pin_tip"))

    def set_maximized(self, on):
        theme.icon(self.btn_max, "win_restore" if on else "win_max", "text", 16)

    def changeEvent(self, e):
        if e.type() == e.Type.ActivationChange and self.mac:
            self.lights.update()
        super().changeEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and not self.window().isFullScreen():
            h = self.window().windowHandle()
            if h:
                h.startSystemMove()
                return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.maximize.emit()
            return
        super().mouseDoubleClickEvent(e)
