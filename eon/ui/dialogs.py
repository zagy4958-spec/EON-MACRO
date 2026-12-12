"""Frameless, dark modal dialogs used across EON."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from ..theme import C, display_font, font
from .widgets import AnimatedButton, Divider


class _Sheet(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sheet")
        self.setStyleSheet(
            f"#sheet {{ background: {C.SURFACE_2}; border: 1px solid #2A2E38; border-radius: 16px; }}"
        )
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(46)
        shadow.setOffset(0, 14)
        shadow.setColor(QColor(0, 0, 0, 170))
        self.setGraphicsEffect(shadow)


class BaseDialog(QDialog):
    def __init__(self, parent: QWidget | None, title: str, message: str = "") -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        self.sheet = _Sheet()
        outer.addWidget(self.sheet)
        layout = QVBoxLayout(self.sheet)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(0)
        self.title_label = QLabel(title)
        self.title_label.setFont(display_font(16, QFont.Weight.DemiBold))
        self.title_label.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        layout.addWidget(self.title_label)
        if message:
            layout.addSpacing(8)
            msg = QLabel(message)
            msg.setFont(font(12))
            msg.setWordWrap(True)
            msg.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
            layout.addWidget(msg)
        layout.addSpacing(16)
        self.body = layout

    def add_buttons(self, confirm_text: str, danger: bool = False,
                    cancel_text: str | None = "Cancel") -> AnimatedButton:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        if cancel_text:
            cancel = AnimatedButton(cancel_text, kind="secondary", height=36, font_size=12)
            cancel.clicked.connect(self.reject)
            row.addWidget(cancel)
        confirm = AnimatedButton(confirm_text, kind="danger-solid" if danger else "primary",
                                height=36, font_size=12)
        confirm.clicked.connect(self.accept)
        row.addWidget(confirm)
        self.body.addLayout(row)
        return confirm

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)


class ConfirmDialog(BaseDialog):
    def __init__(self, parent: QWidget | None, title: str, message: str,
                 confirm_text: str = "Delete", danger: bool = True) -> None:
        super().__init__(parent, title, message)
        self.setFixedWidth(420)
        self.add_buttons(confirm_text, danger=danger)


class RenameDialog(BaseDialog):
    def __init__(self, parent: QWidget | None, current: str) -> None:
        super().__init__(parent, "Rename macro", "Give this recording a name you'll recognise.")
        self.setFixedWidth(430)
        self.edit = QLineEdit(current)
        self.edit.setFixedHeight(40)
        self.edit.setMaxLength(80)
        self.edit.selectAll()
        self.body.addWidget(self.edit)
        self.body.addSpacing(16)
        self.add_buttons("Save")
        self.edit.returnPressed.connect(self.accept)
        self.edit.setFocus()

    def value(self) -> str:
        return self.edit.text().strip()


class InfoDialog(BaseDialog):
    def __init__(self, parent: QWidget | None, title: str, message: str) -> None:
        super().__init__(parent, title, message)
        self.setFixedWidth(460)
        self.add_buttons("Got it", cancel_text=None)
