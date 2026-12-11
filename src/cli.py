"""Kommandolinje til Stream Deck, AutoHotkey og genveje.

    KeyTray.exe --profile 2        skift til profil 2
    KeyTray.exe --next-profile     næste profil
    KeyTray.exe --polling 4000     polling-rate (kun trin, der er gemt på musen)
    KeyTray.exe --battery          vis batteriet på skærmen
    KeyTray.exe --open             åbn KeyTray-vinduet
    KeyTray.exe --wrapped          gem månedens KeyTray Wrapped i Dokumenter

Kommandoerne sendes til den KeyTray, der allerede kører, via den lokale server (127.0.0.1) med
den hemmelige nøgle fra ipc.json i brugerens egen AppData-mappe.
Exit-kode: 0 = ok, 1 = fejl, 2 = KeyTray kører ikke.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

COMMANDS = {"--profile", "--next-profile", "--polling", "--battery", "--open", "--wrapped", "--help"}


def is_cli(argv: list[str]) -> bool:
    return len(argv) >= 2 and argv[1] in COMMANDS


def _request(argv: list[str]) -> tuple[str, dict]:
    cmd = argv[1]
    if cmd == "--profile":
        n = int(argv[2])
        if not 1 <= n <= 8:
            raise ValueError("profile must be 1-8")
        return "/api/profile", {"n": n}
    if cmd == "--polling":
        return "/api/polling", {"hz": int(argv[2])}
    action = {"--next-profile": "next_profile", "--battery": "battery_osd", "--open": "open_window",
              "--wrapped": "wrapped_save"}[cmd]
    return "/api/action", {"name": action}


def main(argv: list[str], data_dir: Path) -> int:
    if argv[1] == "--help":
        print(__doc__)
        return 0
    try:
        path, body = _request(argv)
    except (IndexError, ValueError) as e:
        print(f"KeyTray: {e}. Use --help", file=sys.stderr)
        return 1
    try:
        ipc = json.loads((data_dir / "ipc.json").read_text(encoding="utf-8"))
        port, token = int(ipc["port"]), str(ipc["token"])
    except (OSError, ValueError, KeyError):
        print("KeyTray is not running", file=sys.stderr)
        return 2
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-KeyTray-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            ok = json.loads(r.read() or b"{}").get("ok", True)
            return 0 if ok else 1
    except urllib.error.HTTPError as e:
        print(f"KeyTray: {e.read().decode(errors='replace')}", file=sys.stderr)
        return 1
    except OSError:
        print("KeyTray is not running", file=sys.stderr)
        return 2
