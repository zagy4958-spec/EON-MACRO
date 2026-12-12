#!/bin/bash
# Build EON for Linux (X11 recommended). Run from the project root: ./build_linux.sh
set -e
cd "$(dirname "$0")"
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-dev.txt
python3 tools/make_icons.py
python3 -m PyInstaller --noconfirm --clean EON.spec
echo "Build complete: dist/EON"
