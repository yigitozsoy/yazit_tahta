"""Karanlık / aydınlık tema (kamug ile birebir aynı paletler), Qt stil sayfası ve temaya duyarlı ikonlar."""
import re
import weakref

from PyQt6.QtCore import QObject, pyqtSignal, QSize
from PyQt6.QtWidgets import QApplication

from . import icons
from . import fonts
from .config import prefs

ACCENTS = {
    "gray": "#c4c4c4",
    "red": "#ff0033",
    "blue": "#3ea6ff",
    "green": "#2ecc71",
    "orange": "#ff8a1f",
    "pink": "#ff4fa3",
    "teal": "#1fc7b6",
}


def accent() -> str:
    v = str(prefs.get("accent", "gray") or "gray")
    if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v.lower()
    return ACCENTS.get(v, ACCENTS["gray"])


PALETTES = {
    "dark": {
        "bg": "#000000",        # AMOLED siyah
        "bg2": "#000000",
        "surface": "#272727",
        "surface_hover": "#3f3f3f",
        "card": "#212121",
        "text": "#f1f1f1",
        "text2": "#aaaaaa",
        "text3": "#717171",
        "divider": "rgba(255,255,255,0.10)",
        "hover": "rgba(255,255,255,0.10)",
        "pressed": "rgba(255,255,255,0.18)",
        "selected": "rgba(255,255,255,0.14)",
        "chip_active_bg": "#f1f1f1",
        "chip_active_fg": "#0f0f0f",
        "input_bg": "#121212",
        "input_border": "#303030",
        "button_bg": "#f1f1f1",
        "button_fg": "#0f0f0f",
        "scroll": "rgba(255,255,255,0.22)",
        "grid": "rgba(255,255,255,0.16)",
        "dock": "rgba(33,33,33,0.96)",
    },
    "light": {
        "bg": "#ffffff",
        "bg2": "#f9f9f9",
        "surface": "#f2f2f2",
        "surface_hover": "#e5e5e5",
        "card": "#ffffff",
        "text": "#0f0f0f",
        "text2": "#606060",
        "text3": "#909090",
        "divider": "rgba(0,0,0,0.10)",
        "hover": "rgba(0,0,0,0.05)",
        "pressed": "rgba(0,0,0,0.10)",
        "selected": "rgba(0,0,0,0.07)",
        "chip_active_bg": "#0f0f0f",
        "chip_active_fg": "#ffffff",
        "input_bg": "#ffffff",
        "input_border": "#d3d3d3",
        "button_bg": "#0f0f0f",
        "button_fg": "#ffffff",
        "scroll": "rgba(0,0,0,0.25)",
        "grid": "rgba(0,0,0,0.17)",
        "dock": "rgba(255,255,255,0.97)",
    },
}

# Tema çeşitleri: yalnızca Windows 11 Mica karanlık ve aydınlık
VARIANTS = {
    "mica": ("Karanlık", "Dark", "dark", {
        "bg": "#202020", "bg2": "#202020", "surface": "#2b2b2b", "surface_hover": "#363636", "card": "#2b2b2b",
        "text": "#f3f3f3", "text2": "#a8a8a8", "text3": "#7c7c7c", "divider": "rgba(255,255,255,0.07)",
        "input_bg": "#1d1d1d", "input_border": "#3a3a3a", "selected": "rgba(255,255,255,0.09)",
        "hover": "rgba(255,255,255,0.06)", "pressed": "rgba(255,255,255,0.04)",
        "dock": "rgba(43,43,43,0.96)", "grid": "rgba(255,255,255,0.12)"}),
    "mica_light": ("Aydınlık", "Light", "light", {
        "bg": "#f3f3f3", "bg2": "#f3f3f3", "surface": "#fbfbfb", "surface_hover": "#eaeaea", "card": "#fbfbfb",
        "text": "#1b1b1b", "text2": "#5d5d5d", "text3": "#8a8a8a", "divider": "rgba(0,0,0,0.07)",
        "input_bg": "#ffffff", "input_border": "#e1e1e1", "hover": "rgba(0,0,0,0.045)",
        "pressed": "rgba(0,0,0,0.025)", "selected": "rgba(0,0,0,0.06)",
        "dock": "rgba(251,251,251,0.97)", "grid": "rgba(0,0,0,0.13)"}),
}
_LIGHT_LEGACY = {"light", "white", "light_gray", "cream", "ice", "mint"}


