"""Generate packaged app icons from the programmatic EON mark."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image
from PySide6.QtGui import QGuiApplication

from eon.ui.branding import logo_pixmap

ASSETS = Path(__file__).resolve().parents[1] / "eon" / "assets"


def main() -> None:
    app = QGuiApplication([])
    ASSETS.mkdir(parents=True, exist_ok=True)
    master = ASSETS / "eon-1024.png"
    logo_pixmap(1024).save(str(master), "PNG")
    image = Image.open(master).convert("RGBA")
    image.save(ASSETS / "eon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    logo_pixmap(512).save(str(ASSETS / "eon.icns"), "ICNS")
    print("icons written to", ASSETS, "qt app", bool(app))


if __name__ == "__main__":
    main()
