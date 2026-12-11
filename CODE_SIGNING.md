# Code signing

KeyTray releases are currently **not code signed**. A code signing certificate costs money, also for open source projects, and KeyTray is a free hobby project. Windows SmartScreen may therefore warn the first time you run `KeyTray.exe`. Click **More info → Run anyway** if you trust the file.

## How to check the download

- **Built by GitHub Actions.** Every release is built from the source code in this repository by the workflow in `.github/workflows/build.yml`. Nobody builds the released exe on a personal PC.
- **SHA256 checksum.** The release notes list the checksum of `KeyTray.exe`. In PowerShell, run `Get-FileHash .\KeyTray.exe` and compare.
- **VirusTotal.** The release notes link to a VirusTotal scan of the exact file. A few generic machine-learning detections are common for unsigned apps packed with PyInstaller.
- **Build it yourself.** Run `build.bat` on Windows to build the exe from source.

If KeyTray gets a code signing certificate later, this file will describe the signing policy.
