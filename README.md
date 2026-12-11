<p align="center"><img src="assets/keytray.png" width="128" alt="KeyTray"></p>

<h1 align="center">KeyTray</h1>
<p align="center">Battery, profiles and mouse info for the <b>Keychron G6 HE</b> in the Windows system tray.<br>
Made by <a href="https://github.com/mrestore-dk"><b>mrestore</b></a> · MIT License</p>

> **Unofficial.** KeyTray is an independent project and is not affiliated with, endorsed by or supported by Keychron. "Keychron" is a trademark of its owner.

<p align="center"><img src="docs/screenshots/menu.png" width="720" alt="KeyTray menu"></p>

## Screenshots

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

- **Battery in the tray**: 5-step battery icon or percentage, charging indicator and tooltip
- **Estimated time left**, calculated from how fast the battery drains
- **Notifications** for low battery, full charge and profile changes
- **Switch profiles 1–5** from the menu or with **Ctrl+Alt+1–5** (Ctrl+Alt+0 = next profile)
- **Automatic profile per game**: switches when a game starts and back when it closes. Add a game with *Assign active app to profile N*
- **Mouse info**: DPI, polling rate, connection (wired/2.4G) and firmware, with *Copy info*
- **Battery report with charts**: battery level over time with charging periods and profiles, drain per hour, how long a full charge lasts, battery swaps, usage per day and time per profile. Opens in your browser and works offline
- **Battery log** as CSV for your own analysis
- Danish and English, start with Windows, light on resources

## Install

Download `KeyTray.exe` from [Releases](../../releases) and run it. Settings and logs are stored in `%APPDATA%\KeyTray`.

### Build it yourself

1. Install Python 3.10+ from python.org
2. Run `build.bat`
3. The result is `dist\KeyTray.exe`

Or run it from source: `pip install -r requirements.txt` and `pythonw src\app.py`.

## How it works

Keychron Launcher runs in the browser and writes no log files, so KeyTray talks to the mouse directly over HID, using the same commands as Launcher ("8k" protocol, vendor interface `0xFFC1`):

| Function | Output report | Reply |
|---|---|---|
| Status | `0xB3`: `06` | `06 <profile> …`, byte 19 = battery (bit 7 = charging), byte 50 = profile count, DPI and polling levels |
| Version | `0xB5`: `02 00` | firmware, connection type, feature flags |
| Set profile | `0xB5`: `0e <profile 0-4> <count>` | `e4 00 0e` |

KeyTray **only reads status and switches the active profile**. It never changes DPI, buttons, actuation or firmware, and it never sends commands that are not in `protocol.json`.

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
