"""EON design system: palette, typography helpers and global stylesheet."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont

ASSETS = Path(__file__).resolve().parent / "assets"


class C:
    """Core colour tokens for the EON dark theme."""

    BASE = "#08090C"
    SIDEBAR = "#0B0C10"
    SURFACE = "#101218"
    SURFACE_2 = "#14161D"
    SURFACE_3 = "#191C24"
    HOVER = "#1D2029"

    BORDER = "#23262F"
    BORDER_SOFT = "#1A1D24"

    TEXT = "#F3F4F7"
    TEXT_DIM = "#9AA1AE"
    TEXT_FAINT = "#656C7A"

    ACCENT = "#7C6BFF"
    ACCENT_LIGHT = "#9C8DFF"
    ACCENT_DEEP = "#5A49E8"
    BLUE = "#5B8DFF"

    RED = "#FF4D5F"
    RED_LIGHT = "#FF7A87"
    RED_DEEP = "#E02F42"

    GREEN = "#3DDC97"
    AMBER = "#FFB454"


def qcolor(value: str, alpha: float | None = None) -> QColor:
    c = QColor(value)
    if alpha is not None:
        c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def mix(a: str | QColor, b: str | QColor, t: float) -> QColor:
    """Linear blend between two colours, t in 0..1."""
    ca = QColor(a)
    cb = QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor(
        int(ca.red() + (cb.red() - ca.red()) * t),
        int(ca.green() + (cb.green() - ca.green()) * t),
        int(ca.blue() + (cb.blue() - ca.blue()) * t),
        int(ca.alpha() + (cb.alpha() - ca.alpha()) * t),
    )


def font(size: int, weight: QFont.Weight = QFont.Weight.Normal, mono: bool = False) -> QFont:
    f = QFont()
    if mono:
        f.setFamilies(["Cascadia Mono", "JetBrains Mono", "Consolas", "Roboto Mono", "DejaVu Sans Mono"])
    else:
        f.setFamilies(["Segoe UI Variable Text", "Segoe UI", "Inter", "Lato", "DejaVu Sans"])
    f.setPixelSize(max(1, int(round(size))))
    f.setWeight(weight)
    return f


def display_font(size: int, weight: QFont.Weight = QFont.Weight.DemiBold) -> QFont:
    f = font(size, weight)
    f.setFamilies(["Segoe UI Variable Display", "Segoe UI", "Inter", "Lato", "DejaVu Sans"])
    f.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 98)
    return f


GLOBAL_QSS = f"""
* {{
    outline: none;
}}
QWidget {{
    color: {C.TEXT};
    background: transparent;
}}
QToolTip {{
    background-color: {C.SURFACE_3};
    color: {C.TEXT};
    border: 1px solid {C.BORDER};
    border-radius: 8px;
    padding: 6px 9px;
    font-size: 12px;
}}
QLineEdit {{
    background: {C.SURFACE_2};
    border: 1px solid {C.BORDER};
    border-radius: 10px;
    padding: 0 12px;
    color: {C.TEXT};
    selection-background-color: {C.ACCENT};
    selection-color: white;
    font-size: 13px;
}}
QLineEdit:hover {{
    border-color: #2E323D;
}}
QLineEdit:focus {{
    border-color: {C.ACCENT};
    background: {C.SURFACE_3};
}}
QComboBox {{
    background: {C.SURFACE_2};
    border: 1px solid {C.BORDER};
    border-radius: 9px;
    padding: 0 10px;
    color: {C.TEXT};
    font-size: 12px;
    min-height: 30px;
}}
QComboBox:hover {{
    border-color: #333846;
    background: {C.SURFACE_3};
}}
QComboBox::drop-down {{
    border: none;
    width: 26px;
}}
QComboBox::down-arrow {{
    image: url("{ASSETS.as_posix()}/chevron-down.svg");
    width: 12px;
    height: 12px;
}}
QComboBox QAbstractItemView {{
    background: {C.SURFACE_3};
    border: 1px solid {C.BORDER};
    border-radius: 10px;
    padding: 5px;
    color: {C.TEXT};
    selection-background-color: {C.ACCENT};
    selection-color: white;
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    min-height: 26px;
    padding-left: 8px;
    border-radius: 6px;
}}
QSpinBox, QDoubleSpinBox {{
    background: {C.SURFACE_2};
    border: 1px solid {C.BORDER};
    border-radius: 9px;
    padding: 0 8px;
    font-size: 12px;
    selection-background-color: {C.ACCENT};
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {C.ACCENT};
}}
QSpinBox:disabled, QDoubleSpinBox:disabled {{
    color: {C.TEXT_FAINT};
    background: transparent;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
}}
QScrollBar::handle:vertical {{
    background: #2A2E38;
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{
    background: #3A3F4C;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QMenu {{
    background: {C.SURFACE_3};
    border: 1px solid {C.BORDER};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 22px 7px 12px;
    border-radius: 6px;
    color: {C.TEXT};
    font-size: 12px;
}}
QMenu::item:selected {{
    background: {C.HOVER};
}}
"""
