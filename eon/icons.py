"""Crisp, theme-tinted SVG icons rendered at device pixel ratio."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .theme import C

# Lucide-style 24x24 stroke icons. {c} is replaced with the requested colour.
_SVG: dict[str, str] = {
    "grid": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/>'
            '<rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "library": '<path d="M12 3 21 8l-9 5-9-5 9-5Z"/><path d="M3 12l9 5 9-5"/><path d="M3 16l9 5 9-5"/>',
    "sliders": '<path d="M4 7h10"/><path d="M18 7h2"/><circle cx="16" cy="7" r="2"/>'
               '<path d="M4 17h4"/><path d="M12 17h8"/><circle cx="10" cy="17" r="2"/>',
    "record": '<circle cx="12" cy="12" r="6.5" fill="{c}" stroke="none"/>',
    "play": '<path d="M8 5.5v13l11-6.5-11-6.5Z" fill="{c}" stroke="none"/>',
    "pause": '<rect x="7" y="5" width="3.6" height="14" rx="1.4" fill="{c}" stroke="none"/>'
             '<rect x="13.4" y="5" width="3.6" height="14" rx="1.4" fill="{c}" stroke="none"/>',
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="2.2" fill="{c}" stroke="none"/>',
    "plus": '<path d="M12 5v14"/><path d="M5 12h14"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "edit": '<path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3Z"/><path d="m14.5 6.5 3 3"/>',
    "copy": '<rect x="9" y="9" width="11" height="11" rx="2.4"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/>',
    "trash": '<path d="M4 7h16"/><path d="M9 7V5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5v2"/>'
             '<path d="M6.5 7l.8 12a2 2 0 0 0 2 1.9h5.4a2 2 0 0 0 2-1.9L17.5 7"/>'
             '<path d="M10.5 11v6"/><path d="M13.5 11v6"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "bolt": '<path d="M13.5 2.5 4.5 13.5H11l-.5 8 9-11H13l.5-8Z"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2.4"/><path d="M6 10h.01"/>'
                '<path d="M10 10h.01"/><path d="M14 10h.01"/><path d="M18 10h.01"/>'
                '<path d="M8 14h8"/>',
    "mouse": '<rect x="6.5" y="2.8" width="11" height="18.4" rx="5.5"/><path d="M12 6.5v3.4"/>',
    "check": '<path d="m4.5 12.5 5 5 10-11"/>',
    "x": '<path d="M6 6l12 12"/><path d="M18 6 6 18"/>',
    "restore": '<rect x="4" y="8" width="12" height="12" rx="2"/><path d="M8 8V6a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2"/>',
    "minus": '<path d="M5 12h14"/>',
    "square": '<rect x="6" y="6" width="12" height="12" rx="2"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-right": '<path d="m9 6 6 6-6 6"/>',
    "repeat": '<path d="m17 2 4 4-4 4"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/>'
              '<path d="m7 22-4-4 4-4"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>',
    "sparkle": '<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9L12 17.5l-1.9-5.1L5 10.5l5.1-1.9L12 3.5Z"/>'
               '<path d="M18.5 16.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7.7-1.8Z"/>',
    "folder": '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H9l2 2.2h7.5A2.5 2.5 0 0 1 21 9.7v7.8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5v-10Z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12.5 9 5 9-5"/>',
    "arrow-up-right": '<path d="M7 17 17 7"/><path d="M8 7h9v9"/>',
    "gauge": '<path d="M4.5 18a9 9 0 1 1 15 0"/><path d="m12 13 4-4"/><circle cx="12" cy="14" r="1.4" fill="{c}" stroke="none"/>',
    "dot": '<circle cx="12" cy="12" r="4" fill="{c}" stroke="none"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5"/><path d="M12 7.8h.01"/>',
    "download": '<path d="M12 3.5v11"/><path d="m7.5 10 4.5 4.5 4.5-4.5"/><path d="M4.5 19.5h15"/>',
    "monitor": '<rect x="2.8" y="4" width="18.4" height="12.5" rx="2.2"/><path d="M9 20h6"/><path d="M12 16.5V20"/>',
    "dots": '<circle cx="12" cy="5.2" r="1.4" fill="{c}" stroke="none"/><circle cx="12" cy="12" r="1.4" fill="{c}" stroke="none"/><circle cx="12" cy="18.8" r="1.4" fill="{c}" stroke="none"/>',
    "upload": '<path d="M12 16.5v-13"/><path d="m7.5 8 4.5-4.5L16.5 8"/><path d="M4.5 19.5h15"/>',
    "save": '<path d="M5 4h11l4 4v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1Z"/><path d="M8 4v5h7V4"/><path d="M8 21v-6h8v6"/>',
}

_cache: dict[tuple[str, str, int, int], QPixmap] = {}


def pixmap(name: str, color: str | QColor = C.TEXT_DIM, size: int = 20, dpr: int = 2) -> QPixmap:
    if isinstance(color, QColor):
        # SVG cannot read Qt's #AARRGGBB form, so opaque colours use #RRGGBB.
        color = color.name() if color.alpha() == 255 else (
            f"rgba({color.red()},{color.green()},{color.blue()},{color.alphaF():.3f})")
    key = (name, color, size, dpr)
    cached = _cache.get(key)
    if cached is not None:
        return cached
    body = _SVG[name].replace("{c}", color)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</svg>"
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * dpr, size * dpr))
    painter.end()
    pm.setDevicePixelRatio(dpr)
    _cache[key] = pm
    return pm


def icon(name: str, color: str = C.TEXT_DIM, size: int = 20) -> QIcon:
    return QIcon(pixmap(name, color, size))
