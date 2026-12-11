<p align="center"><img src="assets/keytray.png" width="128" alt="KeyTray"></p>

<h1 align="center">KeyTray</h1>
<p align="center">Battery, profiles and mouse info for the <b>Keychron G6 HE</b> in the Windows system tray.<br>
Made by <a href="https://github.com/mrestore-dk"><b>mrestore</b></a> · MIT License</p>

> **Unofficial.** KeyTray is an independent project and is not affiliated with, endorsed by or supported by Keychron. "Keychron" is a trademark of its owner.

<p align="center"><img src="docs/screenshots/app.png" width="760" alt="KeyTray window"></p>

## Screenshots

| Tray menu |
|---|
| <img src="docs/screenshots/menu.png" width="600"> |

| Tooltip | Notification |
|---|---|
| <img src="docs/screenshots/tooltip.png" width="400"> | <img src="docs/screenshots/notification.png" width="400"> |

| Mouse info | Game rules |
|---|---|
| <img src="docs/screenshots/info.png" width="400"> | <img src="docs/screenshots/rules.png" width="400"> |

**Battery report**

<img src="docs/screenshots/report.png" width="820" alt="Battery report">

**Tray icon styles**

<img src="docs/screenshots/icons.png" width="560" alt="Icon styles">

---

## Features

**App window**
- Left-click the tray icon (or *Open KeyTray*) to open a full window with overview, game rules, settings and statistics. It runs locally in Edge app mode on 127.0.0.1 with a random access key, so nothing extra needs to be installed
- **Light, dark or automatic theme** that follows Windows. The battery report follows the theme too

**Battery and status**
- **Battery in the tray**: 5-step battery icon or percentage, charging indicator, tooltip and estimated time left
- **Notifications** for low battery, full charge and profile changes
- **On-screen battery warning in games** (optional): a warning on top of the game at 10% and 5%, because Windows hides normal notifications in full screen
- **Game mode** (optional): holds back normal notifications while a game is active, except low battery
- **Battery report with charts**: battery level over time, charging, profiles, drain per hour, battery swaps, usage per day, plus distance and clicks per day. Works offline
- **Distance and click counter**: how far the mouse has moved and how many clicks you make per day. Stored locally only

**Profiles and polling rate**
- **Switch profiles** from the menu or with **Ctrl+Alt+1–5** (Ctrl+Alt+0 = next)
- **Automatic profile per game**, either when the game is in the foreground (back to your desktop profile when you Alt+Tab out) or simply running
- **Polling rate per app** (opt-in): e.g. 8000 Hz in BF6 and your normal rate outside games. KeyTray only chooses between the polling steps already saved on the mouse
- **Battery saver** (opt-in): lowers the polling rate automatically when the battery is low

**TurboLink 8K**
- Live updates when you press the preset buttons on the dock, with an **on-screen display (OSD)** of the new DPI/polling rate
- Shows when the mouse is asleep, and the firmware of both dock and mouse
- **Spare battery reminder**: the dock does not report the spare battery's charge, so KeyTray tracks when you last swapped and tells you when the spare should be full

**Other**
- **Polling rate test**: measure the report rate Windows actually receives
- **Game session summary**: time, battery, distance and clicks when a game closes
- **Battery A and B**: give each swappable battery a name and color (e.g. pink and purple), compare how long they last and spot a worn battery
- **Mini widget**: small always-on-top battery pill, hidden in full-screen games
- **Profile names and colors** used in the menu, OSD and statistics
- **Ctrl+Alt+K** opens the window
- **Update check** (optional) against GitHub Releases
- **Light control** (experimental, opt-in): turn the light off/on and a night mode schedule. Only the brightness is changed
- **Other Keychron devices**: battery for Keychron devices connected over Bluetooth, as reported by Windows (not available in 2.4G or wired mode)
- **Export/import** of settings and game rules
- Danish and English, start with Windows, mouse info with *Copy info*

## Install

Download `KeyTray.exe` from [Releases](../../releases) and run it. Settings and logs are stored in `%APPDATA%\KeyTray`.

### Build it yourself

1. Install Python 3.10+ from python.org
2. Run `build.bat`
3. The result is `dist\KeyTray.exe`

Or run it from source: `pip install -r requirements.txt` and `pythonw src\app.py`.

## Code signing

Windows releases are signed through the [SignPath Foundation](https://signpath.org) open source program (application submitted, signed releases will follow once approved).

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

See [CODE_SIGNING.md](CODE_SIGNING.md) for the code signing policy and [PRIVACY.md](PRIVACY.md) for the privacy policy. KeyTray does not send any data about you anywhere. The only network request is an optional daily update check against GitHub.

## How it works

Keychron Launcher runs in the browser and writes no log files, so KeyTray talks to the mouse directly over HID, using the same commands as Launcher ("8k" protocol, vendor interface `0xFFC1`):

| Function | Output report | Reply |
|---|---|---|
| Status | `0xB3`: `06` | `06 <profile> …`, byte 19 = battery (bit 7 = charging), byte 50 = profile count, DPI and polling levels |
| Version | `0xB5`: `02 00` | firmware, connection type, feature flags |
| Set profile | `0xB5`: `0e <profile 0-4> <count>` | `e4 00 0e` |
| Live event (sent by device) | input `0xE2` | mode, awake, charging, battery, DPI level, polling level |
| Live event (sent by device) | input `0xE5` | active profile |
| Polling steps (opt-in) | `0xB5`: `4B` / `4A …` or `41 …` | same commands as Launcher |
| Light (opt-in) | `0xB5`: `23` → `21 mode brightness …`, set with `24 …` | only brightness is changed |

Via the TurboLink dock, `02 00` answers for the dock and `02 01` for the mouse, the same way Keychron Launcher does it. The dock's spare-battery charge level is not exposed by the protocol, so KeyTray cannot show it.

By default KeyTray **only reads status and switches the active profile**. Polling rate and light control are opt-in, and then KeyTray only picks one of the polling steps already saved on the mouse and only changes the light's brightness. KeyTray never changes DPI, buttons, actuation or firmware, and only sends commands that Keychron Launcher itself uses (listed in `protocol.json`).

If a firmware update changes the protocol, put an updated `protocol.json` in `%APPDATA%\KeyTray`; it overrides the built-in one. `tools/capture_webhid.js` can capture Launcher's HID traffic from the browser console.

## settings.json

| Key | Meaning |
|---|---|
| `language` | `auto`, `da` or `en` |
| `update_seconds` | How often battery and info are read |
| `icon_style` | `bars` or `number` |
| `low_battery_warning` | Warn below this percentage |
| `hotkeys` | Ctrl+Alt+0–5 on/off |
| `auto_profile`, `default_profile`, `game_profiles` | Automatic profile per game, e.g. `{"bf6.exe": 2}` |

---

## Dansk

KeyTray viser batteri, profil og musinfo, laver en batterirapport med grafer for Keychron G6 HE i proceslinjen og kan skifte profil fra menuen, med Ctrl+Alt+1–5 eller automatisk, når et spil starter. Hent `KeyTray.exe` under Releases, eller byg selv med `build.bat`. Indstillinger ligger i `%APPDATA%\KeyTray`. Programmet læser kun status og skifter profil. Det ændrer aldrig andre indstillinger på musen.

Lavet af mrestore. Uofficielt og ikke tilknyttet Keychron.
