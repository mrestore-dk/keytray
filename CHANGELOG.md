# Changelog

All notable changes to KeyTray. The format follows [Keep a Changelog](https://keepachangelog.com), and KeyTray uses [semantic versioning](https://semver.org).

## [1.10.1] - 2026-12-15

### Fixed
- The game rule tables lined up wrong after the game icons were added: the line under the program name was shorter and the columns were shifted.
- The polling rule fields are disabled while polling control is off, instead of showing an empty list.

## [1.10.0] - 2026-12-15

### Added
- **Battery ring** on the overview that fills and changes color from green to amber to red, with a lightning bolt while charging.
- **Charts:** distance for the last 7 days in *Usage today* and playing time for the last 14 days in *Game sessions*.
- **Game icons:** sessions, per-game stats and game rules show the game's own icon. It is read locally from the game's program file the first time the game runs, and stored in the data folder.
- **Windows 11 glass** (Mica) behind the window in dark themes. Can be turned off under Settings → Extras.
- Icons on the cards and a new drawing of the dock.

### Changed
- The selection in profile and polling buttons slides to the new choice.
- A cleaner mouse icon next to the name.

## [1.9.6] - 2026-12-15

### Removed
- The button map. It could only show the buttons, not change them, so it took up space without adding much. Change buttons in Keychron Launcher.

## [1.9.5] - 2026-12-15

### Fixed
- The button map now works on the G6 HE: buttons with their default function (type 0 in the mouse's answer), buttons the mouse does not list and buttons it does not answer for are shown with their default function, the same way Keychron Launcher does.

## [1.9.4] - 2026-12-15

### Fixed
- The button map now reads the buttons in the same order as Keychron Launcher: first the list of buttons, then each button.
- The window shows when the buttons are being read, and why if they could not be read. The answers from the mouse are written to the log.

## [1.9.3] - 2026-12-15

### Added
- **Button map** on the overview: a drawing of the mouse with what each button does in the active profile, for example DPI steps, a key combination or a media key. Changed buttons are highlighted. KeyTray only reads the buttons with Launcher's own read command; change them in Keychron Launcher.
- **Mouse and dock as two devices** in the menu, like in Keychron Launcher. The dock has its own page with status, spare battery and light.
- **Status chips** under the mouse name: battery, connection and whether the mouse is active or sleeping.
- The drawing uses the shell color stored on the mouse.

### Changed
- Game rules, Settings, Test, Statistics, About and the welcome guide use the same calm card style as the overview. The test page no longer uses glowing numbers.

## [1.9.2] - 2026-12-15

### Added
- **Carbon** theme, inspired by the dark look of Keychron Launcher: black background, menu and content as panels, purple selection and orange buttons.

### Fixed
- The update banner no longer touches the status row.

## [1.9.1] - 2026-12-15

### Changed
- New, calmer overview: one status row with battery, DPI, polling rate and profile, the controls in one card, and the details in evenly styled cards.
- Clearer texts, for example readable dates for game sessions and "tracked after your first battery swap" for the spare battery.

### Fixed
- Time left now uses the battery's known hours per charge, so it shows right away instead of "Estimating time left".

## [1.9.0] - 2026-12-11

### Added
- **Installer** (`KeyTray-Setup.exe`): Start menu shortcut, uninstall from Windows Settings, optional start with Windows. KeyTray starts faster when installed.
- **Update with one click** for installed versions. The installer is checked against the SHA256 checksum published with the release before it runs.
- **Welcome guide** the first time KeyTray starts: finds the mouse, language and theme, start with Windows and your first game rule.
- **Website** on GitHub Pages.
- `SHA256SUMS.txt` with every release.
- `THIRD_PARTY_NOTICES.md` with the licenses of all bundled components, `SECURITY.md`, `CONTRIBUTING.md` and issue templates.

## [1.8.3] - 2026-12-11

### Fixed
- The on-screen display now also shows when KeyTray switches profile automatically, for example when a game starts.

## [1.8.2] - 2026-12-11

### Added
- Manual in English and Danish, as a **Help** page in the app and as PDF.

### Fixed
- The lists under **Add** on the Game rules page now follow the language.
- Distances use the right decimal separator in Danish.

## [1.8.1] - 2026-12-11

### Added
- Custom background image with darken and blur.

### Changed
- Five themes renamed: Red Plumber, Green Pipe, Lava Castle, Golden Star and Electric Blue. Saved choices are moved to the new names.

## [1.8.0] - 2026-12-11

### Added
- 27 themes from ThreatLab Hub.
- KeyTray Wrapped: your month, year or all time as an image.
- Statistics per game.
- Warning before you play if the battery won't last.
- Ctrl+Alt+B shows the battery on top of the game.
- Command line for Stream Deck and AutoHotkey.
- The DPI display shows which step you are on.

## [1.7.2] - 2026-12-11

### Changed
- Settings and data are saved atomically, so a power cut can no longer leave a half-written file. Damaged files are kept aside as `*.bad`.
- Automated tests and linting on GitHub.

## [1.7.1] - 2026-12-11

### Fixed
- Battery and profile colors are shown right away when you click them.

## [1.7.0] - 2026-12-11

### Added
- Own app window (WebView2) instead of Edge.
- Click test, reaction test and sensitivity calculator.
- Milestones and weekly summary.
- Battery health over time: charges and hours per charge.

## [1.6.1] - 2026-12-11

### Added
- Name and color for battery A and B.

## [1.6.0] and earlier

The first versions built up the core of KeyTray: battery in the tray, profile switching from the menu and with hotkeys, automatic profile and polling rate per game, notifications and on-screen displays, the battery report, TurboLink 8K support, battery A and B, the mini widget, the app window with dark and light theme, and the update check.
