# Privacy policy

KeyTray does not collect, send or share any personal data.

- **One optional network request.** If *Check for updates* is on (default), KeyTray asks GitHub's public API once a day for the latest release of this project (`api.github.com/repos/mrestore-dk/keytray/releases/latest`). The request contains no information about you, your mouse or your settings. GitHub's own privacy policy applies to that request. You can turn it off under Settings.
- **Updates only when you ask.** In the installed version, **Update now** downloads `KeyTray-Setup.exe` and `SHA256SUMS.txt` from the same GitHub release. Nothing is downloaded until you click it, and the installer only runs if its checksum matches.
- **Everything else stays local.** The app window runs on a local server bound to `127.0.0.1` (your own PC only) and is protected by a random key that changes every time KeyTray starts. The only other links that open the internet are the ones you click yourself (Keychron Launcher and this GitHub page).
- **No telemetry or analytics.**
- **Local files only.** Settings, logs, the battery log, game sessions, battery A/B statistics and the optional distance and click counter are stored in `%APPDATA%\KeyTray` on your own PC. The click counter only counts clicks and movement from Keychron devices and never records what you click on or type. A custom background image is saved as a scaled-down copy without metadata (such as GPS position) and is never uploaded anywhere. KeyTray Wrapped images are only saved when you choose to, in your Documents folder.
- **Bluetooth battery.** If enabled, KeyTray asks Windows for the battery level of Bluetooth devices whose name contains "Keychron". This information stays on your PC.

You can delete all data by deleting the folder `%APPDATA%\KeyTray`.

Questions: open an issue at https://github.com/mrestore-dk/keytray/issues
