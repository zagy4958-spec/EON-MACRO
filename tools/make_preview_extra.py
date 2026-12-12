"""Dev helper: extra screenshots (settings bottom, dialogs)."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

BASE = Path(tempfile.mkdtemp(prefix="eon-preview-extra-"))
os.environ["EON_DATA_DIR"] = str(BASE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QScrollArea  # noqa: E402

from eon.models import Action, Macro  # noqa: E402
from eon.storage import MacroStore  # noqa: E402
from eon.theme import GLOBAL_QSS, font  # noqa: E402
from eon.ui.dialogs import ConfirmDialog, InfoDialog, RenameDialog  # noqa: E402
from eon.ui.window import MainWindow  # noqa: E402

out = Path(__file__).resolve().parents[1] / "preview"


def main() -> None:
    store = MacroStore()
    store.save(Macro(id="demo0", name="Daily invoice export", created=__import__("datetime").datetime.now().isoformat(timespec="seconds"), duration=42.8,
                     actions=[Action(i * 0.2, "move", {"x": 400 + i, "y": 300 + i}) for i in range(50)]))
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(font(13))
    app.setStyleSheet(GLOBAL_QSS)
    window = MainWindow()
    window.resize(1240, 820)
    window.show()
    QTest.qWait(150)

    window.navigate("settings", force=True)
    QTest.qWait(420)
    scroll = window.settings_page.findChild(QScrollArea)
    scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
    QTest.qWait(200)
    window.grab().save(str(out / "settings-bottom.png"))

    d1 = RenameDialog(window, "Daily invoice export")
    d1.show()
    QTest.qWait(120)
    d1.grab().save(str(out / "dialog-rename.png"))
    d1.close()

    d2 = ConfirmDialog(window, "Delete macro?", "“Daily invoice export” will be permanently removed. This can't be undone.", "Delete")
    d2.show()
    QTest.qWait(120)
    d2.grab().save(str(out / "dialog-confirm.png"))
    d2.close()

    d3 = InfoDialog(window, "Import finished", "3 macros were imported. 1 action needed translation from macOS shortcuts.")
    d3.show()
    QTest.qWait(120)
    d3.grab().save(str(out / "dialog-info.png"))
    d3.close()
    print("extra previews written", out)


if __name__ == "__main__":
    main()