def current_variant() -> str:
    v = prefs.get("theme", "mica")
    if v in VARIANTS:
        return v
    return "mica_light" if v in _LIGHT_LEGACY else "mica"


def current_name() -> str:
    """Tema ailesi: "dark" veya "light"."""
    return VARIANTS[current_variant()][2]


def is_dark() -> bool:
    return current_name() == "dark"


def variant_label(v):
    name = VARIANTS[v]
    return name[0] if prefs.get("language", "tr") == "tr" else name[1]


def pal() -> dict:
    v = VARIANTS[current_variant()]
    d = dict(PALETTES[v[2]])
    d.update(v[3])
    return d


def color(role: str) -> str:
    if role == "accent":
        return accent()
    if role == "white":
        return "#ffffff"
    return pal().get(role, role)


def qcolor(role: str):
    """Rol adını (veya #hex / rgba(...) metnini) QColor'a çevirir."""
    from PyQt6.QtGui import QColor
    c = color(role)
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+))?\s*\)", c)
    if m:
        r, g, b = (int(m.group(i)) for i in (1, 2, 3))
        a = float(m.group(4)) if m.group(4) is not None else 1.0
        return QColor(r, g, b, int(round(a * 255 if a <= 1 else a)))
    return QColor(c)


def tinted_logo(height: int, dpr: float = 1.0, role: str = "text"):
    """Logoyu tema metin rengine boyar (aydınlık temada görünür olsun diye)."""
    from PyQt6.QtGui import QPixmap, QPainter
    from PyQt6.QtCore import Qt
    from .config import asset
    pm = QPixmap(asset("logo.png"))
    if pm.isNull():
        return pm
    pm = pm.scaledToHeight(int(height * dpr), Qt.TransformationMode.SmoothTransformation)
    out = QPixmap(pm.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, pm)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(out.rect(), qcolor(role))
    p.end()
    out.setDevicePixelRatio(dpr)
    return out


def fluent_style() -> bool:
    """Yeni Windows 11 (Fluent) tasarım dili: hem Windows 11 hem Mac modunda ortak."""
    return True


