"""Spillenes egne ikoner, hentet lokalt fra .exe-filen og gemt som små PNG-filer i datamappen."""
from __future__ import annotations

import logging
import re
from pathlib import Path

import winutil

log = logging.getLogger("keytray.icons")
NAME = re.compile(r"^[\w .()+-]+\.exe$", re.I)


class GameIcons:
    def __init__(self, folder: Path):
        self.folder = folder
        self._tried: set[str] = set()

    def path(self, exe: str) -> Path | None:
        exe = (exe or "").lower()
        if not NAME.match(exe):
            return None
        p = self.folder / (exe + ".png")
        return p if p.is_file() else None

    def known(self) -> list[str]:
        return sorted(p.name[:-4] for p in self.folder.glob("*.exe.png")) if self.folder.exists() else []

    def ensure(self, exe: str, exe_path: str | None) -> None:
        """Gemmer ikonet første gang spillet ses køre."""
        exe = (exe or "").lower()
        if not NAME.match(exe) or exe in self._tried or self.path(exe):
            return
        self._tried.add(exe)
        try:
            im = winutil.exe_icon(exe_path or "", 48)
        except Exception as e:
            log.info("Icon for %s: %s", exe, e)
            return
        if im is None:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        im.save(self.folder / (exe + ".png"))
        log.info("Saved icon for %s", exe)
