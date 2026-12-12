# EON — Desktop Macro Recorder

EON is a premium, local-first macro recorder for Windows, macOS and Linux. It captures mouse movement, clicks, scrolling and keyboard input with accurate timing, then replays them smoothly at adjustable speed with finite or infinite looping. The interface is a custom-painted dark UI built with PySide6: frameless window, rounded surfaces, subtle gradients, animated controls and a system-tray presence.

![EON dashboard](preview/dashboard.png)

## Highlights

- **Recording** — mouse movement, left/right/middle clicks, scroll wheel, key presses and releases, with millisecond timestamps and pause/resume.
- **Playback** — play, pause, resume, stop, 0.5×–3× speed, repeat count, infinite loop, start delay and interruptible timing.
- **Auto clicker** — left, right or middle; single, double or hold; 1 CPS up to about 1,000 CPS; click count or time limits; presets. It can run while recording (saved as one compact repeat step or as every click). Clicks pause while the pointer is over EON.
- **Compact window** — opens at 900×600, resizes down to 650×450, remembers its place, with Compact mode and an always-on-top Mini mode.
- **Macro library** — save, rename, duplicate, delete, search, import and export recordings. Macros are plain JSON files stored locally.
- **Global hotkeys** — sixteen configurable actions, click-to-capture key combinations, conflict detection, reset-to-default, emergency stop, and operation while minimised to the tray.
- **Portable macros** — `.eon.json` exports carry the action sequence, timing and playback settings. Ctrl/Command modifiers are translated between macOS and other platforms on import/export; unsupported key codes produce a clear warning.
- **Premium interface** — custom window chrome, animated record control, live activity timeline, toasts, modal dialogs and consistent typography.
- **Private by design** — no accounts, telemetry or network access. Everything stays in the local data folder.

| Macro library | Settings |
| --- | --- |
| ![Macro library](preview/library.png) | ![Settings](preview/settings.png) |

