"""Programvinduet: en lille lokal webserver (kun 127.0.0.1) og en side, der åbnes i Edge som app.

Sikkerhed: serveren lytter kun på 127.0.0.1, kræver en tilfældig nøgle i hver forespørgsel og
afviser forespørgsler med fremmed Host-header (beskytter mod DNS-rebinding).
"""
from __future__ import annotations

import json
import logging
import os
import secrets
import shutil
import subprocess
import threading
import webbrowser
import background
import manual
import storage
import window
import winutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlparse, quote

if TYPE_CHECKING:
    from app import TrayApp

log = logging.getLogger("keytray.ui")

# Indstillinger, som vinduet må ændre, og deres type
EDITABLE = {
    "language": str, "update_seconds": int, "icon_style": str, "low_battery_warning": int,
    "notify_profile_change": bool, "notify_full_charge": bool, "hotkeys": bool, "osd": bool,
    "auto_profile": bool, "default_profile": int, "auto_profile_mode": str, "quiet_in_games": bool,
    "osd_low_battery": bool, "spare_battery_reminder": bool, "spare_charge_hours": float,
    "usage_tracking": bool, "bt_devices": bool, "polling_control": bool, "desktop_polling": int,
    "battery_saver": bool, "battery_saver_below": int, "battery_saver_hz": int,
    "light_control": bool, "night_light": bool, "night_from": str, "night_to": str, "theme": str,
    "session_summary": bool, "battery_packs": bool, "widget": bool, "widget_hide_fullscreen": bool, "update_check": bool,
    "milestones": bool, "weekly_summary": bool, "game_sens": float, "native_window": bool,
    "pregame_warning": bool, "bg_dim": int, "bg_blur": int,
}
# KeyTrays egne temaer og temaerne fra ThreatLab Hub (se ui.html)
THEME_IDS = {"auto", "light", "dark", "carbon",
             "dark-blue", "midnight-purple", "cyberpunk-neon", "emerald-matrix", "sunset-orange", "light-clean", "nordic-frost", "crimson-red", "monokai-pro", "dracula", "red-plumber", "green-pipe", "lava-castle", "golden-star", "threatlab-4k", "cobalt-glass", "pure-black", "autumn-gold", "catppuccin", "coffee-warm", "deep-forest", "gruvbox-retro", "deep-ocean", "rose-pine", "solarized", "synthwave-84", "electric-blue"}

CHOICES = {"language": {"auto", "da", "en"}, "icon_style": {"bars", "number"}, "theme": THEME_IDS,
           "auto_profile_mode": {"foreground", "running"}}


# Fjerner browserfornemmelsen: ingen højreklikmenu, udviklerværktøjer eller "vis kildekode"
NO_BROWSER_JS = """<script>
document.addEventListener("contextmenu",e=>{if(!e.target.closest("input,textarea,select"))e.preventDefault()});
document.addEventListener("keydown",e=>{const k=(e.key||"").toLowerCase();
if(e.key==="F12"||(e.ctrlKey&&e.shiftKey&&["i","j","c"].includes(k))||(e.ctrlKey&&!e.shiftKey&&["u","p","s"].includes(k))){e.preventDefault();e.stopPropagation()}},true);
</script>"""


