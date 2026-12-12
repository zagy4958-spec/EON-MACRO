"""EON application bootstrap."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .engine.winutil import IS_WINDOWS, set_precise_timer
from .theme import GLOBAL_QSS, font
from .ui.branding import app_icon
from .ui.window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("EON")
    app.setApplicationDisplayName("EON")
    app.setOrganizationName("EON")
    app.setStyle("Fusion")
    app.setFont(font(13))
    app.setStyleSheet(GLOBAL_QSS)
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)

    if IS_WINDOWS:
        set_precise_timer(True)

    window = MainWindow()
    window.show()

    code = app.exec()
    if IS_WINDOWS:
        set_precise_timer(False)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
