@echo off
REM Build EON for Windows 10/11. Run from the project root.
setlocal
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python tools\make_icons.py
python -m PyInstaller --noconfirm --clean EON.spec
echo.
echo Build complete: dist\EON.exe
endlocal
