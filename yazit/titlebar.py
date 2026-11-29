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
        theme.bind(self.logo, lambda l: l.setPixmap(tinted_logo(24, l.devicePixelRatioF())))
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
        self.title.textChanged.connect(lambda _t: self.mac and self.fit_actions())
        self.title.returnPressed.connect(lambda: self.title.clearFocus())

        self.btn_research = IconButton("research", t("rs_mode_tip"), 40, 22, checkable=True)
        self.btn_research.clicked.connect(self.research.emit)
        self.btn_new = IconButton("note_add", t("new_note") + " (Ctrl+N)", 40, 22)
        self.btn_new.clicked.connect(self.new_note.emit)
        self.btn_cap = IconButton("capture", t("capture_tip"), 40, 22)
        self.btn_cap.clicked.connect(self.capture.emit)
        self.btn_rec = IconButton("videocam", t("record_tip"), 40, 22)
        self.btn_rec.clicked.connect(self.record.emit)
        self.btn_ann = IconButton("screen_draw", t("annotate_tip"), 40, 22)
        self.btn_ann.clicked.connect(self.annotate.emit)
        self.btn_theme = IconButton("moon", t("theme_tip"), 40, 22)
        self.btn_theme.clicked.connect(self.theme_clicked.emit)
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
        return [self.btn_research, self.btn_new, self.btn_cap, self.btn_rec, self.btn_ann, self.btn_theme,
                self.btn_pin]

    def set_mac(self, on):
        """Mac görünümü: solda trafik ışıkları + kenar çubuğu düğmesi + başlık, ortada araçlar, sağda işlemler."""
        on = bool(on)
        if on == self.mac:
            return
        self.mac = on
        self._arrange()

    # dar pencerede Mac başlığında önce bunlar gizlenir (soldaki önce); kısayolları / menüleri yine çalışır
    OPTIONAL = ("btn_theme", "btn_pin", "btn_ann", "btn_rec", "btn_new", "btn_cap")

    def fit_actions(self):
        """Mac başlığı: araçlar + işlemler sığmıyorsa not başlığı kısalır, az kullanılan işlem düğmeleri gizlenir."""
        opt = [getattr(self, n) for n in self.OPTIONAL]
        research = self.btn_research.isChecked()
        if not self.mac:
            self.title.limit = 10 ** 6
            self.title._fit()
            for b in opt:
                b.setVisible(not (b is self.btn_new and research))
            return
        m = self.layout().contentsMargins()
        fixed = [self.lights, self.btn_panel, self.tool_slot, self.prefs_box, self.btn_insp] + [
            b for b in self.actions() if b not in opt]
        need = m.left() + m.right() + 14 + 24          # aralıklar + iki esnek boşluğun en azı
        need += sum((w.sizeHint().width() if w is self.tool_slot else w.width()) + 2
                    for w in fixed if not w.isHidden())
        room = self.width() - need
        nat = self.title.natural_width()
        tw = max(90, min(nat, room - 120))       # başlığa önce yer (en az 90), sonra düğmeler
        room -= tw
        keep = []
        for b in reversed(opt):          # önce ekran alıntısı, yeni not, kayıt, ekrana çiz, iğnele, tema sığar
            if b is self.btn_new and research:
                continue
            if room >= b.width() + 2:
                room -= b.width() + 2
                keep.append(b)
        for b in opt:
            b.setVisible(b in keep)
        if room > 0 and tw < nat:
            tw = min(nat, tw + room)
        self.title.limit = tw
        self.title._fit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.mac:
            self.fit_actions()

    def _arrange(self):
        lay = self.layout()
        while lay.count():
            lay.takeAt(0)
        mac = self.mac
        for w in (self.lights, self.tool_slot, self.btn_insp):
            w.setVisible(mac)
        for w in (self.brand, self.btn_min, self.btn_max, self.btn_close):
            w.setVisible(not mac)
        size, ic = (32, 18) if mac else (40, 22)
        for b in self.actions() + [self.btn_panel, self.btn_insp]:
            b.setFixedSize(size, size)
            b._icon_size = ic if b is not self.btn_pin else ic - 1
            b.set_icon_name(b._ticon[0])
        from .macui import restyle
        for b in self.actions() + [self.btn_panel, self.btn_insp, self.btn_prefs]:
            restyle(b, "MacTool" if mac else "IconBtn")
        self.btn_panel.set_icon_name("side_left" if mac else "queue")
        self.btn_prefs.setFixedSize(32 if mac else 36, 32 if mac else 36)
        self.prefs_box.layout().setContentsMargins(0, 0 if mac else 6, 0, 0)
        self.setFixedHeight(52 if mac else self.HEIGHT)
        self.title.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter if mac
                                else Qt.AlignmentFlag.AlignCenter)
        if mac:
            lay.setContentsMargins(14, 0, 10, 0)
            lay.setSpacing(2)
            lay.addWidget(self.lights)
            lay.addSpacing(10)
            lay.addWidget(self.btn_panel)
            lay.addSpacing(4)
            lay.addWidget(self.title, 0)
            lay.addStretch(1)
            lay.addWidget(self.tool_slot, 0)
            lay.addStretch(1)
            for b in self.actions():
                lay.addWidget(b)
            lay.addWidget(self.prefs_box)
            lay.addWidget(self.btn_insp)
        else:
            lay.setContentsMargins(12, 0, 0, 0)
            lay.setSpacing(4)
            lay.addWidget(self.brand)
            lay.addWidget(self.prefs_box)
            lay.addStretch(1)
            lay.addWidget(self.title, 0)
            lay.addStretch(1)
            for b in self.actions() + [self.btn_panel]:
                lay.addWidget(b)
            lay.addSpacing(10)
            for b in (self.btn_min, self.btn_max, self.btn_close):
                lay.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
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
