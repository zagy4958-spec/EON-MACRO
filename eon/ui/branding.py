"""EON brand mark drawn programmatically (no external assets needed)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)


def logo_pixmap(size: int, radius_ratio: float = 0.29) -> QPixmap:
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(dpr, dpr)

    rect = QRectF(0, 0, size, size)
    radius = size * radius_ratio
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)

    grad = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    grad.setColorAt(0.0, QColor("#9C8DFF"))
    grad.setColorAt(0.55, QColor("#7C6BFF"))
    grad.setColorAt(1.0, QColor("#4F7BFF"))
    p.fillPath(path, grad)

    # top sheen
    sheen = QLinearGradient(QPointF(0, 0), QPointF(0, size * 0.6))
    sheen.setColorAt(0.0, QColor(255, 255, 255, 38))
    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(path, sheen)

    p.setPen(QPen(QColor(255, 255, 255, 46), max(1.0, size * 0.02)))
    p.drawPath(path)

    # stylised E glyph
    white = QColor(255, 255, 255, 245)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(white)
    stem_x = size * 0.30
    stem_w = size * 0.105
    top = size * 0.285
    height = size * 0.43
    bar_h = size * 0.088
    r = bar_h / 2
    p.drawRoundedRect(QRectF(stem_x, top, stem_w, height), stem_w / 2, stem_w / 2)
    p.drawRoundedRect(QRectF(stem_x, top, size * 0.40, bar_h), r, r)
    p.drawRoundedRect(QRectF(stem_x, top + (height - bar_h) / 2, size * 0.34, bar_h), r, r)
    p.drawRoundedRect(QRectF(stem_x, top + height - bar_h, size * 0.40, bar_h), r, r)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(logo_pixmap(size))
    return icon


def tray_pixmap(size: int = 32) -> QPixmap:
    return logo_pixmap(size)
