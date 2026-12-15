"""Eget programvindue med WebView2 (pywebview).

Vinduet kører i sin egen proces (KeyTray.exe --window <adresse>), så tray-ikonet og vinduet ikke
kæmper om hovedtråden. Fejler WebView2, afslutter processen med kode 2, og KeyTray åbner i stedet
vinduet i Edge som før.
"""
from __future__ import annotations

import importlib.util
import logging
import os
import sys
from pathlib import Path

log = logging.getLogger("keytray.window")

WINDOW_TITLE = "KeyTray"
EXIT_NO_WEBVIEW = 2


def available() -> bool:
    try:
        return importlib.util.find_spec("webview") is not None
    except Exception:
        return False


def command(url: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--window", url]
    return [sys.executable, str(Path(__file__).with_name("app.py")), "--window", url]


def _mica(win) -> None:
    try:
        import winutil
        hwnd = int(win.native.Handle.ToInt64())
        log.info("Mica: %s", winutil.apply_mica(hwnd))
    except Exception:
        log.exception("Mica failed")


def run(url: str) -> None:
    if not url.startswith("http://127.0.0.1:"):
        sys.exit(1)
    try:
        import webview
    except Exception:
        log.warning("pywebview is not available")
        sys.exit(EXIT_NO_WEBVIEW)
    mica = "&mica=1" in url
    if mica:
        # WebView2 tegner så en gennemsigtig baggrund, og Windows' glas kan ses bag siden
        os.environ["WEBVIEW2_DEFAULT_BACKGROUND_COLOR"] = "0"
    try:
        win = webview.create_window(WINDOW_TITLE, url, width=1120, height=800, min_size=(860, 600),
                                    background_color="#000000" if mica else "#1C1926")
        if mica:
            win.events.shown += lambda: _mica(win)
        # debug=False: ingen udviklerværktøjer og ingen browserens højreklikmenu
        webview.start(gui="edgechromium", debug=False, private_mode=True)
    except Exception:
        log.exception("WebView2 window failed")
        sys.exit(EXIT_NO_WEBVIEW)
    sys.exit(0)
