@echo off
REM Bygger KeyTray. Kraever Python 3.11+ fra python.org.
REM   dist\KeyTray\KeyTray.exe     installeret udgave (mappe)
REM   dist\portable\KeyTray.exe    baerbar udgave (en fil)
REM   dist\KeyTray-Setup.exe       installationsprogram, hvis Inno Setup 6 er installeret
cd /d "%~dp0"
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
python tools\third_party.py
set COMMON=--noconfirm --noconsole --icon assets\keytray.ico --version-file version_info.txt --add-data "src\protocol.json;." --add-data "src\ui.html;." --add-data "docs\MANUAL.md;docs" --add-data "docs\MANUAL.da.md;docs" --add-data "docs\manual;docs\manual" --add-data "THIRD_PARTY_NOTICES.md;." --collect-all webview --paths src
pyinstaller %COMMON% --onedir --name KeyTray src\app.py
pyinstaller %COMMON% --onefile --name KeyTray --distpath dist\portable --workpath build\portable src\app.py
for /f %%v in ('python tools\version.py') do set VER=%%v
set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if exist "%ISCC%" (
  "%ISCC%" /DMyAppVersion=%VER% installer\KeyTray.iss
) else (
  echo Inno Setup 6 er ikke installeret, saa installationsprogrammet springes over.
)
echo.
echo Faerdig: KeyTray %VER%
echo Indstillinger og logs ligger i %%APPDATA%%\KeyTray
pause