def fluent_stylesheet(c, dark) -> str:
    """Windows 11 (Fluent): 4 px köşeler, çizgisiz tek parça zemin, yüzen kart yan panel."""
    stroke = "rgba(255,255,255,0.06)" if dark else "rgba(0,0,0,0.06)"
    ctrl = "rgba(255,255,255,0.055)" if dark else "rgba(255,255,255,0.72)"
    ctrl_hover = "rgba(255,255,255,0.095)" if dark else "rgba(249,249,249,0.55)"
    ctrl_border = "rgba(255,255,255,0.08)" if dark else "rgba(0,0,0,0.08)"
    card_bg = "#272727" if dark else "#fafafa"
    # cam çubuktaki seçili araç: saydam dolgu + ince kenar (glass.py)
    glass_on = "rgba(255,255,255,0.15)" if dark else "rgba(0,0,0,0.08)"
    glass_edge = "rgba(255,255,255,0.14)" if dark else "rgba(0,0,0,0.05)"
    return f"""
* {{ font-size: 12px; }}
#TitleBar {{ background: {c['bg']}; border: none; }}
#Wordmark {{ font-size: 13px; font-weight: 600; letter-spacing: 0px; }}
QToolButton#IconBtn, QPushButton#IconBtn {{ border-radius: 4px; }}
QToolButton#ToolBtn {{ border-radius: 9px; border: 1px solid transparent; }}
QToolButton#ToolBtn:checked {{ background: {glass_on}; border: 1px solid {glass_edge}; }}
QToolButton#IconBtn:pressed, QPushButton#IconBtn:pressed {{ background: {c['pressed']}; }}
QLineEdit#NoteTitle {{
    background: transparent; border: 1px solid transparent; border-radius: 4px;
    padding: 0px 10px; font-size: 12px; font-weight: 400; color: {c['text']};
}}
QLineEdit#NoteTitle:hover {{ background: {ctrl}; border: 1px solid {ctrl_border}; }}
QLineEdit#NoteTitle:focus {{
    background: {c['input_bg']}; border: 1px solid {ctrl_border}; border-bottom: 2px solid {accent()};
}}
#NotesPanel {{ background: {c['bg']}; }}
#EditCard {{
    background: {card_bg};
    border: 1px solid {stroke};
    border-radius: 10px;
}}
#SettingCard {{
    background: {card_bg};
    border: 1px solid {stroke};
    border-radius: 8px;
}}
#PrefsNav {{ background: transparent; }}
QPushButton#PrefsNavBtn {{
    background: transparent; color: {c['text2']}; border: none; border-radius: 4px;
    padding: 0px 12px; height: 34px; font-size: 12.5px; font-weight: 400; text-align: left;
}}
QPushButton#PrefsNavBtn:hover {{ background: {c['hover']}; color: {c['text']}; }}
QPushButton#PrefsNavBtn:checked {{
    background: {c['selected']}; color: {c['text']}; font-weight: 600;
}}
#PrefsPageTitle {{ font-size: 18px; font-weight: 600; color: {c['text']}; padding-bottom: 4px; }}
#PrefsGroupTitle {{ font-size: 12px; font-weight: 600; color: {c['text2']}; padding: 6px 2px 2px 2px; }}
#PrefsFoot {{ background: {c['bg']}; border-top: 1px solid {stroke}; }}
QPushButton#PanelTab {{ border-radius: 4px; padding: 4px 8px; font-size: 13px; font-weight: 600; }}
QPushButton#SectionHead {{ border-radius: 4px; padding: 5px 6px; font-size: 12px; font-weight: 600; }}
QListView#LayersList::item {{ border-radius: 4px; }}
QPushButton#Chip {{
    border-radius: 4px; padding: 4px 10px; font-size: 12px; font-weight: 400;
    background: {ctrl}; border: 1px solid {ctrl_border};
}}
QPushButton#Chip:hover {{ background: {ctrl_hover}; }}
QPushButton#Chip:checked {{ background: {c['selected']}; color: {c['text']}; font-weight: 600; }}
QPushButton#StatusZoomBtn {{
    background: transparent; color: {c['text']}; border: none;
    border-radius: 7px; padding: 0px 8px; height: 26px; font-size: 12px; font-weight: 400;
}}
QPushButton#StatusZoomBtn:hover {{ background: {c['hover']}; }}
QPushButton#StatusZoomBtn:pressed {{ background: {c['pressed']}; }}
QPushButton#Pill {{
    border-radius: 4px; padding: 0px 11px; height: 32px; font-size: 12px; font-weight: 400;
    background: {ctrl}; border: 1px solid {ctrl_border};
}}
QPushButton#Pill:hover {{ background: {ctrl_hover}; }}
QPushButton#Primary {{
    border-radius: 4px; padding: 0px 14px; height: 32px; font-size: 12px; font-weight: 600;
    background: {c['button_bg']}; color: {c['button_fg']};
}}
QPushButton#Primary:hover {{ background: {'#d9d9d9' if dark else '#272727'}; }}
QPushButton#Flat {{ border-radius: 4px; height: 32px; font-weight: 400; }}
#SectionTitle {{ font-size: 14px; font-weight: 600; }}
#SubTitle {{ font-size: 13px; font-weight: 600; }}
#Secondary {{ font-size: 12px; }}
QLineEdit, QSpinBox, QComboBox {{
    border-radius: 4px; padding: 4px 9px; background: {ctrl}; border: 1px solid {ctrl_border};
    border-bottom: 1px solid {c['text3']};
}}
QLineEdit:focus, QSpinBox:focus {{ border-bottom: 2px solid {accent()}; background: {c['input_bg']}; }}
QComboBox:hover {{ background: {ctrl_hover}; }}
QComboBox QAbstractItemView {{ border-radius: 8px; }}
QSlider::groove:horizontal {{ height: 4px; background: {c['text3']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {accent()}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {accent()}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; border: none;
}}
QMenu {{ border-radius: 8px; padding: 4px 0px; border: 1px solid {stroke}; }}
QMenu::item {{ padding: 6px 30px 6px 10px; margin: 0px 4px; border-radius: 4px; font-size: 12px; }}
QMenu::item:selected {{ background: {c['selected']}; }}
QMenu::separator {{ margin: 4px 0px; }}
QScrollBar:vertical {{ width: 6px; }}
QScrollBar::handle:vertical {{ border-radius: 3px; margin: 1px; }}
QScrollBar:horizontal {{ height: 6px; }}
QDialog QPushButton {{
    border-radius: 4px; padding: 6px 14px; background: {ctrl}; border: 1px solid {ctrl_border};
}}
QDialog QPushButton:hover {{ background: {ctrl_hover}; }}
"""


