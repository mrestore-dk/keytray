"""Eksport og import af KeyTrays indstillinger, spilregler og evt. egen protocol.json."""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

FORMAT = "keytray-backup"


def export(data_dir: Path, version: str) -> Path:
    files = {}
    for name in ("settings.json", "protocol.json", "state.json"):
        p = data_dir / name
        if p.exists():
            try:
                files[name] = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    docs = Path(os.environ.get("USERPROFILE", Path.home())) / "Documents"
    docs = docs if docs.exists() else Path.home()
    out = docs / f"KeyTray-backup-{time.strftime('%Y-%m-%d_%H%M')}.json"
    out.write_text(json.dumps({"format": FORMAT, "version": version, "created": time.strftime("%Y-%m-%d %H:%M"),
                               "files": files}, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def reveal(path: Path) -> None:
    if os.name == "nt":
        subprocess.Popen(["explorer", "/select,", str(path)])


def pick_file(title: str) -> Path | None:
    """Windows' egen 'Åbn fil'-dialog via PowerShell."""
    if os.name != "nt":
        return None
    ps = ("Add-Type -AssemblyName System.Windows.Forms;"
          "$d=New-Object System.Windows.Forms.OpenFileDialog;"
          f"$d.Title='{title.replace(chr(39), '')}';$d.Filter='KeyTray backup (*.json)|*.json';"
          "$d.InitialDirectory=[Environment]::GetFolderPath('MyDocuments');"
          "if($d.ShowDialog() -eq 'OK'){$d.FileName}")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True,
                             text=True, timeout=600, creationflags=0x08000000).stdout.strip()
    except Exception:
        return None
    return Path(out) if out else None


def import_file(path: Path, data_dir: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("format") != FORMAT:
        raise ValueError("Not a KeyTray backup file")
    written = []
    for name in ("settings.json", "protocol.json", "state.json"):
        if name in data.get("files", {}):
            (data_dir / name).write_text(json.dumps(data["files"][name], indent=2, ensure_ascii=False),
                                         encoding="utf-8")
            written.append(name)
    return written
