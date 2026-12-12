# EON Platform Support and Limitations

EON shares one interface and one engine across desktop platforms. This document records what is implemented, how permissions work, and what has and has not been verified.

## Verification status

| Area | Windows | macOS | Linux (X11) | Linux (Wayland) | ChromeOS (Crostini) |
| --- | --- | --- | --- | --- | --- |
| UI rendering and navigation | Shared Qt UI, rendered headlessly | Shared Qt UI, rendered headlessly | Rendered and visually inspected | Same as Linux | Same as Linux |
| Macro storage, import/export, hotkey parsing | Automated self-test | Automated self-test | Automated self-test | Automated self-test | Automated self-test |
| Global mouse/keyboard capture | Implemented, not hardware-tested | Implemented, not hardware-tested | Implemented, not desktop-tested | Generally blocked | Generally blocked |
| Global hotkeys | Implemented, not hardware-tested | Implemented, not hardware-tested | Implemented, not desktop-tested | Generally blocked | Generally blocked |
| System tray | Implemented, not hardware-tested | Implemented, not hardware-tested | Implemented, not desktop-tested | Compositor-dependent | Compositor-dependent |
| Packaged build | Script + CI, not run here | Script + CI, not run here | Script + CI, not packaged here | — | No dedicated build |

No claim of “tested” should be made for a platform until the packaged app has been run on that platform with real input devices.

## Windows 10 and 11

- Global hooks use pynput’s Win32 backend. Playback raises the Windows timer resolution to 1 ms while active and restores it afterwards.
- EON filters its own window from recordings by checking the foreground window handle on the hook thread. Hotkey combinations are always excluded from capture.
- Windows does not deliver lower-integrity input hooks to elevated applications. If you need to record or automate an app running as administrator, run EON as administrator too.
- Exclusive full-screen games and some anti-cheat protected applications may ignore synthetic input. Windowed or borderless modes are more reliable.
- Builds are unsigned unless you sign them; SmartScreen may warn on first launch.

## macOS 12 and newer

EON requires two permissions, granted in **System Settings → Privacy & Security**:

1. **Accessibility** — required to send synthetic mouse and keyboard events during playback.
2. **Input Monitoring** — required to observe global input while recording.

Add the EON app to both lists and enable the toggles, then quit and relaunch. Rebuilding the app changes its signature, so macOS may require removing and re-adding it. Permission prompts cannot be bypassed programmatically.

The Command key is stored as the portable `meta` token. Exporting from macOS to Windows or Linux maps Command to Ctrl; importing the other way maps Ctrl to Command. This is a best-effort translation and can change application shortcuts.

## Linux

- Global capture is implemented through pynput’s X11 backend. It requires an X11 session (`echo $XDG_SESSION_TYPE` should report `x11`).
- Wayland intentionally restricts global input observation and injection. Depending on the compositor, recording, playback or global hotkeys may fail or only work inside the focused window. Use an X11 session for dependable operation.
- Some distributions require the user to be in the `input` group or need X11 access permissions. Install the Qt/XCB runtime libraries listed in the CI workflow if the app fails to start.
- Desktop environment global-shortcut daemons may reserve combinations. EON reports conflicts only within EON; if another app owns a shortcut, choose a different one.

## ChromeOS

There is no native ChromeOS build. The Linux build can run in the Crostini container on supported devices, but ChromeOS isolates the container from system-wide input. Global recording, playback outside the container and global hotkeys should be considered unsupported. Macro editing and local library management may work inside the container, but this has not been verified.

## Cross-platform macro compatibility

- Actions are stored as portable kinds: `move`, `click`, `scroll` and `key`.
- Timing is stored in seconds as relative offsets, independent of platform.
- Modifiers use canonical tokens (`ctrl`, `alt`, `shift`, `meta`); `meta` is Windows/Linux Super or macOS Command.
- Virtual-key codes are platform-specific. Imports warn when such events are present and skip them at playback if they cannot be translated.
- Screen coordinates are absolute. Macros recorded on a multi-monitor Windows setup may land differently on a laptop display; EON does not currently rescale coordinates per monitor.
- Playback settings (speed, loop count, infinite loop, start delay) travel with exports and are applied on import.

## Known functional limits

- EON records input; it does not provide a step-by-step action editor. Macros can be renamed, duplicated, deleted, imported and exported, but individual events are not edited in the UI.
- Coordinate-based playback assumes a similar display layout. There is no per-monitor remapping yet.
- Global shortcuts are rejected if they would require no modifier and are ordinary typing keys. Function keys and modified combinations remain available.
- The Windows foreground filter avoids recording EON’s own controls in normal use; edge cases involving focus changes at the exact moment of a click can still capture the focusing click.

## Version 1.1 (auto clicker)

Click generation, recording (both modes), playback, global hotkeys and Mini mode were tested with real
input events on a virtual Linux X11 display. They have not been tested on physical Windows, macOS or
Linux computers. iOS, iPadOS and Android are not supported: there are no mobile builds.
