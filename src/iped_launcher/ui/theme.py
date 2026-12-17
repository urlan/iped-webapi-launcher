"""Visual themes: dark and light, both with the amber accent of the approved design."""
from dataclasses import dataclass

FONT = "'Segoe UI', 'IBM Plex Sans', 'Noto Sans', 'DejaVu Sans', sans-serif"
MONO = "'Cascadia Mono', Consolas, 'IBM Plex Mono', 'DejaVu Sans Mono', monospace"
DARK_NAME = "dark"
LIGHT_NAME = "light"


@dataclass(frozen=True)
class Palette:
    """Semantic colors used by the style sheet and by code-painted items."""

    bg: str
    panel: str
    header: str
    border: str
    line: str
    text: str
    text2: str
    muted: str
    disabled_text: str
    disabled_bg: str
    hover_border: str
    button_bg: str
    accent: str
    accent_hover: str
    on_accent: str
    accent_text: str
    accent_soft: str
    ok: str
    ok_soft: str
    bad: str
    bad_text: str
    bad_soft: str
    bad_border: str
    danger_bg: str
    on_danger: str
    warn: str
    off_text: str
    console: str
    table_head: str
    scroll: str


DARK = Palette(
    bg="#0E1116", panel="#161B22", header="#12161D", border="#2A313C", line="#222933",
    text="#E6EAF0", text2="#C9D1DB", muted="#9AA4B2", disabled_text="#5F6875", disabled_bg="#151A21",
    hover_border="#4A5462", button_bg="#1E242D", accent="#F0A830", accent_hover="#FFBE52",
    on_accent="#1A1206", accent_text="#F0A830", accent_soft="#2B2312", ok="#6FE0B0", ok_soft="#123227",
    bad="#F0857A", bad_text="#FFB4AA", bad_soft="#2A1714", bad_border="#6B2C24", danger_bg="#F0857A",
    on_danger="#2A0F0B", warn="#FFD58A", off_text="#B7C0CC", console="#0A0D11", table_head="#1B212A",
    scroll="#2A313C")

LIGHT = Palette(
    bg="#F4F6F9", panel="#FFFFFF", header="#FFFFFF", border="#D5DBE3", line="#E6EAF0",
    text="#1A2029", text2="#2B323C", muted="#5B6675", disabled_text="#8C96A3", disabled_bg="#EEF1F5",
    hover_border="#AEB7C3", button_bg="#F1F3F6", accent="#F0A830", accent_hover="#F7B94F",
    on_accent="#1A1206", accent_text="#8F5400", accent_soft="#FCEFD6", ok="#17704A", ok_soft="#DDF3E9",
    bad="#B83227", bad_text="#A8322A", bad_soft="#FDECEA", bad_border="#F2B8B0", danger_bg="#C2392B",
    on_danger="#FFFFFF", warn="#8A5A00", off_text="#3D4653", console="#FBFCFD", table_head="#EEF1F5",
    scroll="#C5CCD6")

THEMES = {DARK_NAME: DARK, LIGHT_NAME: LIGHT}
_current = [DARK]


def palette_for(name: str) -> Palette:
    """Palette of a theme name; unknown names fall back to dark."""
    return THEMES.get(name, DARK)


def current() -> Palette:
    """Palette in use."""
    return _current[0]


def set_current(name: str) -> Palette:
    """Select the palette used by code-painted items."""
    _current[0] = palette_for(name)
    return _current[0]


def _pill(role: str, bg: str, fg: str) -> str:
    return (f'QLabel[role="{role}"] {{ background: {bg}; color: {fg}; border-radius: 13px; padding: 5px 14px; '
            f"font-weight: 600; }}\n")


def _badge(role: str, bg: str, fg: str) -> str:
    return (f'QLabel[role="{role}"] {{ background: {bg}; color: {fg}; border-radius: 9px; padding: 2px 10px; '
            f"font-weight: 600; font-size: 8.5pt; }}\n")


def _labels(p: Palette) -> str:
    return f"""
QLabel[role="title"] {{ font-size: 15pt; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: 12.5pt; font-weight: 600; }}
QLabel[role="muted"] {{ color: {p.muted}; }}
QLabel[role="caps"] {{ color: {p.muted}; font-size: 8.5pt; font-weight: 600; letter-spacing: 0.5px; }}
QLabel[role="ok"] {{ color: {p.ok}; }}
QLabel[role="bad"] {{ color: {p.bad}; }}
QLabel[role="bannerTitle"] {{ color: {p.bad}; font-weight: 700; }}
QLabel[role="warn"] {{ color: {p.warn}; }}
QLabel[role="mono"] {{ font-family: {MONO}; color: {p.text2}; }}
QLabel[role="step"] {{ background: {p.accent_soft}; color: {p.accent_text}; font-weight: 700; border-radius: 14px;
    min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; qproperty-alignment: AlignCenter; }}
QLabel[role="logo"] {{ background: {p.accent}; color: {p.on_accent}; font-size: 16pt; border-radius: 10px;
    min-width: 38px; max-width: 38px; min-height: 38px; max-height: 38px; qproperty-alignment: AlignCenter; }}
QLabel[role="evidence"] {{ font-family: {MONO}; color: {p.bad}; background: {p.console}; border: 1px solid {p.line};
    border-radius: 6px; padding: 8px; }}
QFrame[role="sep"] {{ color: {p.line}; }}
""" + _pill("pillOn", p.ok_soft, p.ok) + _pill("pillOff", p.button_bg, p.off_text) \
        + _pill("pillWait", p.accent_soft, p.accent_text) + _pill("pillBad", p.bad_soft, p.bad_text) \
        + _badge("badgeBad", p.bad_soft, p.bad_text) + _badge("badgeOk", p.ok_soft, p.ok) \
        + _badge("badgeWarn", p.accent_soft, p.accent_text)


