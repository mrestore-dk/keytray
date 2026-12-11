"""Laver PDF-udgaverne af manualen ud fra docs/MANUAL.md og docs/MANUAL.da.md.

    python tools/build_manual.py

Bruger Microsoft Edge eller Google Chrome i headless-tilstand. Resultatet lægges i docs/:
KeyTray-Manual.pdf (engelsk) og KeyTray-Manual-da.pdf (dansk).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import manual  # noqa: E402

CANDIDATES = [
    os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
    os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
    os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
    "msedge", "google-chrome", "chromium", "chromium-browser",
]


def browser() -> str:
    for c in CANDIDATES:
        found = c if Path(c).is_file() else shutil.which(c)
        if found:
            return found
    sys.exit("Found neither Microsoft Edge nor Google Chrome")


def build(lang: str, exe: str) -> Path:
    docs = ROOT / "docs"
    out = docs / ("KeyTray-Manual-da.pdf" if lang == "da" else "KeyTray-Manual.pdf")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"manual-{lang}.html"
        src.write_text(manual.pdf_html(docs, lang), encoding="utf-8")
        subprocess.run([exe, "--headless", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                        f"--user-data-dir={Path(tmp) / 'profile'}", f"--print-to-pdf={out}", src.as_uri()],
                       check=True, capture_output=True, timeout=120)
    return out


if __name__ == "__main__":
    exe = browser()
    for lang in ("en", "da"):
        print(build(lang, exe))
