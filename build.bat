@echo off
REM Bygger dist\KeyTray.exe. Kraever Python 3.10+ fra python.org.
cd /d "%~dp0"
if not exist .venv py -3 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --noconsole --onefile --name KeyTray ^
  --icon assets\keytray.ico ^
  --version-file version_info.txt ^
  --add-data "src\protocol.json;." ^
  --add-data "src\ui.html;." ^
  --add-data "docs\MANUAL.md;docs" ^
  --add-data "docs\MANUAL.da.md;docs" ^
  --add-data "docs\manual;docs\manual" ^
  --collect-all webview ^
  --paths src ^
  src\app.py
echo.
echo Faerdig: dist\KeyTray.exe
echo Indstillinger og logs ligger i %%APPDATA%%\KeyTray
pause