## Quick start (from source)

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Global capture relies on [pynput](https://pypi.org/project/pynput/). If it is unavailable, EON still opens and explains the problem instead of failing silently.

## Default shortcuts

| Action | Default | Action | Default |
| --- | --- | --- | --- |
| Start recording | `F9` | Stop playback | `F12` |
| Pause recording | `Ctrl + F9` | Next macro | `Ctrl + →` |
| Resume recording | `Ctrl + F10` | Previous macro | `Ctrl + ←` |
| Stop and save recording | `F10` | Loop forever | `Ctrl + F12` |
| Play selected macro | `F11` | Emergency stop all | `Ctrl + Alt + S` |
| Pause / resume playback | `Ctrl + F11` | Toggle auto clicker | `F6` |
| Start auto clicker | `Ctrl + F6` | Stop auto clicker | `F7` |
| Faster clicking | `F8` | Slower clicking | `Ctrl + F8` |

Every shortcut can be reassigned in **Settings → Global hotkeys**. Click a shortcut field, press the combination, and EON confirms the save. Conflicts are rejected, and `Esc` cancels capture. Bare letter, number and navigation keys are rejected as global shortcuts so ordinary typing is never intercepted; function keys and modified combinations are allowed.

## Building desktop apps

PyInstaller definitions and per-platform scripts are included. The app icon is generated from the same vector mark used in the UI.

| Platform | Command | Output |
| --- | --- | --- |
| Windows 10/11 | `build_windows.bat` | `dist\EON.exe` |
| macOS 12+ | `./build_macos.command` | `dist/EON.app` |
| Linux | `./build_linux.sh` | `dist/EON` |

Each script installs `requirements-dev.txt`, regenerates icons and runs `EON.spec`. The GitHub Actions workflow in `.github/workflows/build.yml` builds all three artifacts on pushes, tags and manual dispatch.

## Platform support — read this before distributing

EON uses one shared Python/Qt codebase with platform abstraction for input hooks, timing and permissions. The table below distinguishes what is implemented from what has actually been verified.

| Platform | Status | Notes |
| --- | --- | --- |
| **Windows 10/11** | Primary target · implemented, not verified on physical hardware in this build | Win32 global hooks via pynput, foreground-window filtering, 1 ms timer resolution during playback, system tray. |
| **macOS 12+** | Implemented, unverified on hardware | Requires **Accessibility** and **Input Monitoring** permission for EON. Command maps to the portable `meta` token. |
| **Linux (X11)** | Implemented, unverified on a physical desktop | Global hooks depend on X11. Core logic and UI were exercised headlessly. |
| **Linux (Wayland)** | Limited / may not work | Compositors commonly block global input capture and injection. Use an X11 session for reliable recording and playback. |
| **ChromeOS** | Not supported for global capture today | The Linux build can run inside Crostini on supported devices, but container input isolation normally prevents system-wide hooks. No dedicated ChromeOS build is provided. |

**Honest verification statement:** this repository was built and tested in a headless Linux environment. The complete UI was rendered and visually inspected, and the model, storage, import/export translation, hotkey matching, recorder timing math and playback scheduler were exercised by an automated self-test. **No physical Windows, macOS, Linux desktop or ChromeOS device was available, so system-level input capture, permission prompts, tray behaviour and installed-app packaging have not been verified on real hardware.** Do not claim a platform is tested until you have run it there. See [PLATFORM_SUPPORT.md](PLATFORM_SUPPORT.md) for setup, permissions and known limitations.

## Data and portability

| Item | Location |
| --- | --- |
| Windows data folder | `%APPDATA%\EON` |
| macOS / Linux data folder | `~/.eon` |
| Macros | `macros/<id>.json` |
| Settings and hotkeys | `settings.json` |
| Override for testing | `EON_DATA_DIR` environment variable |

Macro exports use the `eon.macro` format with a version field, source platform, playback settings and the full action list. Imports validate the file, generate a new local ID, rename duplicates with a numeric suffix, translate Ctrl/Command where appropriate and warn about platform-specific virtual-key codes or unknown actions. Playback settings from the file are applied on import.

## Architecture

```
main.py                  Entry point
eon/
  main.py                QApplication bootstrap
  theme.py               Palette, typography, global stylesheet
  icons.py               Inline SVG icon set with tinted pixmap cache
  models.py              Action / Macro data model and formatters
  storage.py             Per-macro JSON persistence and CRUD
  settings.py            Persistent settings and default hotkeys
  combo.py               Canonical shortcut parsing and normalisation
  macro_io.py            Portable export/import with key translation
  engine/
    recorder.py          pynput global recorder with filtering and pause math
    player.py            Threaded, absolute-time playback scheduler
    hotkeys.py           Single global listener with debounce and matching
    keys.py              Cross-platform key token serialisation
    winutil.py           Win32 foreground checks and timer resolution
  ui/
    window.py            Frameless shell, orchestration, tray, import/export
    chrome.py            Sidebar, title bar, resize grip
    dashboard.py         Record/play controls, timeline, recent macros
    library.py           Searchable macro list and per-macro actions
    settings_page.py     Hotkeys, capture behaviour, storage
    hotkey_field.py      Click-to-capture shortcut control
    dialogs.py           Rename, confirm and information dialogs
    widgets.py           Buttons, cards, toggles, steppers, timeline
    toast.py             Transient notifications
    branding.py          Programmatic logo and app icon
```

The engine has no UI dependencies beyond Qt signals, so additional operating systems can be added behind the same recorder/player interfaces without rewriting the interface. Platform-specific code is isolated in `winutil.py`, `keys.py` and small branches for permissions and geometry.

## Self-tests

```bash
QT_QPA_PLATFORM=offscreen python tools/selftest.py
```

The suite covers shortcut normalisation and safety, portable import/export including macOS-to-Windows modifier translation and damaged-file handling, storage CRUD and corrupt-file recovery, recorder pause math, playback speed and pause timing with a fake input backend, global hotkey matching/suspension, click-to-capture parsing, and page navigation with seeded macros.

Preview renders can be regenerated with `python tools/make_preview.py` and `python tools/make_preview_extra.py` (development dependencies required).

## Troubleshooting

- **“Input hooks are unavailable”** — install `pynput` in the same environment used to launch EON, then restart. On Linux, run under X11 rather than Wayland.
- **macOS records nothing** — grant EON both Accessibility and Input Monitoring in System Settings → Privacy & Security, then relaunch. Re-add the app after rebuilding, because the signature changes.
- **Hotkeys do nothing over an elevated app (Windows)** — Windows blocks lower-integrity hooks from interacting with elevated windows. Run EON at the same elevation if this workflow is required.
- **Linux hotkeys fail on Wayland** — global hooks are generally blocked by the compositor. Log into an X11 session.
- **Export/import warning about key codes** — the source macro contains platform-specific virtual keys that cannot be translated. The rest of the macro is imported and playable.

## License and distribution

This project is provided as source for the EON application. PyInstaller builds are unsigned by default; Windows SmartScreen and macOS Gatekeeper will warn until you sign and notarise them with your own certificates.