def find_edge() -> str | None:
    for p in (shutil.which("msedge"),
              os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
              os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe")):
        if p and os.path.exists(p):
            return p
    return None


class UIServer:
    def __init__(self, app: "TrayApp", html_path: Path, app_data: Path | None = None, docs: Path | None = None):
        self.app = app
        self.html_path = html_path
        self.app_data = app_data or html_path.parent
        self.docs = docs
        self.token = secrets.token_urlsafe(24)
        self.httpd: ThreadingHTTPServer | None = None
        self.port = 0
        self.proc: subprocess.Popen | None = None

    # ---------- livscyklus ----------
    def start(self):
        if self.httpd:
            return
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # ingen konsol-støj
                pass

            def _ok_origin(self) -> bool:
                host = (self.headers.get("Host") or "").split(":")[0]
                return host in ("127.0.0.1", "localhost")

            def _token_ok(self, q) -> bool:
                t = self.headers.get("X-KeyTray-Token") or (q.get("t") or [""])[0]
                return secrets.compare_digest(t, server.token)

            def _send(self, code: int, body: bytes, ctype: str = "application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy",
                                 "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                 "script-src 'self' 'unsafe-inline'; img-src 'self' data:")
                self.end_headers()
                self.wfile.write(body)

            def _json(self, obj, code=200):
                self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

            def do_GET(self):
                u = urlparse(self.path)
                q = parse_qs(u.query)
                if not self._ok_origin() or not self._token_ok(q):
                    return self._send(403, b"Forbidden", "text/plain")
                if u.path == "/":
                    return self._send(200, server.html_path.read_bytes(), "text/html; charset=utf-8")
                if u.path == "/api/state":
                    return self._json(server.app.ui_state())
                if u.path == "/help":
                    lang = "da" if (q.get("lang") or [""])[0] == "da" else "en"
                    theme = "light" if (q.get("theme") or [""])[0] == "light" else "dark"
                    tok = quote(server.token)
                    body = manual.help_page(
                        server.docs, lang, theme,
                        help_url=lambda lg: f"/help?t={tok}&lang={lg}&theme={theme}",
                        img_url=lambda src: f"/help-img/{src.removeprefix('manual/')}?t={tok}",
                        extra_head=NO_BROWSER_JS)
                    return self._send(200, body.encode("utf-8"), "text/html; charset=utf-8")
                if u.path.startswith("/help-img/"):
                    base = (server.docs / "manual").resolve()
                    p = (base / u.path.removeprefix("/help-img/")).resolve()
                    if p.suffix != ".png" or base not in p.parents or not p.is_file():
                        return self._send(404, b"Not found", "text/plain")
                    return self._send(200, p.read_bytes(), "image/png")
                if u.path.startswith("/gameicon/"):
                    p = server.app.icons.path(u.path.removeprefix("/gameicon/").removesuffix(".png"))
                    if not p:
                        return self._send(404, b"Not found", "text/plain")
                    return self._send(200, p.read_bytes(), "image/png")
                if u.path == "/background":
                    p = background.path(server.app_data)
                    if not p:
                        return self._send(404, b"No background", "text/plain")
                    return self._send(200, p.read_bytes(), "image/jpeg")
                if u.path == "/wrapped.png":
                    period = (q.get("period") or ["month"])[0]
                    if period not in ("month", "year", "all"):
                        return self._send(400, b"Bad period", "text/plain")
                    return self._send(200, server.app.build_wrapped(period).read_bytes(), "image/png")
                if u.path == "/report":
                    p = server.app.build_report_file()
                    html = p.read_text(encoding="utf-8")
                    if (q.get("theme") or [""])[0] == "light":
                        html = html.replace("<html ", '<html data-theme="light" ', 1)
                    html = html.replace("</body>", NO_BROWSER_JS + "</body>", 1)
                    return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
                self._send(404, b"Not found", "text/plain")

            def do_POST(self):
                u = urlparse(self.path)
                if not self._ok_origin() or not self._token_ok({}):
                    return self._send(403, b"Forbidden", "text/plain")
                if u.path == "/api/background":  # billedet sendes som rå bytes, ikke JSON
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > background.MAX_BYTES:
                        return self._json({"ok": False, "error": "The image is larger than 15 MB"}, 413)
                    try:
                        server.app.set_background(self.rfile.read(n))
                        return self._json({"ok": True})
                    except ValueError as e:
                        return self._json({"ok": False, "error": str(e)}, 400)
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 65536)
                    data = json.loads(self.rfile.read(n) or b"{}")
                    res = server.handle(u.path, data)
                    self._json({"ok": True, **(res or {})})
                except Exception as e:
                    log.warning("UI %s: %s", u.path, e)
                    self._json({"ok": False, "error": str(e)}, 400)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        log.info("UI server on 127.0.0.1:%s", self.port)
        # til kommandolinjen (cli.py): kun i brugerens egen AppData-mappe
        storage.write_json(self.app_data / "ipc.json", {"port": self.port, "token": self.token, "pid": os.getpid()})

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        if self.httpd:
            self.httpd.shutdown()
            try:
                (self.app_data / "ipc.json").unlink(missing_ok=True)
            except OSError:
                pass

    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?t={self.token}"

    def open_window(self):
        self.start()
        if self.proc and self.proc.poll() is None and winutil.focus_process_window(self.proc.pid):
            return  # vinduet er allerede åbent
        if self.app.settings.get("native_window", True) and window.available():
            try:
                url = self.url() + ("&mica=1" if self.app.settings.get("mica", True) and winutil.windows11() else "")
                self.proc = subprocess.Popen(window.command(url),
                                             creationflags=0x08000000 if os.name == "nt" else 0)
                threading.Thread(target=self._watch, args=(self.proc,), daemon=True).start()
                return
            except OSError:
                log.exception("Could not start window process")
        self.open_browser()

    def _watch(self, proc: subprocess.Popen):
        try:
            code = proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            return
        if code == window.EXIT_NO_WEBVIEW:
            log.warning("WebView2 unavailable, falling back to Edge")
            self.open_browser()

    def open_browser(self):
        edge = find_edge()
        if edge:
            subprocess.Popen([edge, f"--app={self.url()}", "--window-size=1040,760",
                              "--user-data-dir=" + str(self.app.data_dir / "window")],
                             creationflags=0x08000000 if os.name == "nt" else 0)
        else:
            webbrowser.open(self.url())

    # ---------- handlinger ----------
    def handle(self, path: str, d: dict) -> dict | None:
        a = self.app
        if path == "/api/profile":
            a.apply_profile(int(d["n"]), a.t("manual"))
        elif path == "/api/polling":
            a.apply_polling(int(d["hz"]), a.t("manual"), False)
        elif path == "/api/setting":
            key, val = d["key"], d["value"]
            if key not in EDITABLE:
                raise ValueError(f"Setting '{key}' cannot be changed here")
            val = EDITABLE[key](val)
            if key in CHOICES and val not in CHOICES[key]:
                raise ValueError(f"Invalid value for {key}")
            a.change_setting(key, val)
        elif path == "/api/rule":
            kind, exe = d["kind"], str(d["exe"]).strip().lower()
            if not exe.endswith(".exe") or "/" in exe or "\\" in exe or len(exe) > 80:
                raise ValueError("Use the program name, e.g. bf6.exe")
            key = "game_profiles" if kind == "profile" else "polling_rules"
            if d.get("remove"):
                a.settings[key].pop(exe, None)
            else:
                a.settings[key][exe] = int(d["value"])
            a.settings_changed()
        elif path == "/api/profile_meta":
            n = int(d["n"])
            if not 1 <= n <= 8:
                raise ValueError("Invalid profile")
            name = str(d.get("name", "")).strip()[:24]
            color = str(d.get("color", "")).strip()
            if color and not (len(color) == 7 and color.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in color[1:])):
                raise ValueError("Invalid color")
            (a.settings["profile_names"].__setitem__(str(n), name) if name else a.settings["profile_names"].pop(str(n), None))
            (a.settings["profile_colors"].__setitem__(str(n), color) if color else a.settings["profile_colors"].pop(str(n), None))
            a.settings_changed()
        elif path == "/api/pack_meta":
            p = str(d["p"]).upper()
            if p not in ("A", "B"):
                raise ValueError("Invalid battery")
            name = str(d.get("name", "")).strip()[:20]
            color = str(d.get("color", "")).strip()
            if color and not (len(color) == 7 and color.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in color[1:])):
                raise ValueError("Invalid color")
            (a.settings["pack_names"].__setitem__(p, name) if name else a.settings["pack_names"].pop(p, None))
            (a.settings["pack_colors"].__setitem__(p, color) if color else a.settings["pack_colors"].pop(p, None))
            a.settings_changed()
        elif path == "/api/score":
            kind, value = str(d["kind"]), float(d["value"])
            if kind == "cps" and 0 < value <= 40:
                return {"scores": a.save_score("cps", round(value, 1))}
            if kind == "reaction" and 80 <= value <= 2000:
                return {"scores": a.save_score("reaction", round(value))}
            raise ValueError("Invalid score")
        elif path == "/api/wrapped_save":
            period = str(d.get("period", "month"))
            if period not in ("month", "year", "all"):
                raise ValueError("Invalid period")
            return {"path": str(a.save_wrapped(period))}
        elif path == "/api/action":
            name = d["name"]
            actions = {
                "swap": a.mark_swap, "refresh": lambda: a.wake.set(), "light_off": a.light_off,
                "light_on": a.light_on, "charge_indicator": a.toggle_charge_indicator,
                "export": a.export_settings, "import": a.import_settings, "report_folder": lambda: a.open_folder(),
                "autostart": a.toggle_autostart, "welcome_done": lambda: a.set_welcome(True), "welcome_again": lambda: a.set_welcome(False), "next_profile": lambda: a.next_profile(a.t("manual")),
                "weekly_now": a.weekly_now,
                "battery_osd": a.show_battery_osd,
                "bg_remove": a.remove_background,
                "open_window": a.open_window,
                "wrapped_save": lambda: threading.Thread(target=a._safe, args=(a.save_wrapped, "month"),
                                                         daemon=True).start(),
                "pack_a": lambda: a.set_pack("A"), "pack_b": lambda: a.set_pack("B"), "update_open": a.open_update, "update_now": a.update_now,
            }
            if name not in actions:
                raise ValueError("Unknown action")
            actions[name]()
        else:
            raise ValueError("Unknown endpoint")
        return None
