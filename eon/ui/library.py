"""Macro library with search, import/export and per-macro actions."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetrics, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import Macro, format_duration, format_key_count, format_relative
from ..theme import C, display_font, font, qcolor
from .widgets import AnimatedButton, Card, Divider, IconButton, elide, label

if TYPE_CHECKING:  # pragma: no cover
    from .window import MainWindow

DUR_W = 96
ACT_W = 96
CREATED_W = 112
BTN_W = 78
ROW_H = 54
NARROW = 560


class MacroRow(QWidget):
    open = Signal(str)
    play = Signal(str)
    rename = Signal(str)
    duplicate = Signal(str)
    export = Signal(str)
    delete = Signal(str)

    def __init__(self, macro: Macro, selected: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.macro = macro
        self.selected = selected
        self._hover = False
        self.setFixedHeight(ROW_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.play_btn = IconButton("play", size=30, icon_size=13, kind="soft", tooltip="Play")
        self.more_btn = IconButton("dots", size=30, icon_size=16, kind="ghost", tooltip="More actions")
        self.play_btn.clicked.connect(lambda: self.play.emit(self.macro.id))
        self.more_btn.clicked.connect(self._show_menu)
        for btn in (self.play_btn, self.more_btn):
            btn.setParent(self)
        self._place_buttons()

    def _place_buttons(self) -> None:
        y = (self.height() - 30) // 2
        self.more_btn.move(self.width() - 38, y)
        self.play_btn.move(self.width() - 72, y)

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._place_buttons()
        super().resizeEvent(event)

    def _show_menu(self) -> None:
        menu = QMenu(self)
        from ..icons import icon

        for text, name, signal in (
            ("Rename", "edit", self.rename),
            ("Duplicate", "copy", self.duplicate),
            ("Export…", "download", self.export),
        ):
            action = QAction(icon(name, C.TEXT_DIM, 16), text, menu)
            action.triggered.connect(lambda _=False, s=signal: s.emit(self.macro.id))
            menu.addAction(action)
        menu.addSeparator()
        delete = QAction(icon("trash", C.RED_LIGHT, 16), "Delete", menu)
        delete.triggered.connect(lambda: self.delete.emit(self.macro.id))
        menu.addAction(delete)
        menu.exec(self.more_btn.mapToGlobal(QPoint(0, self.more_btn.height() + 6)))

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.open.emit(self.macro.id)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.play.emit(self.macro.id)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(2, 1, self.width() - 4, self.height() - 2)
        if self.selected:
            p.setPen(QPen(qcolor(C.ACCENT, 0.18), 1))
            p.setBrush(qcolor(C.ACCENT, 0.07))
            p.drawRoundedRect(rect, 11, 11)
        elif self._hover:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 8))
            p.drawRoundedRect(rect, 11, 11)

        icon_rect = QRectF(12, (self.height() - 34) / 2, 34, 34)
        p.setPen(QPen(QColor("#282C36"), 1))
        p.setBrush(QColor(C.SURFACE_3))
        p.drawRoundedRect(icon_rect, 10, 10)
        from ..icons import pixmap

        p.drawPixmap(QPointF(21, icon_rect.top() + 9), pixmap("bolt", C.ACCENT_LIGHT, 16))

        right = self.width() - BTN_W - 4
        x_created = right - CREATED_W
        x_actions = x_created - ACT_W
        x_duration = x_actions - DUR_W
        narrow = self.width() < NARROW
        if narrow:
            x_duration = right - DUR_W
        name_w = max(40, x_duration - 58)

        name_font = font(13, QFont.Weight.DemiBold)
        p.setFont(name_font)
        p.setPen(QColor(C.TEXT))
        name = elide(self.macro.name, name_font, name_w)
        sub = "Currently selected" if self.selected else ""
        name_y = 13 if sub else (self.height() - 20) / 2
        p.drawText(QRectF(56, name_y, name_w, 20),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), name)
        if sub:
            p.setFont(font(10.5))
            p.setPen(qcolor(C.ACCENT_LIGHT, 0.9))
            p.drawText(QRectF(56, 32, name_w, 17),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), sub)

        p.setFont(font(11.5, QFont.Weight.Medium, mono=True))
        p.setPen(QColor(C.TEXT_DIM))
        p.drawText(QRectF(x_duration, 0, DUR_W - 12, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                   format_duration(self.macro.duration, False))
        if narrow:
            p.end()
            return
        p.setFont(font(11.5, QFont.Weight.Medium))
        p.setPen(QColor(C.TEXT_DIM))
        p.drawText(QRectF(x_actions, 0, ACT_W - 12, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                   f"{self.macro.action_count:,}")
        p.setFont(font(11.5))
        p.setPen(QColor(C.TEXT_FAINT))
        p.drawText(QRectF(x_created, 0, CREATED_W - 12, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                   format_relative(self.macro.created))
        p.end()


class _HeaderRow(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(32)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setFont(font(9, QFont.Weight.DemiBold))
        p.setPen(QColor(C.TEXT_FAINT))
        p.drawText(QRectF(56, 0, 180, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), "NAME")
        right = self.width() - BTN_W - 4
        x_created = right - CREATED_W
        x_actions = x_created - ACT_W
        x_duration = x_actions - DUR_W
        columns = ((x_duration, DUR_W, "DURATION"), (x_actions, ACT_W, "ACTIONS"),
                   (x_created, CREATED_W, "CREATED"))
        if self.width() < NARROW:
            columns = ((right - DUR_W, DUR_W, "DURATION"),)
        for x, w, text in columns:
            p.drawText(QRectF(x, 0, w - 12, self.height()),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
        p.end()


class Library(QWidget):
    def __init__(self, app: "MainWindow", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.app = app
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 8, 20, 18)
        root.setSpacing(12)

        self.header = header = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        titles = QVBoxLayout()
        titles.setSpacing(3)
        title = QLabel("Macro library")
        title.setFont(display_font(25, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        self.subtitle = QLabel("Saved on this computer")
        self.subtitle.setFont(font(12))
        self.subtitle.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        titles.addWidget(title)
        titles.addWidget(self.subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        controls = QHBoxLayout()

        from ..icons import pixmap

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search macros")
        self.search.setFixedHeight(34)
        self.search.setMinimumWidth(110)
        self.search.setMaximumWidth(220)
        self.search.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.search.addAction(QIcon(pixmap("search", C.TEXT_FAINT, 15)),
                              QLineEdit.ActionPosition.LeadingPosition)
        self.search.textChanged.connect(lambda _: self.refresh())
        controls.addWidget(self.search, 1, Qt.AlignmentFlag.AlignVCenter)

        self.import_btn = AnimatedButton("Import", "upload", kind="secondary", height=36, font_size=12)
        self.import_btn.clicked.connect(self.app.import_macro)
        controls.addWidget(self.import_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.record_btn = AnimatedButton("New recording", "record", kind="primary", height=36, font_size=12)
        self.record_btn.clicked.connect(self._start_recording)
        controls.addWidget(self.record_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addLayout(controls)
        root.addLayout(header)

        card = Card(radius=16)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(0)
        layout.addWidget(_HeaderRow())
        layout.addWidget(Divider())

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rows_host = QWidget()
        self.rows = QVBoxLayout(self.rows_host)
        self.rows.setContentsMargins(0, 2, 0, 0)
        self.rows.setSpacing(2)
        self.rows.addStretch(1)
        self.scroll.setWidget(self.rows_host)
        layout.addWidget(self.scroll, 1)

        self.empty = QWidget()
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.setContentsMargins(0, 40, 0, 40)
        empty_layout.setSpacing(6)
        empty_layout.addStretch(1)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(pixmap("layers", C.TEXT_FAINT, 34))
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(icon_lbl)
        empty_layout.addSpacing(6)
        self.empty_title = QLabel("No macros yet")
        self.empty_title.setFont(display_font(16, QFont.Weight.DemiBold))
        self.empty_title.setStyleSheet(f"color: {C.TEXT}; background: transparent;")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_title)
        self.empty_sub = QLabel("Record your first macro and it will show up here.")
        self.empty_sub.setFont(font(11.5))
        self.empty_sub.setStyleSheet(f"color: {C.TEXT_FAINT}; background: transparent;")
        self.empty_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_sub)
        empty_layout.addSpacing(10)
        cta_row = QHBoxLayout()
        cta_row.addStretch(1)
        self.empty_cta = AnimatedButton("Start recording", "record", kind="primary", height=38, font_size=12)
        self.empty_cta.clicked.connect(self._start_recording)
        cta_row.addWidget(self.empty_cta)
        cta_row.addStretch(1)
        empty_layout.addLayout(cta_row)
        empty_layout.addStretch(1)
        layout.addWidget(self.empty, 1)
        self.empty.hide()

        root.addWidget(card, 1)

    def _start_recording(self) -> None:
        self.app.navigate("dashboard")
        self.app.start_recording()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        direction = (QBoxLayout.Direction.LeftToRight if self.width() >= 660
                     else QBoxLayout.Direction.TopToBottom)
        if self.header.direction() != direction:
            self.header.setDirection(direction)

    def refresh(self) -> None:
        while self.rows.count() > 1:
            item = self.rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        query = self.search.text().strip().lower()
        macros = [m for m in self.app.macros if query in m.name.lower()] if query else list(self.app.macros)
        total = len(self.app.macros)
        self.subtitle.setText(f"{total} macro{'s' if total != 1 else ''} · saved locally")
        self.empty.setVisible(not macros)
        self.scroll.setVisible(bool(macros))
        if not macros:
            if query and total:
                self.empty_title.setText("No matches")
                self.empty_sub.setText(f"No macro matches “{self.search.text().strip()}”.")
                self.empty_cta.setVisible(False)
            else:
                self.empty_title.setText("No macros yet")
                self.empty_sub.setText("Record your first macro and it will show up here.")
                self.empty_cta.setVisible(True)
        for macro in macros:
            row = MacroRow(macro, selected=macro.id == self.app.current_id)
            row.open.connect(self.app.select_macro)
            row.play.connect(self.app.play_macro_id)
            row.rename.connect(self.app.rename_macro)
            row.duplicate.connect(self.app.duplicate_macro)
            row.export.connect(self.app.export_macro)
            row.delete.connect(self.app.delete_macro)
            self.rows.insertWidget(self.rows.count() - 1, row)