def stylesheet() -> str:
    c = pal()
    dark = current_name() == "dark"
    return f"""
* {{
    font-family: {fonts.qss_families()};
    font-size: 13px;
    outline: none;
}}
QMainWindow, #Root, #BoardArea, QDialog#ThemedDialog {{
    background: {c['bg']};
    color: {c['text']};
}}
QWidget {{ color: {c['text']}; }}
QToolTip {{
    background: rgba(97,97,97,0.92);
    color: #ffffff;
    border: none;
    padding: 5px 8px;
    border-radius: 4px;
    font-size: 12px;
}}
#TitleBar {{ background: {c['bg']}; }}
#Wordmark {{ font-size: 19px; font-weight: 700; letter-spacing: -0.6px; color: {c['text']}; }}

QToolButton#IconBtn, QPushButton#IconBtn {{
    background: transparent; border: none; border-radius: 18px; padding: 0px;
}}
QToolButton#IconBtn:hover, QPushButton#IconBtn:hover {{ background: {c['hover']}; }}
QToolButton#IconBtn:pressed, QPushButton#IconBtn:pressed {{ background: {c['pressed']}; }}
QToolButton#IconBtn:checked {{ background: {c['selected']}; }}
QToolButton#ToolBtn {{ background: transparent; border: none; border-radius: 18px; padding: 0px; }}
QToolButton#ToolBtn:hover {{ background: {c['hover']}; }}
QToolButton#ToolBtn:checked {{ background: {c['surface_hover']}; }}
QToolButton#WinBtn {{ background: transparent; border: none; border-radius: 0px; }}
QToolButton#WinBtn:hover {{ background: {c['hover']}; }}
QToolButton#WinClose {{ background: transparent; border: none; border-radius: 0px; }}
QToolButton#WinClose:hover {{ background: #e81123; }}

QLineEdit#NoteTitle {{
    background: transparent; border: 1px solid transparent; border-radius: 18px;
    padding: 0px 14px; font-size: 14px; font-weight: 600; color: {c['text']};
    selection-background-color: #3ea6ff;
}}
QLineEdit#NoteTitle:hover {{ background: {c['input_bg']}; border: 1px solid {c['input_border']}; }}
QLineEdit#NoteTitle:focus {{ background: {c['input_bg']}; border: 1px solid #1c62b9; }}

QPushButton#Chip {{
    background: {c['surface']}; color: {c['text']}; border: none;
    border-radius: 8px; padding: 6px 12px; font-size: 13px; font-weight: 500;
}}
QPushButton#Chip:hover {{ background: {c['surface_hover']}; }}
QPushButton#Chip:checked {{ background: {c['chip_active_bg']}; color: {c['chip_active_fg']}; }}
QPushButton#Pill {{
    background: {c['surface']}; color: {c['text']}; border: none;
    border-radius: 18px; padding: 0px 14px; height: 36px; font-size: 13px; font-weight: 500;
}}
QPushButton#Pill:hover {{ background: {c['surface_hover']}; }}
QPushButton#Primary {{
    background: {c['button_bg']}; color: {c['button_fg']}; border: none;
    border-radius: 18px; padding: 0px 18px; height: 36px; font-size: 14px; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {'#d9d9d9' if dark else '#272727'}; }}
QPushButton#Flat {{
    background: transparent; color: {c['text']}; border: none; border-radius: 18px;
    padding: 0px 14px; height: 36px; font-weight: 500;
}}
QPushButton#Flat:hover {{ background: {c['hover']}; }}

#Secondary {{ color: {c['text2']}; font-size: 12px; }}
#SectionTitle {{ font-size: 16px; font-weight: 700; color: {c['text']}; }}
#SubTitle {{ font-size: 14px; font-weight: 700; color: {c['text']}; padding-top: 6px; }}
#Divider {{ background: {c['divider']}; }}
#EmptyHint {{ color: {c['text3']}; font-size: 14px; }}
#Toast {{
    background: rgba(28,28,28,0.92); color: #ffffff; border-radius: 8px;
    padding: 7px 14px; font-size: 13px; font-weight: 500;
}}

#NotesPanel {{ background: {c['bg']}; }}
QPushButton#PanelTab {{
    background: transparent; border: none; border-radius: 14px; padding: 4px 10px;
    font-size: 15px; font-weight: 700; color: {c['text3']};
}}
QPushButton#PanelTab:hover {{ color: {c['text2']}; }}
QPushButton#PanelTab:checked {{ color: {c['text']}; background: {c['hover']}; }}
QPushButton#SectionHead {{
    background: transparent; border: none; border-radius: 8px; padding: 5px 6px; text-align: left;
    font-size: 13px; font-weight: 700; color: {c['text2']};
}}
QPushButton#SectionHead:hover {{ color: {c['text']}; background: {c['hover']}; }}
QSplitter#PanelSplit::handle {{ background: transparent; }}
QSplitter#PanelSplit::handle:vertical {{ border-top: 1px solid {c['divider']}; margin: 4px 6px 0px 6px; }}
QListWidget#FontList {{ background: transparent; border: none; outline: none; }}
QListWidget#FontList::item {{ border: none; border-radius: 6px; padding: 4px 4px; color: {c['text']}; }}
QListWidget#FontList::item:hover {{ background: {c['hover']}; }}
QListWidget#FontList::item:selected {{ background: {c['surface_hover']}; color: {c['text']}; }}
QPushButton#FontAdd {{ background: transparent; border: none; border-radius: 8px; padding: 6px 8px; text-align: left;
    color: {c['text2']}; }}
QPushButton#FontAdd:hover {{ background: {c['hover']}; color: {c['text']}; }}
QListView#LayersList {{ background: transparent; border: none; outline: none; }}
QListView#LayersList::item {{ border: none; border-radius: 8px; margin: 1px 0px; background: transparent; }}
QListView#LayersList::item:hover {{ background: {c['hover']}; }}
QListView#LayersList::item:selected {{ background: {c['surface_hover']}; }}
#LayerName {{ color: {c['text']}; font-size: 13px; }}
#Muted {{ color: {c['text3']}; font-size: 12px; }}
#LayerNameDim {{ color: {c['text3']}; font-size: 13px; font-style: italic; }}
QListView#NotesList {{ background: transparent; border: none; }}

QLineEdit, QSpinBox, QComboBox {{
    background: {c['input_bg']}; color: {c['text']};
    border: 1px solid {c['input_border']}; border-radius: 8px; padding: 5px 8px;
    selection-background-color: #3ea6ff;
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {c['card']}; color: {c['text']}; border: 1px solid {c['divider']};
    selection-background-color: {c['surface_hover']}; selection-color: {c['text']}; padding: 4px;
}}
QLineEdit#HotkeyEdit {{ font-weight: 600; min-width: 150px; }}
QLineEdit#HotkeyEdit:focus {{ border: 1px solid #1c62b9; }}

QSlider::groove:horizontal {{ height: 4px; background: {c['surface_hover']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {c['text']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c['text']}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['scroll']}; border-radius: 4px; min-height: 30px; margin: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {c['text3']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {c['scroll']}; border-radius: 4px; min-width: 30px; margin: 2px; }}

QMenu {{
    background: {c['card']}; color: {c['text']}; border: 1px solid {c['divider']};
    border-radius: 12px; padding: 8px 0px;
}}
QMenu::item {{ padding: 8px 36px 8px 16px; font-size: 13px; }}
QMenu::item:selected {{ background: {c['hover']}; }}
QMenu::item:disabled {{ color: {c['text3']}; }}
QMenu::separator {{ height: 1px; background: {c['divider']}; margin: 6px 0px; }}
QMenu::icon {{ padding-left: 12px; }}
QMenu::indicator {{ width: 0px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QMessageBox {{ background: {c['bg']}; }}
QInputDialog {{ background: {c['bg']}; }}
QDialog QPushButton {{
    background: {c['surface']}; color: {c['text']}; border: none; border-radius: 16px;
    padding: 7px 16px; font-weight: 500; min-width: 64px;
}}
QDialog QPushButton:hover {{ background: {c['surface_hover']}; }}
""" + (fluent_stylesheet(c, dark) if fluent_style() else "") + mac_stylesheet(c, dark)