def _buttons(p: Palette) -> str:
    big = "font-weight: 700; font-size: 13pt; min-height: 34px; border-radius: 10px;"
    return f"""
QPushButton {{ background: {p.button_bg}; color: {p.text}; border: 1px solid {p.border}; border-radius: 8px;
    padding: 8px 16px; min-height: 22px; }}
QPushButton:hover {{ border-color: {p.hover_border}; }}
QPushButton:disabled {{ color: {p.disabled_text}; border-color: {p.line}; background: {p.disabled_bg}; }}
QPushButton[kind="primary"] {{ background: {p.accent}; color: {p.on_accent}; border: 0; font-weight: 700; }}
QPushButton[kind="primary"]:hover, QPushButton[kind="big"]:hover {{ background: {p.accent_hover}; }}
QPushButton[kind="primary"]:disabled, QPushButton[kind="big"]:disabled {{ background: {p.border}; color: {p.muted}; }}
QPushButton[kind="big"] {{ background: {p.accent}; color: {p.on_accent}; border: 0; {big} }}
QPushButton[kind="stop"] {{ background: {p.bad_soft}; color: {p.bad_text}; border: 1px solid {p.bad_border}; {big} }}
QPushButton[kind="outline"] {{ background: transparent; color: {p.accent_text}; border: 1px solid {p.accent};
    font-weight: 600; }}
QPushButton[kind="outline"]:hover {{ background: {p.accent_soft}; }}
QPushButton[kind="danger"] {{ background: {p.danger_bg}; color: {p.on_danger}; border: 0; font-weight: 600; }}
QPushButton[kind="ghost"] {{ background: transparent; border: 0; color: {p.muted}; padding: 6px 10px; }}
QPushButton[kind="ghost"]:hover {{ color: {p.text}; }}
"""


def _inputs(p: Palette) -> str:
    return f"""
QLineEdit, QComboBox {{ background: {p.bg}; border: 1px solid {p.border}; border-radius: 6px;
    padding: 6px 8px; color: {p.text}; selection-background-color: {p.accent}; selection-color: {p.on_accent}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {p.accent}; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {p.disabled_text}; }}
QComboBox QAbstractItemView {{ background: {p.panel}; color: {p.text}; border: 1px solid {p.border};
    selection-background-color: {p.accent_soft}; selection-color: {p.text}; }}
QRadioButton, QCheckBox {{ spacing: 10px; padding: 4px 0; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 9px; border: 2px solid {p.disabled_text};
    background: {p.bg}; }}
QRadioButton::indicator:checked {{ border: 2px solid {p.accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
    stop:0 {p.accent}, stop:0.5 {p.accent}, stop:0.62 {p.bg}, stop:1 {p.bg}); }}
QCheckBox::indicator, QListWidget::indicator {{ width: 14px; height: 14px; border-radius: 4px;
    border: 2px solid {p.disabled_text}; background: {p.bg}; }}
QCheckBox::indicator:checked, QListWidget::indicator:checked {{ background: {p.accent}; border-color: {p.accent}; }}
QListWidget::indicator:disabled {{ border-color: {p.border}; }}
"""


def _containers(p: Palette) -> str:
    return f"""
QWidget {{ color: {p.text}; font-family: {FONT}; font-size: 10pt; }}
QMainWindow, QDialog, QMessageBox, QInputDialog, QWidget#content {{ background: {p.bg}; }}
QToolTip {{ background: {p.panel}; color: {p.text}; border: 1px solid {p.border}; padding: 6px; }}
QScrollArea {{ background: transparent; border: 0; }}
QFrame#card {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 12px; }}
QFrame#header {{ background: {p.header}; border-bottom: 1px solid {p.border}; }}
QFrame#banner {{ background: {p.bad_soft}; border: 1px solid {p.bad_border}; border-radius: 10px; }}
QFrame#issueCard {{ background: {p.bg}; border: 1px solid {p.border}; border-radius: 10px; }}
QFrame#infoBox {{ background: {p.bg}; border: 1px solid {p.border}; border-radius: 8px; }}
QTableWidget {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 8px; gridline-color: {p.line};
    alternate-background-color: {p.panel}; }}
QTableWidget::item {{ padding: 6px; border-bottom: 1px solid {p.line}; }}
QTableWidget::item:selected {{ background: {p.accent_soft}; color: {p.text}; }}
QHeaderView::section {{ background: {p.table_head}; color: {p.muted}; border: 0; padding: 8px; font-weight: 600; }}
QPlainTextEdit {{ background: {p.console}; border: 0; color: {p.text2}; font-family: {MONO}; font-size: 9pt; }}
QListWidget {{ background: {p.bg}; border: 1px solid {p.border}; border-radius: 8px; }}
QListWidget::item {{ padding: 8px; }}
QTabWidget::pane {{ border: 0; background: {p.bg}; }}
QTabWidget::tab-bar {{ left: 16px; }}
QTabBar {{ background: transparent; border: 0; }}
QTabBar::tab {{ background: transparent; color: {p.muted}; padding: 10px 22px; margin-left: 8px;
    border: 0; border-bottom: 3px solid transparent; font-weight: 600; margin-top: 6px; }}
QTabBar::tab:hover {{ color: {p.text}; }}
QTabBar::tab:selected {{ color: {p.text}; border-bottom: 3px solid {p.accent}; }}
QSplitter::handle {{ background: transparent; height: 12px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {p.scroll}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {p.scroll}; border-radius: 5px; min-width: 30px; }}
"""


def build_style(p: Palette) -> str:
    """Full Qt style sheet for a palette."""
    return _containers(p) + _labels(p) + _buttons(p) + _inputs(p)


STYLE = build_style(DARK)
