"""Denetçi (Mac görünümü): tahtanın sağında, seçili nesnenin ayarları. Windows görünümündeki seçim çubuğunun
(selbar.py) yerini alır: konum / boyut / açı sayıyla, renk, kalınlık, çizgi türü, dolgu, saydamlık, yazı biçimi,
kırp / arka plan sil, tablo, grupla / kilitle / katman / sil. Hepsi Board'un var olan komutlarıyla (geri alınır)."""
from PyQt6.QtCore import Qt, QLocale, QPoint, QSize, QTimer
from PyQt6.QtGui import QDoubleValidator
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit, QSlider,
                             QScrollArea, QMenu, QPushButton, QFrame)

from . import items as I
from .i18n import t
from .theme import theme
from .tools import COLORS, COLOR_NAMES, state
from .toolbar import Swatch, WheelSwatch
from .widgets import IconButton

WIDTH = 252


class Section(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 12)
        v.setSpacing(8)
        self.head = QLabel(title)
        self.head.setObjectName("InsSection")
        v.addWidget(self.head)
        self.body = v


class NumField(QLineEdit):
    """Sayı alanı, solunda soluk ön ek (X, Y, G, Y, ∠). QDoubleSpinBox kullanılmadı: stil sayfasıyla kenarlık
    verilince düğmesiz kutunun yazı alanı 1 piksele iniyor (Qt). Enter / odak çıkınca editingFinished."""

    def __init__(self, prefix, suffix="", lo=-99999, hi=99999):
        super().__init__()
        self.setObjectName("InsSpin")
        self.lo, self.hi, self.suffix = lo, hi, suffix
        self._v = 0.0
        val = QDoubleValidator(lo, hi, 2, self)
        val.setLocale(QLocale.c())             # ondalık nokta (setText de noktayla yazar)
        val.setNotation(QDoubleValidator.Notation.StandardNotation)
        self.setValidator(val)
        self.pre = QLabel(prefix, self)
        self.pre.setObjectName("InsPrefix")
        self.pre.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setTextMargins(self.pre.sizeHint().width() + 2, 0, 0, 0)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setMinimumWidth(40)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        h = self.pre.sizeHint()
        self.pre.setGeometry(8, (self.height() - h.height()) // 2, h.width(), h.height())

    def value(self):
        try:
            v = float(self.text().replace(self.suffix, "").replace(",", ".").strip())
        except ValueError:
            return self._v
        return max(self.lo, min(self.hi, v))

    def setValue(self, v):
        self._v = float(v)
        self.setText(f"{v:g}{self.suffix}")

    def sizeHint(self):
        return QSize(60, super().sizeHint().height())


def _spin(prefix, suffix=""):
    return NumField(prefix, suffix)


def _label(text, obj="InsLabel"):
    l = QLabel(text)
    l.setObjectName(obj)
    return l


class Inspector(QWidget):
    def __init__(self, board, parent=None):
        super().__init__(parent)
        self.board = board
        self.setObjectName("Inspector")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(WIDTH)
        self._sync = False
        self._olds = None          # kaydırıcı sürüklenirken öğelerin eski değerleri
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll, 1)
        page = QWidget()
        page.setObjectName("InsPage")
        scroll.setWidget(page)
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # başlık: ne seçili
        hd = QWidget()
        hl = QVBoxLayout(hd)
        hl.setContentsMargins(14, 14, 14, 6)
        hl.setSpacing(2)
        self.kind = _label("", "InsTitle")
        self.sub = _label("", "InsMuted")
        self.sub.setWordWrap(True)
        hl.addWidget(self.kind)
        hl.addWidget(self.sub)
        lay.addWidget(hd)

        # --- yerleşim
        self.s_geo = Section(t("ins_arrange"))
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(6)
        self.sx, self.sy = _spin("X"), _spin("Y")
        self.sw, self.sh = _spin(t("ins_w")), _spin(t("ins_h"))
        self.sa = _spin("∠°")
        self.sw.lo = self.sh.lo = 1
        self.sa.lo, self.sa.hi = -360, 360
        g.addWidget(self.sx, 0, 0)
        g.addWidget(self.sy, 0, 1)
        g.addWidget(self.sw, 1, 0)
        g.addWidget(self.sh, 1, 1)
        g.addWidget(self.sa, 2, 0)
        self.sx.editingFinished.connect(lambda: self._geo("x"))
        self.sy.editingFinished.connect(lambda: self._geo("y"))
        self.sw.editingFinished.connect(lambda: self._geo("w"))
        self.sh.editingFinished.connect(lambda: self._geo("h"))
        self.sa.editingFinished.connect(lambda: self._geo("a"))
        self.s_geo.body.addLayout(g)
        row = QHBoxLayout()
        row.setSpacing(2)
        self.b_rl = self._btn("rotate_left", t("rot_ccw"), lambda: board.rotate_selection(-90), row)
        self.b_rr = self._btn("rotate_right", t("rot_cw"), lambda: board.rotate_selection(90), row)
        self.b_fh = self._btn("flip_h", t("flip_h"), lambda: board.flip_selection("h"), row)
        self.b_fv = self._btn("flip_v", t("flip_v"), lambda: board.flip_selection("v"), row)
        row.addStretch(1)
        self.b_align = self._btn("align_left", t("sb_align"), lambda: self._menu(self.b_align, board.build_align_menu),
                                 row)
        self.b_arr = self._btn("lay_grid", t("sb_arrange"), lambda: self._menu(self.b_arr, board.build_arrange_menu),
                               row)
        self.s_geo.body.addLayout(row)
        lay.addWidget(self.s_geo)

        # --- görünüm
        self.s_look = Section(t("ins_appearance"))
        self.color_row = QWidget()
        cr = QHBoxLayout(self.color_row)
        cr.setContentsMargins(0, 0, 0, 0)
        cr.setSpacing(0)
        self.swatches = []
        for i, c in enumerate(COLORS):
            s = Swatch(c)
            s.setFixedSize(26, 28)
            s.setToolTip(t(COLOR_NAMES[i]))
            s.clicked.connect(lambda _=False, col=c: self._color(col))
            cr.addWidget(s)
            self.swatches.append(s)
        self.custom = WheelSwatch(state.custom_color)
        self.custom.setFixedSize(26, 28)
        self.custom.setToolTip(t("color_custom"))
        self.custom.clicked.connect(self._pick_color)
        cr.addWidget(self.custom)
        cr.addStretch(1)
        self.s_look.body.addWidget(self.color_row)
        self.width_box, self.wsl, self.wlbl = self._slider_row(t("width_title"), 1, 60, self._width)
        self.s_look.body.addWidget(self.width_box)
        self.dash_box = QWidget()
        dl = QHBoxLayout(self.dash_box)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(2)
        dl.addWidget(_label(t("dash_title")))
        dl.addStretch(1)
        self.dash_btns = {}
        for d in I.DASHES:
            b = self._btn("dash_" + d, t("dash_" + d), lambda _=False, x=d: board.apply_dash(x), dl)
            b.setCheckable(True)
            self.dash_btns[d] = b
        self.s_look.body.addWidget(self.dash_box)
        self.fill_box = QWidget()
        fl = QHBoxLayout(self.fill_box)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(_label(t("sb_fill")))
        fl.addStretch(1)
        self.b_fill = self._btn("fill", t("sb_fill"), lambda: self._menu(self.b_fill, board.build_fill_menu), fl)
        self.s_look.body.addWidget(self.fill_box)
        self.op_box, self.osl, self.olbl = self._slider_row(t("sb_opacity"), 5, 100, self._opacity)
        self.s_look.body.addWidget(self.op_box)
        lay.addWidget(self.s_look)

        # --- yazı
        self.s_text = Section(t("ins_text"))
        tr = QHBoxLayout()
        tr.setSpacing(2)
        self.b_font = self._btn("font", t("font_pick"), lambda: self._menu(self.b_font, board.build_font_menu), tr)
        self.b_bold = self._btn("format_bold", t("txt_bold"), lambda: board.toggle_text("bold"), tr)
        self.b_ital = self._btn("format_italic", t("txt_italic"), lambda: board.toggle_text("italic"), tr)
        self.b_und = self._btn("format_underlined", t("txt_underline"), lambda: board.toggle_text("underline"), tr)
        for b in (self.b_bold, self.b_ital, self.b_und):
            b.setCheckable(True)
        self.b_tal = self._btn("talign_left", t("txt_align"),
                               lambda: self._menu(self.b_tal, board.build_text_align_menu), tr)
        tr.addStretch(1)
        self._btn("text_smaller", t("txt_smaller"), lambda: board.text_size(1 / 1.2), tr)
        self._btn("text_bigger", t("txt_bigger"), lambda: board.text_size(1.2), tr)
        self.s_text.body.addLayout(tr)
        lay.addWidget(self.s_text)

        # --- görsel / tablo / formül: düz düğmeler
        self.s_img = Section(t("ins_image"))
        self.s_img.body.addWidget(self._wide(t("sb_crop"), lambda: board.start_crop()))
        self.s_img.body.addWidget(self._wide(t("sb_retouch"), lambda: board.start_retouch()))
        lay.addWidget(self.s_img)
        self.s_tbl = Section(t("table"))
        self.b_tblmenu = self._wide(t("ins_table_menu"), self._table_menu)
        self.s_tbl.body.addWidget(self.b_tblmenu)
        self.b_border = self._wide("", self._border)
        self.s_tbl.body.addWidget(self.b_border)
        lay.addWidget(self.s_tbl)
        self.s_fm = Section(t("ins_formula"))
        self.s_fm.body.addWidget(self._wide(t("formula_edit"), lambda: board.edit_formula()))
        lay.addWidget(self.s_fm)
        lay.addStretch(1)

        # --- alt: grupla / katman / kilitle / sil
        foot = QWidget()
        foot.setObjectName("InsFoot")
        foot.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        fr = QHBoxLayout(foot)
        fr.setContentsMargins(10, 6, 10, 6)
        fr.setSpacing(2)
        self.b_group = self._btn("group", t("sb_group"), self._group, fr)
        self.b_layer = self._btn("layers", t("sb_layer"), lambda: self._menu(self.b_layer, board.build_layer_menu), fr)
        self.b_lock = self._btn("lock", t("sb_lock"), board.lock_selection, fr)
        fr.addStretch(1)
        self.b_del = self._btn("delete", t("sb_delete"), board.delete_selection, fr)
        outer.addWidget(foot)
        self.foot = foot
        self._ungroup = False

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self.refresh)
        board.selection_changed.connect(self._timer.start)
        board.content_changed.connect(self._timer.start)
        state.changed.connect(self._timer.start)
        theme.changed.connect(lambda _: self._timer.start())
        self.refresh()

    # ------------------------------------------------------------ yapı taşları
    def _btn(self, icon, tip, fn, lay):
        b = IconButton(icon, tip, 28, 18, obj="MacTool")
        b.clicked.connect(fn)
        lay.addWidget(b)
        return b

    def _wide(self, text, fn):
        b = QPushButton(text)
        b.setObjectName("InsBtn")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(fn)
        return b

    def _slider_row(self, title, lo, hi, fn):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        top = QHBoxLayout()
        top.addWidget(_label(title))
        top.addStretch(1)
        lbl = _label("", "InsValue")
        top.addWidget(lbl)
        v.addLayout(top)
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(lo, hi)
        sl.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        sl.sliderPressed.connect(self._grab)
        sl.sliderReleased.connect(lambda: fn(sl.value(), True))
        sl.valueChanged.connect(lambda val: fn(val, False))
        v.addWidget(sl)
        return box, sl, lbl

    def _menu(self, b, build):
        m = QMenu(self)
        build(m)
        m.exec(b.mapToGlobal(QPoint(0, b.height() + 4)))

    def _items(self):
        return [it for it in self.board.selected() if it.isVisible() and not I.is_locked(it)]

    # ------------------------------------------------------------ işlemler
    def _geo(self, which):
        if self._sync:
            return
        b = self.board
        if which == "x":
            b.move_selection_to(x=self.sx.value())
        elif which == "y":
            b.move_selection_to(y=self.sy.value())
        elif which == "w":
            b.resize_selection_to(w=self.sw.value())
        elif which == "h":
            b.resize_selection_to(h=self.sh.value())
        elif which == "a":
            b.set_rotation(self.sa.value() % 360)
        b.setFocus()

    def _color(self, c):
        self.board.apply_color(c)

    def _pick_color(self):
        from PyQt6.QtGui import QColor
        from PyQt6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(QColor(state.custom_color), self.window(), t("color_custom"))
        if c.isValid():
            self.board.apply_color(c.name())

    def _grab(self):
        items = self._items()
        self._olds = (items, [it.opacity() for it in items],
                      [it.width for it in items if isinstance(it, I.StrokeItem)])

    def _width(self, v, released):
        if self._sync:
            return
        w = v / 2
        self.wlbl.setText(f"{w:g} px")
        strokes = [it for it in self._items() if isinstance(it, I.StrokeItem)]
        if self.wsl.isSliderDown():
            for it in strokes:
                I.set_stroke_width(it, w)
            return
        olds = self._olds[2] if (released and self._olds is not None) else None
        if olds is not None and len(olds) != len(strokes):
            olds = None
        self.board.set_stroke_width(strokes, w, olds)
        self._olds = None

    def _opacity(self, v, released):
        if self._sync:
            return
        self.olbl.setText(f"%{v}")
        items = self._items()
        if self.osl.isSliderDown():
            for it in items:
                I.set_opacity(it, v / 100)
            return
        olds = self._olds[1] if (released and self._olds is not None) else None
        if olds is not None and len(olds) != len(items):
            olds = None
        self.board.set_opacity_items(items, v / 100, olds)
        self._olds = None

    def _table_menu(self):
        tb = self.board._sel_table()
        if tb is not None:
            self._menu(self.b_tblmenu, lambda m: self.board.build_table_menu(m, tb))

    def _border(self):
        tb = self.board._sel_table()
        if tb is not None:
            self.board.set_table_border(tb, not tb.border)

    def _group(self):
        if self._ungroup:
            self.board.ungroup_selection()
        else:
            self.board.group_selection()

    # ------------------------------------------------------------ yenile
    def _kind_name(self, sel):
        if len(sel) > 1:
            return t("ins_n_items", n=len(sel))
        it = sel[0]
        if isinstance(it, I.TextItem):
            return t("ins_text")
        if isinstance(it, I.ImageItem):
            return t("ins_image")
        if isinstance(it, I.TableItem):
            return t("table")
        if isinstance(it, I.FormulaItem):
            return t("ins_formula")
        if isinstance(it, I.StrokeItem):
            if it.kind == "pen":
                return t("ins_stroke")
            k = "tool_" + it.kind
            name = t(k)
            return name if name != k else t("ins_shape")
        return t("ins_object")

    def _set(self, spin, v):
        if not spin.hasFocus():
            spin.setValue(v)

    def refresh(self):
        if not self.isVisible():
            return
        b = self.board
        sel = [it for it in b.selected() if it.isVisible()]
        self._sync = True
        try:
            on = bool(sel)
            for s in (self.s_geo, self.s_look):
                s.setVisible(on)
            self.foot.setVisible(on)
            if not on:
                self.kind.setText(t("ins_none"))
                self.sub.setText(t("ins_none_sub"))
                self.sub.setVisible(True)
                for s in (self.s_text, self.s_img, self.s_tbl, self.s_fm):
                    s.hide()
                return
            info = b.selection_info()
            self.kind.setText(self._kind_name(sel))
            locked = [it for it in sel if I.is_locked(it)]
            self.sub.setText(t("ins_locked") if locked and len(locked) == len(sel) else "")
            self.sub.setVisible(bool(self.sub.text()))
            r = b.selection_bounds()
            if r is not None:
                self._set(self.sx, round(r.left()))
                self._set(self.sy, round(r.top()))
                self._set(self.sw, max(1, round(r.width())))
                self._set(self.sh, max(1, round(r.height())))
            self._set(self.sa, round(I.geom(sel[0])[0]))
            multi = info["units"] >= 2
            self.b_align.setVisible(multi)
            self.b_arr.setVisible(multi)
            # görünüm
            non_img = [it for it in sel if not isinstance(it, I.ImageItem)]
            self.color_row.setVisible(bool(non_img))
            cols = {getattr(it, "color_name", None) for it in non_img}
            cur = cols.pop() if len(cols) == 1 else None
            for s in self.swatches:
                s.setChecked(cur is not None and s.col == cur)
            self.custom.setChecked(cur is not None and cur not in COLORS and cur != "auto")
            if cur is not None and cur not in COLORS and cur != "auto":
                self.custom.col = cur
            strokes = [it for it in sel if isinstance(it, I.StrokeItem)]
            self.width_box.setVisible(bool(strokes))
            self.dash_box.setVisible(bool(strokes))
            if strokes and not self.wsl.isSliderDown():
                w = strokes[0].width
                self.wsl.setValue(int(round(w * 2)))
                self.wlbl.setText(f"{w:g} px")
                ds = {I.stroke_dash(it) for it in strokes}
                for d, btn in self.dash_btns.items():
                    btn.setChecked(ds == {d})
            self.fill_box.setVisible(info.get("shapes", 0) > 0)
            if not self.osl.isSliderDown():
                op = min(it.opacity() for it in sel)
                self.osl.setValue(int(round(op * 100)))
                self.olbl.setText(f"%{int(round(op * 100))}")
            # yazı / görsel / tablo / formül
            tx = info.get("texts", 0) > 0
            tbl = info.get("tables", 0) > 0
            self.s_text.setVisible(tx or tbl or info.get("formulas", 0) > 0)
            for w in (self.b_bold, self.b_ital, self.b_und, self.b_tal):
                w.setVisible(tx)
            self.b_font.setVisible(tx or tbl)
            for w, k in ((self.b_bold, "bold"), (self.b_ital, "italic"), (self.b_und, "underline")):
                w.setChecked(bool(info.get(k)))
            one = info["items"] == 1
            self.s_img.setVisible(info.get("images", 0) == 1 and one)
            self.s_tbl.setVisible(info.get("tables", 0) == 1 and one)
            self.b_border.setText(t("tbl_borderless") if info.get("border") else t("tbl_border"))
            self.s_fm.setVisible(info.get("formulas", 0) == 1 and one)
            self._ungroup = info["grouped"] and not info["can_group"]
            self.b_group.set_icon_name("ungroup" if self._ungroup else "group")
            self.b_group.setToolTip(t("sb_ungroup") if self._ungroup else t("sb_group"))
            self.b_group.setEnabled(info["can_group"] or info["grouped"])
        finally:
            self._sync = False

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()