def _mix(a, b, k):
    """İki #hex rengi karıştırır (k: b'nin payı)."""
    from PyQt6.QtGui import QColor
    x, y = QColor(a), QColor(b)
    return QColor(round(x.red() + (y.red() - x.red()) * k), round(x.green() + (y.green() - x.green()) * k),
                  round(x.blue() + (y.blue() - x.blue()) * k)).name()


def mac_stylesheet(c, dark):
    """Mac görünümünün parçaları (macui.py, inspector.py) + Mac açıkken kenar çubuğu / başlık rengi."""
    side = _mix(c['bg'], c['text'], 0.055 if dark else 0.035)        # kenar çubuğu / başlık: zeminden bir ton
    strip = "rgba(255,255,255,0.06)" if dark else "rgba(0,0,0,0.045)"
    seg_on = c['surface_hover'] if dark else "#ffffff"
    out = f"""
QToolButton#MacTool {{ background: transparent; border: none; border-radius: 6px; padding: 0px; }}
QToolButton#MacTool:hover {{ background: {c['hover']}; }}
QToolButton#MacTool:pressed {{ background: {c['pressed']}; }}
QToolButton#MacTool:checked {{ background: {c['selected']}; }}
QToolButton#MacTool:disabled {{ background: transparent; }}
#MacToolStrip {{ background: {strip}; border-radius: 9px; }}
#MacVSep {{ background: {c['divider']}; }}
#MacOptions {{ background: {c['bg']}; border-bottom: 1px solid {c['divider']}; }}
#MacOptTitle {{ font-size: 12px; font-weight: 600; color: {c['text']}; }}
#MacOptMuted {{ font-size: 12px; color: {c['text3']}; }}
#MacStatus {{ background: {side}; }}
#MacStatusText {{ font-size: 11.5px; color: {c['text2']}; }}
QPushButton#MacZoom {{ background: transparent; border: none; border-radius: 5px; padding: 1px 6px;
    font-size: 11.5px; color: {c['text2']}; min-width: 38px; }}
QPushButton#MacZoom:hover {{ background: {c['hover']}; color: {c['text']}; }}
#Segmented {{ background: {strip}; border-radius: 8px; }}
QPushButton#SegBtn {{ background: transparent; border: 1px solid transparent; border-radius: 6px;
    padding: 3px 8px; font-size: 12px; font-weight: 500; color: {c['text2']}; }}
QPushButton#SegBtn:hover {{ color: {c['text']}; }}
QPushButton#SegBtn:checked {{ background: {seg_on}; color: {c['text']}; border: 1px solid {c['divider']}; }}
#Inspector, #InsPage {{ background: {side}; }}
#InsFoot {{ background: {side}; border-top: 1px solid {c['divider']}; }}
#InsTitle {{ font-size: 14px; font-weight: 600; color: {c['text']}; }}
#InsMuted {{ font-size: 12px; color: {c['text3']}; }}
#InsSection {{ font-size: 11.5px; font-weight: 700; color: {c['text2']}; }}
#InsLabel {{ font-size: 12px; color: {c['text2']}; }}
#InsValue {{ font-size: 12px; font-weight: 600; color: {c['text']}; }}
QLineEdit#InsSpin {{ background: {c['input_bg']}; color: {c['text']}; border: 1px solid {c['input_border']};
    border-radius: 6px; padding: 3px 7px; font-size: 12px; selection-background-color: #3ea6ff; }}
QLineEdit#InsSpin:focus {{ border: 1px solid {c['text3']}; }}
#InsPrefix {{ color: {c['text3']}; font-size: 11.5px; background: transparent; }}
QPushButton#InsBtn {{ background: {c['surface']}; color: {c['text']}; border: none; border-radius: 7px;
    padding: 6px 10px; font-size: 12.5px; font-weight: 500; }}
QPushButton#InsBtn:hover {{ background: {c['surface_hover']}; }}
"""
    return out


