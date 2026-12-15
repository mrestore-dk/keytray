# KeyTray manual

KeyTray is a free Windows tray app for the **Keychron G6 HE** mouse, with or without the TurboLink 8K dock. It shows the battery, switches profiles and polling rate, and keeps track of your batteries, games and usage.

KeyTray is made by mrestore and is **not affiliated with Keychron**. It only sends the commands the official Keychron Launcher uses itself.

[Dansk version](MANUAL.da.md)

## Contents

1. [Install and first start](#install-and-first-start)
2. [The tray icon and menu](#the-tray-icon-and-menu)
3. [The KeyTray window](#the-keytray-window)
4. [Profiles and game rules](#profiles-and-game-rules)
5. [Polling rate](#polling-rate)
6. [Battery](#battery)
7. [TurboLink 8K dock and light](#turbolink-8k-dock-and-light)
8. [Test page](#test-page)
9. [Statistics and KeyTray Wrapped](#statistics-and-keytray-wrapped)
10. [Notifications, milestones and weekly summary](#notifications-milestones-and-weekly-summary)
11. [Themes and custom background](#themes-and-custom-background)
12. [Hotkeys and command line](#hotkeys-and-command-line)
13. [Your data, backup and privacy](#your-data-backup-and-privacy)
14. [Troubleshooting](#troubleshooting)
15. [Uninstall](#uninstall)

## Install and first start

1. Download **KeyTray-Setup.exe** from the latest release on [GitHub](https://github.com/mrestore-dk/keytray/releases/latest).
2. Run it. KeyTray installs for your user only and needs no admin rights. You can choose to start KeyTray with Windows and to add a desktop shortcut.
3. KeyTray starts, and a **welcome guide** helps you find the mouse, choose language and theme, and add your first game. You can show it again under **About → Show the welcome guide again**.

**Windows SmartScreen** may warn the first time, because KeyTray is not code signed. Click **More info → Run anyway**. To check that you have the real file, compare its SHA256 checksum with the one in `SHA256SUMS.txt` on the release page. In PowerShell:

```powershell
Get-FileHash .\KeyTray-Setup.exe
```

KeyTray starts in the system tray, next to the clock. If you can't see the icon, click the small arrow in the taskbar and drag the KeyTray icon out onto the taskbar.

**Portable version:** If you don't want to install anything, download **KeyTray.exe** instead and put it in a folder you keep, for example `Documents\KeyTray`. **Start with Windows** points to the file, so don't run it from a folder you clean up.

**Updates:** When a new version is out, KeyTray shows a banner in the window and an item in the tray menu. In the installed version, **Update now** downloads the new installer, checks it against the checksum from the release and installs it in the background. KeyTray restarts by itself. The portable version opens the release page instead.

## The tray icon and menu

The icon shows the battery as bars or as a percentage (**Settings → General → Icon**). Hover over it to see the battery, time left, profile and connection.

- **Left-click** opens the KeyTray window.
- **Right-click** opens the menu.

The menu contains:

- **Open KeyTray** (Ctrl+Alt+K)
- Battery and **Active profile**
- **TurboLink 8K**: mouse status, firmware, spare battery, **I just swapped the battery** and **Battery in use**
- **Switch profile** and **Next profile** (Ctrl+Alt+0)
- **Automatic profile for games** and **Game rules**
- **Polling rate**, including rules per app, **Outside games** and the battery saver
- **Mouse info** with **Copy info**, which is useful when you report a problem
- **Other Keychron devices** (Bluetooth)
- **Battery report with charts** and **KeyTray Wrapped**
- **Settings**, **Diagnostics**, **Open Keychron Launcher**, **About** and **Quit**

## The KeyTray window

Press **Ctrl+Alt+K** or left-click the tray icon. The window opens in its own app window (WebView2, built into Windows 10 and 11). If WebView2 is missing, it opens in Microsoft Edge instead. You can choose Edge yourself under **Settings → Extras → Own app window**.

![Overview](manual/en/overview.png)

The **Overview** shows:

- The battery with time left, DPI and polling rate
- **Profile** and **Polling rate**: click to switch
- **Usage today**: a chart of distance for the last 7 days, today's distance and clicks, and the next milestone
- **Batteries**: your two swappable batteries, see [Battery](#battery)
- **Game sessions** and **Per game**: a chart of playing time for the last 14 days, and time, distance and battery use per game. KeyTray shows the game's own icon, read from the game's program file the first time it runs

![Overview, lower part](manual/en/overview-2.png)

The menu on the left starts with your **devices**: the mouse and, when you use it, the TurboLink 8K dock. Under the mouse name you see small status chips for battery, connection and whether the mouse is active or sleeping. The other pages are **Game rules**, **Settings**, **Test**, **Statistics** and **About**. Changes are saved immediately.

## Profiles and game rules

![Game rules](manual/en/rules.png)

**Profile names and colors:** Under **Game rules**, give each profile a name (for example "Desktop" and "BF6") and a color. The names are used in the menu, on the on-screen display and in statistics. Click a color again to remove it.

**Automatic profile for games:** When a game you have a rule for is active, KeyTray switches to its profile, and back to the **Default profile** when the game is no longer active. Choose when to switch:

- **is in the foreground:** switches back when you Alt+Tab out of the game
- **is running:** keeps the game profile until the game closes

**Add a game:** Type the program name, for example `bf6.exe`, choose a profile and click **Add**. You find the program name in Task Manager → **Details**. Or use the tray menu: **Game rules → Assign active app to profile …**, then switch to the game within 5 seconds.

> KeyTray switches between the profiles saved on the mouse. You change what a profile contains (DPI, buttons, lift-off and so on) in Keychron Launcher.

## Polling rate

Polling-rate control is **off by default**. Turn it on under **Settings → Polling rate → Let KeyTray control the polling rate**.

- **Polling rate per game:** for example 8,000 Hz in one game and 4,000 Hz in another.
- **Outside games:** the polling rate when no game is active. **No change** leaves it alone.
- **Battery saver:** lowers the polling rate when the battery is below a given level.

KeyTray only chooses between the polling steps **already saved on the mouse**. If a rate you want is missing, add it in Keychron Launcher first.

## Battery

**Notifications:** KeyTray warns when the battery gets low (**Settings → Battery → Low battery warning**) and can tell you when it's fully charged. Windows hides normal notifications in full-screen games, so the **On-screen battery warning in games** shows a warning on top of the game at 10% and 5%.

**Ctrl+Alt+B** shows the battery and time left on top of your game at any time.

**Warning before you play:** When you have played the same game at least 3 times in 30 days, KeyTray knows when and for how long you usually play. Up to an hour before, it warns you if the battery won't last, at most once a day.

**Battery A and B:** The G6 HE has two swappable batteries. KeyTray notices when you swap and keeps track of which one is in use.

- Give each battery a name and a color under **Settings → Battery** (for example "Pink" and "Purple").
- The battery cards show hours per charge, the number of charges and a small graph of how long each charge lasts. "14% shorter than at first" means that battery is wearing out.
- If KeyTray guesses wrong, choose the right one in the tray menu: **TurboLink 8K → Battery in use**, or click **Use this battery** on the card.

**Spare battery reminder:** The dock doesn't report the spare battery's charge, so KeyTray tracks when you last swapped and tells you when the spare should be full. Set the charge time under **Settings → Battery**. If you swap without KeyTray noticing, click **I just swapped the battery**.

## TurboLink 8K dock and light

Click **TurboLink 8K** under devices in the menu. The page shows whether the mouse is awake or sleeping, and the firmware of the mouse and the dock. Update firmware in Keychron Launcher.

**Light (experimental)** is off by default. Turn it on under **Settings → Light**. KeyTray then controls the brightness of the dock light (or the mouse light without the dock):

- **Light off** and **Light on**
- **Charging indicator on the dock** on or off
- **Night mode:** turns the light off between two times

KeyTray only changes the brightness, never the color or effect.

## Test page

![Test page](manual/en/test.png)

- **Polling rate test:** move the mouse quickly in circles in the box. The number shows how many movements per second reach Windows. At 4,000 and 8,000 Hz, PC load can make the number a bit lower than the setting.
- **Click test:** how many times you can click in 5 seconds.
- **Reaction time:** click as soon as the box turns green. Clicking too early starts over. The average of your last 5 tries and your best result are shown.
- **Sensitivity:** type your in-game sensitivity. KeyTray fills in your current DPI and calculates the sensitivity that gives the same aim at another DPI, plus your eDPI. It assumes the game's sensitivity works as a multiplier, as in most shooters.

## Statistics and KeyTray Wrapped

**Statistics** shows the battery report: battery level over time, charging, profiles, drain per hour, battery swaps, and distance and clicks per day. You can also open it from the tray menu: **Battery report with charts**.

![KeyTray Wrapped](manual/en/wrapped.png)

**KeyTray Wrapped** turns your numbers into an image you can share: distance, clicks, play time, sessions, longest session, battery swaps, most played game and your best test results. Choose **This month**, **This year** or **All time**, then **Save to Documents**. The tray menu item **KeyTray Wrapped** saves this month's image directly.

## Notifications, milestones and weekly summary

Under **Settings → Notifications**:

- **Notify on profile change** and **Notify when fully charged**
- **Show changes on screen (OSD):** a small display when the profile, DPI or polling rate changes, including which DPI step you are on
- **Game mode:** no normal notifications while a game is active. Low-battery warnings still come through.

Under **Settings → Extras**:

- **Summary after games:** time, battery, distance and clicks when a game closes
- **Milestones:** a notification when your mouse reaches, for example, a marathon (42.2 km) or 1 million clicks. The first time, KeyTray quietly marks what you have already reached.
- **Weekly summary:** Sundays at 8 PM. **Show this week's summary now** shows it right away.
- **Mini widget:** a small battery pill that is always visible. Drag it anywhere, and double-click it to open KeyTray. It can hide in full-screen games.

## Themes and custom background

Choose a theme under **Settings → General → Theme**: KeyTray's own **Automatic** (follows Windows), **Light**, **Dark** and **Carbon** (inspired by Keychron Launcher), or one of 27 themes from ThreatLab Hub. The theme button at the bottom of the sidebar switches between Automatic, Light and Dark.

**Windows 11 glass:** On Windows 11 the dark themes use the see-through Mica background behind the window, like Windows' own apps. Turn it off under **Settings → Extras → Windows 11 glass**. It applies the next time the window opens, and not with a custom background.

**Custom background:** Click **Choose image …** (PNG, JPG, WebP, GIF or BMP, max 15 MB). Adjust **Darken** and **Blur** until the text is easy to read. KeyTray saves a scaled-down copy without metadata such as GPS position, and never uploads it. **Remove** goes back to the theme's background.

## Hotkeys and command line

Hotkeys are on by default (**Settings → General → Hotkeys**):

| Hotkey | Action |
|---|---|
| Ctrl+Alt+1 … 5 | Switch to profile 1–5 |
| Ctrl+Alt+0 | Next profile |
| Ctrl+Alt+B | Show the battery on screen |
| Ctrl+Alt+K | Open KeyTray |

If another program already uses a hotkey, KeyTray writes it in the log and skips that one.

**Command line**, for Stream Deck, AutoHotkey or shortcuts. KeyTray must be running:

| Command | Action |
|---|---|
| `KeyTray.exe --profile 2` | Switch to profile 2 |
| `KeyTray.exe --next-profile` | Next profile |
| `KeyTray.exe --polling 4000` | Set the polling rate (only steps saved on the mouse) |
| `KeyTray.exe --battery` | Show the battery on screen |
| `KeyTray.exe --open` | Open the KeyTray window |
| `KeyTray.exe --wrapped` | Save this month's KeyTray Wrapped to Documents |

Each command takes a second or two, because the exe unpacks itself first. Exit code: 0 = done, 1 = error, 2 = KeyTray is not running.

## Your data, backup and privacy

Everything is stored on your own PC in `%APPDATA%\KeyTray`:

| File | Contents |
|---|---|
| `settings.json` | Your settings and game rules |
| `state.json` | Profile, batteries, milestones and test results |
| `battery_log.csv` | Battery level over time |
| `sessions.json` | Game sessions |
| `usage.json` | Distance and clicks per day |
| `background.jpg` | Your custom background, if you chose one |
| `keytray.log` | The log, for troubleshooting |

KeyTray sends **no data about you** anywhere. The only network request is the optional daily update check against GitHub (**Settings → Extras → Check for updates**). The click counter only counts clicks and movement from Keychron devices, never what you click on or type. Read more in [PRIVACY.md](../PRIVACY.md).

**Backup:** **About → Export** (or **Settings → Export settings…** in the tray menu) saves your settings and game rules in Documents. **Import** restores them, for example on a new PC.

If a file is damaged, for example after a power cut, KeyTray keeps it aside as `*.bad` and starts with default values for that file.

## Troubleshooting

**"Not connected" / no mouse found**
- Check that the TurboLink dock or receiver is plugged in, and move the mouse to wake it.
- Try another USB port, preferably directly on the PC.
- If Keychron Launcher is open in your browser at the same time, close the tab and try again.
- **Diagnostics → List Keychron devices** shows what KeyTray can see.

**The polling rate doesn't change**
- Turn on **Let KeyTray control the polling rate**.
- KeyTray can only choose steps saved on the mouse. Add the rate in Keychron Launcher.

**The game profile doesn't switch**
- Check the program name in Task Manager → **Details**. It must match exactly, for example `bf6.exe`.
- With **is in the foreground**, the game must be the active window.

**The on-screen display (OSD) or battery warning doesn't show in a game**
- Set the game to **borderless** or **windowed fullscreen**. In exclusive fullscreen, Windows doesn't let any other program draw on top of the game.
- Check that **Show changes on screen (OSD)** is on under **Settings → Notifications**.

**The window doesn't open, or opens in Edge**
- Turn **Own app window** off and on again under **Settings → Extras**. If WebView2 is missing, KeyTray uses Edge.

**Windows Defender or another antivirus warns**
- KeyTray is not code signed and is packed with PyInstaller, which some antivirus programs flag by mistake. Check the VirusTotal link in the release notes. If Microsoft Defender flags it, please create an issue on GitHub.

**Report a problem:** Create an issue on [GitHub](https://github.com/mrestore-dk/keytray/issues) with:
- the text from **Mouse info → Copy info**
- what you did and what happened
- `keytray.log` from **Diagnostics → Open log**, if possible

## Uninstall

**Installed version:** Open **Settings → Apps → Installed apps** in Windows, find **KeyTray** and click **Uninstall**.

**Portable version:**
1. Turn off **Start with Windows**.
2. Quit KeyTray from the tray menu.
3. Delete `KeyTray.exe`.

Your settings and statistics stay in `%APPDATA%\KeyTray` either way, so they are there if you install KeyTray again. Delete that folder if you want them gone.
