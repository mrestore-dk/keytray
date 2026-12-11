"""KeyTray by mrestore: batteri, profiler og musinfo for Keychron G6 HE i Windows' proceslinje.

Uofficielt værktøj. Ikke tilknyttet eller godkendt af Keychron.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import hid
import psutil
import pystray
from PIL import Image, ImageDraw, ImageFont

import winutil
from battery import BatteryTracker, format_hours
from i18n import STRINGS, T
from protocol import Protocol, ProtocolError, to_hex
from report import build_report

APP_NAME = "KeyTray"
APP_VERSION = "1.1.0"
AUTHOR = "mrestore"
HOMEPAGE = "https://github.com/mrestore-dk/keytray"
DEVICE_NAME = "Keychron G6 HE"


# ---------------------------------------------------------------- stier
def bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def data_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home() / ".config")
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


BUNDLE = bundle_dir()
DATA = data_dir()
SETTINGS_FILE = DATA / "settings.json"
LOG_FILE = DATA / "keytray.log"
BATTERY_CSV = DATA / "battery_log.csv"
# protocol.json i datamappen overstyrer den indbyggede (til fremtidige firmwareændringer)
PROTOCOL_FILE = DATA / "protocol.json" if (DATA / "protocol.json").exists() else BUNDLE / "protocol.json"

DEFAULT_SETTINGS = {
    "language": "auto",
    "update_seconds": 60,
    "icon_style": "bars",
    "low_battery_warning": 20,
    "notify_profile_change": True,
    "notify_full_charge": True,
    "hotkeys": True,
    "auto_profile": True,
    "default_profile": 1,
    "game_profiles": {"bf6.exe": 2},
}

logging.basicConfig(filename=LOG_FILE, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("keytray")


def load_settings() -> dict:
    s = json.loads(json.dumps(DEFAULT_SETTINGS))
    if SETTINGS_FILE.exists():
        try:
            s.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except Exception:
            log.exception("settings.json could not be read, using defaults")
    save_settings(s)
    return s


def save_settings(s: dict) -> None:
    SETTINGS_FILE.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")


def open_path(p: Path) -> None:
    if os.name == "nt":
        os.startfile(p)  # noqa
    else:
        subprocess.Popen(["xdg-open", str(p)])


# ---------------------------------------------------------------- ikoner
def _font(size: int):
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def battery_color(level: int | None):
    if level is None:
        return (140, 140, 140)
    if level >= 50:
        return (76, 200, 110)
    if level >= 20:
        return (240, 190, 60)
    return (235, 70, 70)


def make_icon(level, charging, style, connected) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = battery_color(level) if connected else (110, 110, 110)
    if style == "number" and level is not None and connected:
        txt = str(min(level, 100))
        f = _font(34 if len(txt) < 3 else 26)
        w = d.textlength(txt, font=f)
        d.text(((64 - w) / 2, 10), txt, font=f, fill=col)
        d.rectangle([6, 54, 6 + 52 * level / 100, 60], fill=col)
    else:
        d.rounded_rectangle([4, 16, 54, 48], radius=5, outline=(230, 230, 230), width=4)
        d.rectangle([55, 26, 60, 38], fill=(230, 230, 230))
        if level is not None and connected:
            bars = min(5, level // 20 + (1 if level > 0 else 0))
            for i in range(bars):
                x = 10 + i * 8.6
                d.rectangle([x, 22, x + 6, 42], fill=col)
        else:
            d.text((20, 15), "?", font=_font(26), fill=(200, 200, 200))
    if charging:
        d.polygon([(46, 30), (38, 48), (44, 48), (41, 62), (52, 42), (46, 42), (50, 30)],
                  fill=(255, 225, 60), outline=(30, 30, 30))
    return img


# ---------------------------------------------------------------- appen
class TrayApp:
    def __init__(self):
        self.settings = load_settings()
        self.t = T(self.settings["language"])
        self.proto = Protocol(PROTOCOL_FILE)
        self.tracker = BatteryTracker(BATTERY_CSV)
        self.info: dict = {}
        self.connected = False
        self.warned_low = False
        self.notified_full = False
        self.last_auto_target: int | None = None
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.hotkeys = winutil.Hotkeys(self.on_hotkey)
        self.icon = pystray.Icon(APP_NAME, self._image(), f"{APP_NAME} · {AUTHOR}", self._menu())

    # ---------- tilstand ----------
    @property
    def level(self):
        return self.info.get("battery")

    @property
    def charging(self):
        return self.info.get("charging")

    @property
    def profile(self):
        return self.info.get("profile")

    @property
    def profile_count(self):
        return self.info.get("profile_count") or self.proto.profile_count

    def _image(self):
        return make_icon(self.level, self.charging, self.settings["icon_style"], self.connected)

    def _remaining(self) -> str | None:
        h = self.tracker.hours_left()
        return self.t("remaining", time=format_hours(h, self.t.lang)) if h else None

    def _tooltip(self) -> str:
        if not self.connected:
            return self.t("tooltip_off", name=DEVICE_NAME)
        parts = [DEVICE_NAME]
        if self.level is not None:
            b = f"{self.level}%" + (f" ⚡" if self.charging else "")
            rem = self._remaining()
            parts.append(b + (f" ({rem})" if rem and not self.charging else ""))
        if self.profile:
            parts.append(self.t("profile", n=self.profile))
        if self.info.get("dpi"):
            parts.append(f"{self.info['dpi']} DPI")
        return " · ".join(parts)[:127]

    def _refresh_ui(self):
        self.icon.icon = self._image()
        self.icon.title = self._tooltip()
        self.icon.update_menu()

    def notify(self, msg: str):
        try:
            self.icon.notify(msg, f"{APP_NAME} · {DEVICE_NAME}")
        except Exception:
            log.info("Notification: %s", msg)

    # ---------- musen ----------
    def poll(self):
        was = self.connected
        self.connected = self.proto.is_connected()
        if self.connected and self.proto.supports("get_info"):
            try:
                self.info = self.proto.get_info(max_age=0)
                self.tracker.add(self.level, self.charging, self.profile)
            except ProtocolError as e:
                log.warning("get_info: %s", e)
        elif not self.connected:
            self.info = {}
        if was != self.connected:
            log.info("Connected: %s", self.connected)
        self._battery_notifications()
        self._refresh_ui()

    def _battery_notifications(self):
        lvl, lim = self.level, self.settings["low_battery_warning"]
        if lvl is None:
            return
        if not self.charging:
            self.notified_full = False
            if lvl <= lim and not self.warned_low:
                self.notify(self.t("low_battery", level=lvl))
                self.warned_low = True
            elif lvl > lim + 5:
                self.warned_low = False
        else:
            self.warned_low = False
            if lvl >= 100 and not self.notified_full and self.settings["notify_full_charge"]:
                self.notify(self.t("full_battery"))
                self.notified_full = True

    def apply_profile(self, n: int, reason: str = ""):
        try:
            self.proto.set_profile(n)
            self.info["profile"] = n
            if self.settings["notify_profile_change"]:
                self.notify(self.t("profile_set", n=n) + (f" ({reason})" if reason else ""))
            log.info("Profile %s (%s)", n, reason)
        except ProtocolError as e:
            self.notify(self.t("profile_failed", e=e))
            log.warning("set_profile: %s", e)
        self.wake.set()

    def apply_async(self, n: int, reason: str):
        threading.Thread(target=self.apply_profile, args=(n, reason), daemon=True).start()

    def next_profile(self, reason: str):
        cur = self.profile or 1
        self.apply_async(cur % self.profile_count + 1, reason)

    def on_hotkey(self, key: str):
        if key == "0":
            self.next_profile(self.t("hotkey"))
        elif key.isdigit() and 1 <= int(key) <= self.profile_count:
            self.apply_async(int(key), self.t("hotkey"))

    # ---------- spilregler ----------
    def auto_target(self) -> tuple[int, str]:
        games = {k.lower(): v for k, v in self.settings["game_profiles"].items()}
        try:
            running = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
        except Exception:
            running = set()
        for exe, prof in games.items():
            if exe in running:
                return int(prof), exe
        return int(self.settings["default_profile"]), self.t("default")

    def assign_active(self, n: int):
        def run():
            self.notify(self.t("assign_started", n=n))
            time.sleep(5)
            exe = winutil.foreground_exe()
            if not exe or exe.lower() in ("explorer.exe", "keytray.exe", "python.exe", "pythonw.exe"):
                return
            self.settings["game_profiles"][exe.lower()] = n
            save_settings(self.settings)
            self.last_auto_target = None
            self.notify(self.t("assigned", exe=exe, n=n))
            self.rebuild_menu()
        threading.Thread(target=run, daemon=True).start()

    def remove_rule(self, exe: str):
        self.settings["game_profiles"].pop(exe, None)
        save_settings(self.settings)
        self.last_auto_target = None
        self.rebuild_menu()

    # ---------- tråde ----------
    def poll_loop(self):
        while not self.stop.is_set():
            try:
                self.poll()
            except Exception:
                log.exception("Update failed")
            self.wake.wait(max(5, int(self.settings["update_seconds"])))
            self.wake.clear()

    def auto_loop(self):
        while not self.stop.wait(3):
            if not (self.settings["auto_profile"] and self.proto.supports("set_profile") and self.connected):
                self.last_auto_target = None
                continue
            target, why = self.auto_target()
            if target != self.last_auto_target:  # kun ved ændring, så manuelle valg bevares
                self.last_auto_target = target
                if target != self.profile:
                    self.apply_profile(target, why)

    def apply_hotkeys(self):
        if self.settings["hotkeys"]:
            self.hotkeys.start()
        else:
            self.hotkeys.stop()

    # ---------- diagnostik ----------
    def info_text(self) -> str:
        i = self.info
        lines = [f"{APP_NAME} {APP_VERSION} ({AUTHOR})", DEVICE_NAME]
        for k in ("battery", "charging", "profile", "profile_count", "dpi", "polling_hz",
                  "connection", "firmware", "pid"):
            if i.get(k) is not None:
                lines.append(f"{k}: {i[k]}")
        return "\n".join(lines)

    def open_report(self, *_):
        def run():
            try:
                out = build_report(BATTERY_CSV, DATA / "battery_report.html", self.t.lang,
                                   APP_NAME, AUTHOR, DEVICE_NAME)
                webbrowser.open(out.as_uri())
            except Exception:
                log.exception("Battery report failed")
        threading.Thread(target=run, daemon=True).start()

    def copy_info(self, *_):
        if winutil.copy_to_clipboard(self.info_text()):
            self.notify(self.t("copied"))

    def list_devices(self, *_):
        out = DATA / "keychron_devices.txt"
        lines = [f"{d.get('product_string')!s:30} VID={d['vendor_id']:04x} PID={d['product_id']:04x} "
                 f"if={d.get('interface_number')} usage_page=0x{d.get('usage_page', 0):04x} "
                 f"usage=0x{d.get('usage', 0):02x}" for d in hid.enumerate(self.proto.vid, 0)]
        out.write_text("\n".join(lines) or "No Keychron devices found", encoding="utf-8")
        open_path(out)

    def listen(self, *_):
        def run():
            out = DATA / "keychron_input_reports.txt"
            handles = []
            for d in hid.enumerate(self.proto.vid, 0):
                if d.get("usage_page", 0) < 0xFF00:
                    continue
                h = hid.device()
                try:
                    h.open_path(d["path"])
                    h.set_nonblocking(True)
                    handles.append((d, h))
                except OSError:
                    pass
            self.notify(self.t("listening", n=len(handles)))
            end = time.monotonic() + 30
            with open(out, "w", encoding="utf-8") as f:
                while time.monotonic() < end:
                    for d, h in handles:
                        data = h.read(256)
                        if data:
                            f.write(f"{time.strftime('%H:%M:%S')} PID={d['product_id']:04x} "
                                    f"page=0x{d['usage_page']:04x} IN {to_hex(data)}\n")
                    time.sleep(0.005)
            for _, h in handles:
                h.close()
            open_path(out)
        threading.Thread(target=run, daemon=True).start()

    # ---------- menu ----------
    def rebuild_menu(self):
        self.icon.menu = self._menu()
        self.icon.update_menu()

    def _menu(self):
        t, Item, Menu, S = self.t, pystray.MenuItem, pystray.Menu, pystray.Menu.SEPARATOR

        def batt_text(_):
            if not self.connected:
                return t("not_connected")
            if self.level is None:
                return t("battery_unknown")
            s = t("battery", level=self.level)
            if self.charging:
                return f"{s} ⚡ {t('charging')}"
            rem = self._remaining()
            return f"{s} ({rem})" if rem else s

        def toggle(key, after=None):
            def f(*_):
                self.settings[key] = not self.settings[key]
                save_settings(self.settings)
                self.last_auto_target = None
                if after:
                    after()
                self.icon.update_menu()
            return f

        def setv(key, value, after=None):
            def f(*_):
                self.settings[key] = value
                save_settings(self.settings)
                if after:
                    after()
                self._refresh_ui()
                self.wake.set()
            return f

        def set_lang(lang):
            def f(*_):
                self.settings["language"] = lang
                save_settings(self.settings)
                self.t.set(lang)
                self.rebuild_menu()
                self._refresh_ui()
            return f

        def reload_cfg(*_):
            try:
                self.proto.reload()
                self.settings = load_settings()
                self.t.set(self.settings["language"])
                self.apply_hotkeys()
                self.rebuild_menu()
                self.notify(t("reloaded"))
            except Exception as e:
                self.notify(t("config_error", e=e))
            self.wake.set()

        def info_item(key, fmt, conv=lambda v: v):
            return Item(lambda _: t(fmt, v=conv(self.info.get(key)) if self.info.get(key) is not None else "–"),
                        None, enabled=False)

        can_set = lambda _: self.connected and self.proto.supports("set_profile")
        profiles = [Item(lambda _, n=n: t("profile", n=n),
                         lambda *_, n=n: self.apply_async(n, t("manual")),
                         checked=lambda _, n=n: self.profile == n, radio=True, enabled=can_set,
                         visible=lambda _, n=n: n <= self.profile_count)
                    for n in range(1, 9)]

        rules = [Item(f"{exe} → {t('profile', n=p)}", Menu(Item(t("remove_rule", exe=exe),
                      lambda *_, e=exe: self.remove_rule(e))))
                 for exe, p in sorted(self.settings["game_profiles"].items())] or \
                [Item(t("no_rules"), None, enabled=False)]
        assign = [Item(t("assign_active", n=n), lambda *_, n=n: self.assign_active(n)) for n in range(1, 6)]

        return Menu(
            Item(batt_text, None, enabled=False),
            Item(lambda _: t("active_profile", p=self.profile or "?"), None, enabled=False),
            S,
            Item(t("switch_profile"), Menu(
                *profiles,
                S,
                Item(t("next_profile") + "\tCtrl+Alt+0", lambda *_: self.next_profile(t("manual")), enabled=can_set),
            )),
            Item(t("auto_profile"), toggle("auto_profile"), checked=lambda _: self.settings["auto_profile"]),
            Item(t("game_rules"), Menu(*rules, S, *assign)),
            Item(t("info"), Menu(
                info_item("dpi", "info_dpi"),
                info_item("polling_hz", "info_poll"),
                info_item("connection", "info_conn", lambda v: t(f"conn_{v}") if f"conn_{v}" in STRINGS["en"] else v),
                info_item("firmware", "info_fw"),
                S,
                Item(t("copy_info"), self.copy_info),
            )),
            Item(t("battery_report"), self.open_report),
            Item(t("refresh"), lambda *_: self.wake.set()),
            S,
            Item(t("settings"), Menu(
                Item(t("icon_bars"), setv("icon_style", "bars"), radio=True,
                     checked=lambda _: self.settings["icon_style"] == "bars"),
                Item(t("icon_number"), setv("icon_style", "number"), radio=True,
                     checked=lambda _: self.settings["icon_style"] == "number"),
                S,
                *[Item(t("update_every", label=t(f"u{sec}")), setv("update_seconds", sec), radio=True,
                       checked=lambda _, s=sec: self.settings["update_seconds"] == s) for sec in (30, 60, 300)],
                S,
                Item(t("hotkeys"), toggle("hotkeys", self.apply_hotkeys), checked=lambda _: self.settings["hotkeys"]),
                Item(t("notify_profile"), toggle("notify_profile_change"),
                     checked=lambda _: self.settings["notify_profile_change"]),
                Item(t("notify_full"), toggle("notify_full_charge"),
                     checked=lambda _: self.settings["notify_full_charge"]),
                Item(t("autostart"), lambda *_: (winutil.set_autostart(APP_NAME, not winutil.autostart_enabled(APP_NAME),
                                                                       Path(__file__).resolve()), self.icon.update_menu()),
                     checked=lambda _: winutil.autostart_enabled(APP_NAME)),
                Item(t("language"), Menu(
                    Item("Automatisk / Auto", set_lang("auto"), radio=True,
                         checked=lambda _: self.settings["language"] == "auto"),
                    Item("Dansk", set_lang("da"), radio=True, checked=lambda _: self.settings["language"] == "da"),
                    Item("English", set_lang("en"), radio=True, checked=lambda _: self.settings["language"] == "en"),
                )),
                S,
                Item(t("edit_settings"), lambda *_: open_path(SETTINGS_FILE)),
                Item(t("reload"), reload_cfg),
            )),
            Item(t("diagnostics"), Menu(
                Item(t("list_devices"), self.list_devices),
                Item(t("listen"), self.listen),
                Item(t("open_log"), lambda *_: open_path(LOG_FILE)),
                Item(t("open_battery_log"), lambda *_: BATTERY_CSV.exists() and open_path(BATTERY_CSV)),
                Item(t("open_folder"), lambda *_: open_path(DATA)),
            )),
            Item(t("open_launcher"), lambda *_: webbrowser.open("https://launcher.keychron.com")),
            Item(t("about", v=APP_VERSION), lambda *_: webbrowser.open(HOMEPAGE)),
            S,
            Item(t("quit"), self.quit),
        )

    def quit(self, *_):
        self.stop.set()
        self.wake.set()
        self.hotkeys.stop()
        self.icon.stop()

    def run(self):
        threading.Thread(target=self.poll_loop, daemon=True).start()
        threading.Thread(target=self.auto_loop, daemon=True).start()
        self.apply_hotkeys()
        log.info("%s %s started. Protocol: %s", APP_NAME, APP_VERSION, PROTOCOL_FILE)
        self.icon.run()


if __name__ == "__main__":
    if not winutil.single_instance(APP_NAME):
        sys.exit(0)
    TrayApp().run()