class ThemeManager(QObject):
    changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._bindings = []  # (weakref(widget), callable)

    def apply(self, name: str = None):
        """name: "mica" / "mica_light" ya da "dark" / "light"."""
        if name == "dark":
            name = "mica"
        elif name == "light":
            name = "mica_light"
        if name in VARIANTS:
            prefs.set("theme", name)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(stylesheet())
        alive = []
        for ref, fn in self._bindings:
            w = ref()
            if w is None:
                continue
            try:
                fn(w)
                alive.append((ref, fn))
            except RuntimeError:
                pass
        self._bindings = alive
        self.changed.emit(current_name())

    def bind(self, widget, fn):
        """Tema her değiştiğinde fn(widget) çağrılır (ilk çağrı hemen yapılır)."""
        self._bindings.append((weakref.ref(widget), fn))
        fn(widget)

    def icon(self, button, name: str, role: str = "text", size: int = 20):
        """Butona temaya duyarlı ikon atar; tekrar çağrılırsa ikonu günceller."""
        button._ticon = (name, role, size)

        def _apply(b):
            n, r, s = b._ticon
            b.setIcon(icons.icon(n, color(r), s))
            b.setIconSize(QSize(s, s))

        if getattr(button, "_tbound", False):
            _apply(button)
        else:
            button._tbound = True
            self.bind(button, _apply)


theme = ThemeManager()
