<p align="center"><img src="assets/keytray.png" width="128" alt="KeyTray"></p>

<h1 align="center">KeyTray</h1>
<p align="center">Battery, profiles and mouse info for the <b>Keychron G6 HE</b> in the Windows system tray.<br>
Made by <a href="https://github.com/mrestore-dk"><b>mrestore</b></a> · MIT License</p>

> **Unofficial.** KeyTray is an independent project and is not affiliated with, endorsed by or supported by Keychron. "Keychron" is a trademark of its owner.

<p align="center"><img src="docs/screenshots/app.png" width="760" alt="KeyTray window"></p>

## Manual

Read the [KeyTray manual](docs/MANUAL.md) ([dansk](docs/MANUAL.da.md)). It is also in the app under **Help**, and as PDF ([English](docs/KeyTray-Manual.pdf), [dansk](docs/KeyTray-Manual-da.pdf)) with every release.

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
- **Light, dark or automatic theme** that follows Windows, plus Carbon (inspired by Keychron Launcher) and 27 themes from ThreatLab Hub (e.g. ThreatLab 4K, Cobalt Glass, Dracula, Catppuccin, Synthwave '84). The battery report follows the theme too
- **Custom background**: use your own image behind the window, with darken and blur so the text stays readable. The image is stored on your PC only, scaled down and without metadata such as GPS position

- **Battery ring** that fills and changes color, **charts** for the last 7 days of distance and 14 days of playing time, and each **game's own icon** (read locally from the game's program file)
- **Windows 11 glass** (Mica) behind the window in dark themes
- **Mouse and dock as two devices** in the menu, with status chips for battery, connection and sleep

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
- **Click and reaction test**: clicks per second and reaction time, with personal bests
- **Sensitivity calculator**: convert your in-game sensitivity when you change DPI, with eDPI
- **Game session summary**: time, battery, distance and clicks when a game closes
- **Statistics per game**: hours, sessions, distance and battery use per hour for each game
- **Warning before you play** (optional): if you usually play around a certain time and the battery won't last that long, KeyTray tells you in advance
- **KeyTray Wrapped**: your month, year or all time as an image, ready to share
- **DPI on screen** when you change DPI with the button on the mouse, including which step you are on
- **Battery A and B**: give each swappable battery a name and color (e.g. pink and purple), compare how long they last and spot a worn battery. Charges per battery and a graph of hours per charge over time show if a battery is wearing out
- **Milestones** (optional): a notification when your mouse has traveled a marathon or reached 1 million clicks
- **Weekly summary** (optional): Sunday evening, play time, distance, clicks and battery swaps for the week
- **Mini widget**: small always-on-top battery pill, hidden in full-screen games
- **Profile names and colors** used in the menu, OSD and statistics
- **Ctrl+Alt+B** shows the battery on top of your game, **Ctrl+Alt+K** opens the window. It opens in its own WebView2 window (built into Windows 10 and 11), or in Edge if WebView2 is missing
- **Update check** (optional) against GitHub Releases, and **update with one click** in the installed version. The download is checked against the release's SHA256 checksum before it is installed
- **Light control** (experimental, opt-in): turn the light off/on and a night mode schedule. Only the brightness is changed
- **Other Keychron devices**: battery for Keychron devices connected over Bluetooth, as reported by Windows (not available in 2.4G or wired mode)
- **Export/import** of settings and game rules
- Danish and English, start with Windows, mouse info with *Copy info*

## Install

**[Download KeyTray-Setup.exe](https://github.com/mrestore-dk/keytray/releases/latest/download/KeyTray-Setup.exe)** and run it. It installs for your user only (no admin rights), adds KeyTray to the Start menu and to **Apps** in Windows Settings, and can start KeyTray with Windows. A welcome guide helps you set it up the first time.

Prefer no installer? Use the **[portable KeyTray.exe](https://github.com/mrestore-dk/keytray/releases/latest/download/KeyTray.exe)** and put it in a folder you keep.

Updates install with one click from inside KeyTray (installed version). Settings and logs are stored in `%APPDATA%\KeyTray`.

Website: https://mrestore-dk.github.io/keytray/

### Build it yourself

1. Install Python 3.11+ from python.org, and [Inno Setup 6](https://jrsoftware.org/isinfo.php) if you want the installer
2. Run `build.bat`
3. The result is `dist\KeyTray\KeyTray.exe`, `dist\portable\KeyTray.exe` and `dist\KeyTray-Setup.exe`

Or run it from source: `pip install -r requirements.txt` and `pythonw src\app.py`.

## Code signing

`KeyTray.exe` is not code signed yet, so Windows SmartScreen may warn the first time you run it (**More info → Run anyway**). To check that you have the right file:

- Every release is built from this repository by GitHub Actions, not on a personal PC
- The release notes list the file's SHA256 checksum and a VirusTotal scan. Check the checksum in PowerShell with `Get-FileHash .\KeyTray.exe`

See [CODE_SIGNING.md](CODE_SIGNING.md) for details and [PRIVACY.md](PRIVACY.md) for the privacy policy. KeyTray does not send any data about you anywhere. The only automatic network request is an optional daily update check against GitHub. An update is only downloaded when you click **Update now**.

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

## Command line

Control a running KeyTray from Stream Deck, AutoHotkey or a shortcut:

```
KeyTray.exe --profile 2        switch to profile 2
KeyTray.exe --next-profile     next profile
KeyTray.exe --polling 4000     polling rate (only steps saved on the mouse)
KeyTray.exe --battery          show the battery on screen
KeyTray.exe --open             open the KeyTray window
KeyTray.exe --wrapped          save this month's KeyTray Wrapped to Documents
```

Exit code 0 = done, 1 = error, 2 = KeyTray is not running.

## Project

[Changelog](CHANGELOG.md), [contributing](CONTRIBUTING.md), [security policy](SECURITY.md), [privacy](PRIVACY.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

## Development

```
pip install -r requirements-dev.txt
pytest          # runs without Windows or a mouse, using a simulated G6 HE + TurboLink 8K
ruff check src tests
```

The tests run automatically on GitHub for every push and pull request.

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
