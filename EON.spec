# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build definition for EON (Windows, macOS, Linux)."""
from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH)
if sys.platform == "win32":
    ICON = ROOT / "eon" / "assets" / "eon.ico"
elif sys.platform == "darwin":
    ICON = ROOT / "eon" / "assets" / "eon.icns"
else:
    ICON = None
if ICON is not None and not ICON.exists():
    ICON = None

hiddenimports = collect_submodules("pynput")

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ROOT / "eon" / "assets"), "eon/assets")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pydoc", "test"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="EON",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON) if ICON else None,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="EON.app",
        icon=str(ICON) if ICON else None,
        bundle_identifier="com.eon.macrorecorder",
        info_plist={
            "CFBundleDisplayName": "EON",
            "CFBundleShortVersionString": "1.1.0",
            "CFBundleVersion": "1",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "12.0",
        },
    )
