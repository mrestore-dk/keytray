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
from osd import OSD
from protocol import EventListener, POLL_HZ
from usage import UsageStore, RawInputCounter, format_distance
import btbattery
import backup
from ui_server import UIServer
import updates

APP_NAME = "KeyTray"
APP_VERSION = "1.6.1"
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
STATE_FILE = DATA / "state.json"
SESSIONS_FILE = DATA / "sessions.json"
USAGE_FILE = DATA / "usage.json"
# protocol.json i datamappen overstyrer den indbyggede (til fremtidige firmwareændringer)
PROTOCOL_FILE = DATA / "protocol.json" if (DATA / "protocol.json").exists() else BUNDLE / "protocol.json"

DEFAULT_SETTINGS = {
    "language": "auto",
    "theme": "auto",
    # 1.6
    "profile_names": {},                    # fx {"1": "Skrivebord", "2": "BF6"}
    "profile_colors": {},                   # fx {"2": "#FFA24C"}
    "session_summary": True,                # opsummering når et spil lukkes
    "battery_packs": True,                  # hold styr på batteri A og B
    "pack_names": {},                       # fx {"A": "Pink", "B": "Lilla"}
    "pack_colors": {},                      # fx {"A": "#E2457E", "B": "#9B5CF0"}
    "widget": False,                        # mini-widget med batteri
    "widget_hide_fullscreen": True,
    "update_check": True,                   # spørg GitHub om nyeste version (én gang i døgnet)
    "update_seconds": 60,
    "icon_style": "bars",
    "low_battery_warning": 20,
    "notify_profile_change": True,
    "notify_full_charge": True,
    "hotkeys": True,
    "osd": True,
    "auto_profile": True,
    "default_profile": 1,
    "game_profiles": {"bf6.exe": 2},
    # 1.3
    "auto_profile_mode": "foreground",      # "foreground" = spillet skal være i forgrunden, "running" = bare køre
    "quiet_in_games": True,                 # hold almindelige beskeder tilbage, mens et spil er aktivt
    "osd_low_battery": True,                # batteriadvarsel som OSD oven på spillet
    "osd_low_battery_levels": [10, 5],
    "spare_battery_reminder": True,         # påmindelse om, at reservebatteriet i TurboLink bør være fuldt
    "spare_charge_hours": 2.0,
    "usage_tracking": True,                 # kilometer- og klik-tæller (gemmes kun lokalt)
    "bt_devices": True,                     # batteri for andre Keychron-enheder via Bluetooth
    "bt_filter": "Keychron",
    "polling_control": False,               # må KeyTray ændre polling-raten?
    "polling_rules": {"bf6.exe": 8000},
    "desktop_polling": 0,                   # 0 = rør ikke polling-raten uden for spil
    "battery_saver": False,
    "battery_saver_below": 20,
    "battery_saver_hz": 1000,
    "light_control": False,                 # må KeyTray ændre lysstyrken? (eksperimentel)
    "night_light": False,
    "night_from": "22:00",
    "night_to": "07:00",
    "night_brightness": 0,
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


def load_state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(st: dict) -> None:
    try:
        STATE_FILE.write_text(json.dumps(st, indent=2), encoding="utf-8")
    except OSError:
        pass


def in_window(now_hm: str, start: str, end: str) -> bool:
    """Om klokken er inden for et tidsrum, også hen over midnat."""
    return start <= now_hm < end if start <= end else (now_hm >= start or now_hm < end)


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


def make_icon(level, charging, style, connected, sleeping=False) -> Image.Image:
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
    if sleeping and connected:
        # måne: musen sover (via TurboLink/modtager)
        d.ellipse([36, 32, 62, 58], fill=(150, 160, 255))
        d.ellipse([42, 28, 66, 52], fill=(0, 0, 0, 0))
    elif charging:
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
        self.sleeping = False
        self.last_change: str | None = None
        self.state = load_state()
        self.game_active = False
        self.active_game: str | None = None
        self.osd_warned: set = set()
        self.prev_level: int | None = None
        self.last_polling_target: int | None = None
        self.avail_hz: list[int] = []
        self.last_light: int | None = None
        self.bt: list[tuple[str, int]] = []
        self.usage = UsageStore(USAGE_FILE)
        self.counter = RawInputCounter(self.usage, lambda: self.info.get("dpi"))
        self.data_dir = DATA
        self.session: dict | None = None
        self.update_info: dict | None = None
        self._last_tick = time.time()
        self.ui = UIServer(self, BUNDLE / "ui.html")
        self.osd = OSD(self.settings["osd"])
        self.events = EventListener(self.proto, self.on_event)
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
        return make_icon(self.level, self.charging, self.settings["icon_style"], self.connected, self.sleeping)

    def _remaining(self) -> str | None:
        h = self.tracker.hours_left()
        return self.t("remaining", time=format_hours(h, self.t.lang)) if h else None

    def _tooltip(self) -> str:
        if not self.connected:
            return self.t("tooltip_off", name=DEVICE_NAME)
        parts = [DEVICE_NAME + (" · TurboLink" if self.info.get("dock") else "")]
        if self.sleeping:
            parts.append(self.t("sleeping"))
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

    def notify(self, msg: str, important: bool = False):
        if self.settings.get("quiet_in_games") and self.game_active and not important:
            log.info("Quiet (game active): %s", msg)
            return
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
                self.sleeping = False
                self.tracker.add(self.level, self.charging, self.profile)
                self._check_swap()
                if self.settings["polling_control"]:
                    try:
                        self.avail_hz = self.proto.available_hz()
                    except (ProtocolError, KeyError):
                        self.avail_hz = []
            except ProtocolError as e:
                log.warning("get_info: %s", e)
        elif not self.connected:
            self.info = {}
            self.sleeping = False
        if was != self.connected:
            log.info("Connected: %s", self.connected)
        self._battery_notifications()
        self._refresh_ui()

    def on_event(self, ev: dict):
        """Beskeder, musen/docken sender selv: opdater straks og vis evt. OSD."""
        t = self.t
        if ev["type"] == "profile":
            old = self.profile
            self.info["profile"] = ev["profile"]
            if old and old != ev["profile"]:
                self.osd.show(self.profile_label(ev["profile"]), t("osd_profile_sub"), self.profile_color(ev["profile"]))
                log.info("Profile changed on device: %s", ev["profile"])
        elif ev["type"] == "base":
            was_sleeping = self.sleeping
            self.sleeping = self.proto.dock_mode() and not ev["awake"]
            if self.sleeping:
                if not was_sleeping:
                    log.info("Mouse is sleeping")
            else:
                old_dpi, old_hz = self.info.get("dpi"), self.info.get("polling_hz")
                for k in ("battery", "charging"):
                    self.info[k] = ev[k]
                self._check_swap()
                if ev["dpi"]:
                    self.info["dpi"] = ev["dpi"]
                if ev["polling_hz"]:
                    self.info["polling_hz"] = ev["polling_hz"]
                changed_dpi = old_dpi and ev["dpi"] and ev["dpi"] != old_dpi
                changed_hz = old_hz and ev["polling_hz"] and ev["polling_hz"] != old_hz
                if changed_dpi or changed_hz:
                    self.last_change = (f"{self.info.get('dpi', '–')} DPI · {self.info.get('polling_hz', '–')} Hz"
                                        f" ({time.strftime('%H:%M')})")
                    self.osd.show(f"{self.info.get('dpi', '–')} DPI",
                                  f"{self.info.get('polling_hz', '–')} Hz", "#4cc8c0")
                if was_sleeping:
                    self.wake.set()
            self._battery_notifications()
        self._refresh_ui()

    def _battery_notifications(self):
        lvl, lim = self.level, self.settings["low_battery_warning"]
        if lvl is None:
            return
        if not self.charging:
            self.notified_full = False
            if lvl <= lim and not self.warned_low:
                self.notify(self.t("low_battery", level=lvl), important=True)
                self.warned_low = True
            elif lvl > lim + 5:
                self.warned_low = False
            if self.settings["osd_low_battery"] and self.game_active:
                for th in sorted(self.settings["osd_low_battery_levels"], reverse=True):
                    if lvl <= th and th not in self.osd_warned:
                        self.osd_warned.update(x for x in self.settings["osd_low_battery_levels"] if x >= th)
                        self.osd.show(self.t("osd_low", level=lvl), self.t("osd_low_sub"), "#eb4646", seconds=4.0)
                        break
            if lvl > max(self.settings["osd_low_battery_levels"] or [0]) + 5:
                self.osd_warned.clear()
        else:
            self.warned_low = False
            self.osd_warned.clear()
            if lvl >= 100 and not self.notified_full and self.settings["notify_full_charge"]:
                self.notify(self.t("full_battery"))
                self.notified_full = True

    # ---------- reservebatteri ----------
    def _check_swap(self):
        lvl = self.level
        if lvl is None:
            return
        prev = self.prev_level
        if prev is not None and not self.charging:
            if lvl >= prev + 10:
                self.mark_swap(auto=True)
            elif lvl < prev:
                drop = prev - lvl
                if self.session:
                    self.session["drain"] += drop
                if self.settings["battery_packs"]:
                    self._pack()["drop"] += drop
                    save_state(self.state)
        self.prev_level = lvl

    def mark_swap(self, *_, auto: bool = False):
        now = time.time()
        recent = now - self.state.get("last_swap", 0) < 600  # undgå dobbelt skift (manuelt + automatisk)
        self.state["last_swap"] = now
        self.state["spare_notified"] = False
        if self.settings["battery_packs"] and not recent:
            new = "B" if self.state.get("pack", "A") == "A" else "A"
            self.state["pack"] = new
            self._pack()["swaps"] += 1
            self.osd.show(self.t("pack_now_named", name=self.pack_label(new)), self.t("pack_sub"), self.pack_color(new))
        save_state(self.state)
        log.info("Battery swap registered (%s), pack %s", "auto" if auto else "manual", self.state.get("pack"))
        self.icon.update_menu()

    # ---------- batteri A/B ----------
    def _pack(self, p: str | None = None) -> dict:
        packs = self.state.setdefault("packs", {})
        p = p or self.state.setdefault("pack", "A")
        return packs.setdefault(p, {"drop": 0.0, "hours": 0.0, "swaps": 0})

    def pack_label(self, p: str) -> str:
        name = self.settings["pack_names"].get(p, "").strip()
        return name or self.t("pack_" + p.lower())

    def pack_color(self, p: str) -> str:
        return self.settings["pack_colors"].get(p) or "#7FE0C8"

    def set_pack(self, p: str):
        self.state["pack"] = p
        self._pack()
        save_state(self.state)
        self.icon.update_menu()

    def _pack_tick(self, dt: float):
        if self.settings["battery_packs"] and self.connected and not self.sleeping and not self.charging \
                and self.level is not None and 0 < dt <= 600:
            self._pack()["hours"] += dt / 3600

    def pack_stats(self) -> dict:
        out = {}
        for p in ("A", "B"):
            d = self._pack(p)
            rate = d["drop"] / d["hours"] if d["hours"] >= 1 and d["drop"] >= 5 else None
            out[p] = {"label": self.pack_label(p), "color": self.settings["pack_colors"].get(p),
                      "name": self.settings["pack_names"].get(p, ""),
                      "runtime": round(100 / rate, 1) if rate else None, "hours": round(d["hours"], 1),
                      "swaps": d["swaps"], "rate": round(rate, 2) if rate else None}
        a, b = out["A"]["runtime"], out["B"]["runtime"]
        worn = None
        if a and b and min(a, b) < max(a, b) * 0.85:
            worn = self.pack_label("A" if a < b else "B")
        return {"current": self.state.get("pack", "A"), "packs": out, "worn": worn}

    # ---------- spilsessioner ----------
    def _session_tick(self, running: set):
        known = {k.lower() for k in self.settings["game_profiles"]} | {k.lower() for k in self.settings["polling_rules"]}
        games = sorted(known & running)
        if self.session is None and games:
            tot = self.usage.totals()
            self.session = {"game": games[0], "start": time.time(), "battery_start": self.level, "drain": 0,
                            "inches0": tot["inches"], "clicks0": tot["clicks"]}
            log.info("Session started: %s", games[0])
        elif self.session and self.session["game"] not in running:
            self._end_session()

    def _end_session(self):
        s, self.session = self.session, None
        dur = time.time() - s["start"]
        tot = self.usage.totals()
        rec = {"game": s["game"], "start": time.strftime("%Y-%m-%d %H:%M", time.localtime(s["start"])),
               "minutes": round(dur / 60), "drain": int(s["drain"]),
               "meters": round((tot["inches"] - s["inches0"]) * 0.0254), "clicks": tot["clicks"] - s["clicks0"]}
        if dur < 120:
            return
        try:
            data = json.loads(SESSIONS_FILE.read_text(encoding="utf-8")) if SESSIONS_FILE.exists() else []
        except Exception:
            data = []
        data = (data + [rec])[-300:]
        SESSIONS_FILE.write_text(json.dumps(data, indent=1), encoding="utf-8")
        log.info("Session ended: %s", rec)
        if self.settings["session_summary"]:
            self.notify(self.t("session_done", game=rec["game"].removesuffix(".exe"),
                               dur=format_hours(dur / 3600, self.t.lang), drain=rec["drain"],
                               dist=format_distance(rec["meters"] / 0.0254), clicks=f"{rec['clicks']:,}".replace(",", ".")))

    def sessions(self, n: int = 10) -> list:
        try:
            return json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))[-n:][::-1]
        except Exception:
            return []

    # ---------- profilnavne ----------
    def profile_label(self, n) -> str:
        name = self.settings["profile_names"].get(str(n), "").strip()
        return name or self.t("profile", n=n)

    def profile_color(self, n) -> str:
        return self.settings["profile_colors"].get(str(n)) or "#C9B8F0"

    # ---------- opdateringer ----------
    def update_loop(self):
        if self.stop.wait(20):
            return
        while not self.stop.is_set():
            if self.settings["update_check"]:
                rel = updates.latest_release()
                if rel and updates.newer(rel["version"], APP_VERSION):
                    self.update_info = rel
                    if self.state.get("notified_version") != rel["version"]:
                        self.state["notified_version"] = rel["version"]
                        save_state(self.state)
                        self.notify(self.t("update_available", v=rel["version"]), important=True)
                    self.rebuild_menu()
                self.state["last_update_check"] = time.time()
                save_state(self.state)
            self.stop.wait(24 * 3600)

    def open_update(self, *_):
        if self.update_info:
            webbrowser.open(self.update_info["url"] or HOMEPAGE + "/releases")

    # ---------- mini-widget ----------
    def widget_state(self) -> dict:
        hide = not self.settings["widget"] or (self.settings["widget_hide_fullscreen"] and winutil.foreground_fullscreen())
        return {"show": not hide, "level": self.level, "charging": self.charging, "connected": self.connected,
                "sleeping": self.sleeping, "profile": self.profile_label(self.profile) if self.profile else "",
                "color": self.profile_color(self.profile) if self.profile else "#C9B8F0",
                "pos": self.state.get("widget_pos")}

    def save_widget_pos(self, x: int, y: int):
        self.state["widget_pos"] = [x, y]
        save_state(self.state)

    def spare_status(self) -> str:
        last = self.state.get("last_swap")
        if not last:
            return self.t("spare_unknown")
        left = self.settings["spare_charge_hours"] * 3600 - (time.time() - last)
        if left <= 0:
            return self.t("spare_full")
        return self.t("spare_charging", time=format_hours(left / 3600, self.t.lang))

    def spare_pct(self) -> int | None:
        last = self.state.get("last_swap")
        if not last:
            return None
        return int(min(100, (time.time() - last) / (self.settings["spare_charge_hours"] * 3600) * 100))

    def _spare_reminder(self):
        last = self.state.get("last_swap")
        if (self.settings["spare_battery_reminder"] and last and not self.state.get("spare_notified")
                and time.time() - last >= self.settings["spare_charge_hours"] * 3600):
            self.state["spare_notified"] = True
            save_state(self.state)
            self.notify(self.t("spare_ready"))

    # ---------- spil, polling og lys ----------
    def _scan_games(self) -> tuple[str | None, set]:
        fg = (winutil.foreground_exe() or "").lower() or None
        try:
            running = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
        except Exception:
            running = set()
        known = {k.lower() for k in self.settings["game_profiles"]} | \
                {k.lower() for k in self.settings["polling_rules"]}
        if self.settings["auto_profile_mode"] == "foreground" and fg is not None:
            active = fg if fg in known else None
        else:
            active = next((g for g in sorted(known) if g in running), None)
        return active, running

    def polling_target(self) -> tuple[int | None, str]:
        st = self.settings
        if st["battery_saver"] and self.level is not None and not self.charging \
                and self.level <= st["battery_saver_below"]:
            return int(st["battery_saver_hz"]), self.t("battery_saver")
        rules = {k.lower(): v for k, v in st["polling_rules"].items()}
        if self.active_game and self.active_game in rules:
            return int(rules[self.active_game]), self.active_game
        if st["desktop_polling"]:
            return int(st["desktop_polling"]), self.t("default")
        return self.state.get("restore_hz"), self.t("default")

    def apply_polling(self, hz: int, reason: str = "", remember: bool = True):
        try:
            if remember and "restore_hz" not in self.state and self.info.get("polling_hz"):
                self.state["restore_hz"] = self.info["polling_hz"]  # gendannes, når reglen ophører
                save_state(self.state)
            self.proto.set_polling_hz(hz)
            self.info["polling_hz"] = hz
            self.osd.show(f"{hz} Hz", reason or self.t("polling"), "#4cc8c0")
            log.info("Polling %s Hz (%s)", hz, reason)
        except ProtocolError as e:
            self.notify(self.t("polling_failed", e=e))
            log.warning("set_polling: %s", e)
        self._refresh_ui()

    def _auto_polling(self):
        if not (self.settings["polling_control"] and self.connected and not self.sleeping):
            self.last_polling_target = None
            return
        target, why = self.polling_target()
        if target == self.last_polling_target:
            return
        self.last_polling_target = target
        if target and target != self.info.get("polling_hz"):
            restoring = why == self.t("default") and target == self.state.get("restore_hz")
            self.apply_polling(target, why, remember=not restoring)
            if restoring:
                self.state.pop("restore_hz", None)
                save_state(self.state)

    def set_brightness(self, value: int | None, reason: str = ""):
        """Via TurboLink styres dockens lys; ellers musens eget lys."""
        if value is None:
            return
        dock = bool(self.info.get("dock"))
        key = "day_brightness_dock" if dock else "day_brightness"
        try:
            cur = self.proto.get_dock_light() if dock else self.proto.get_light()
            if self.state.get(key) is None and cur["brightness"]:
                self.state[key] = cur["brightness"]
                save_state(self.state)
            if dock:
                self.proto.set_dock_brightness(value, cur)
            else:
                self.proto.set_light_brightness(value, cur)
            self.last_light = value
            log.info("Light brightness %s (%s, %s)", value, "dock" if dock else "mouse", reason)
        except (ProtocolError, KeyError) as e:
            log.warning("light: %s", e)
            if reason == "manual":
                self.notify(self.t("light_failed", e=e))

    def light_off(self, *_):
        threading.Thread(target=self.set_brightness, args=(0, "manual"), daemon=True).start()

    def _day_key(self) -> str:
        return "day_brightness_dock" if self.info.get("dock") else "day_brightness"

    def light_on(self, *_):
        threading.Thread(target=self.set_brightness, args=(self.state.get(self._day_key()), "manual"),
                         daemon=True).start()

    def toggle_charge_indicator(self, *_):
        def run():
            try:
                on = self.proto.get_charge_indicator()
                self.proto.set_charge_indicator(not on)
                self.state["charge_indicator"] = not on
                save_state(self.state)
                self.osd.show(self.t("charge_ind_on") if not on else self.t("charge_ind_off"), "TurboLink 8K")
            except (ProtocolError, KeyError) as e:
                self.notify(self.t("light_failed", e=e))
            self.icon.update_menu()
        threading.Thread(target=run, daemon=True).start()

    def _auto_light(self):
        st = self.settings
        if not (st["light_control"] and st["night_light"] and self.connected and not self.sleeping):
            return
        night = in_window(time.strftime("%H:%M"), st["night_from"], st["night_to"])
        want = st["night_brightness"] if night else self.state.get(self._day_key())
        if want is not None and want != self.last_light:
            self.set_brightness(want, "night" if night else "day")

    # ---------- Bluetooth-enheder ----------
    def bt_loop(self):
        while not self.stop.is_set():
            if self.settings["bt_devices"]:
                self.bt = btbattery.query(self.settings["bt_filter"])
                self.icon.update_menu()
            self.stop.wait(300)

    # ---------- programvindue ----------
    def open_window(self, *_):
        try:
            self.ui.open_window()
        except Exception:
            log.exception("Could not open window")

    def ui_state(self) -> dict:
        i = self.info
        today = self.usage.today()
        return {
            "version": APP_VERSION, "author": AUTHOR, "device": DEVICE_NAME, "lang": self.t.lang,
            "connected": self.connected, "sleeping": self.sleeping,
            "info": {k: i.get(k) for k in ("battery", "charging", "profile", "profile_count", "dpi", "polling_hz",
                                            "connection", "firmware", "dock", "dock_firmware")},
            "remaining": None if self.charging else self._remaining(),
            "last_change": self.last_change, "spare": self.spare_status() if i.get("dock") else None,
            "spare_pct": self.spare_pct(),
            "avail_hz": self.avail_hz, "bt": self.bt, "active_game": self.active_game,
            "usage_today": {"dist": format_distance(today["inches"]),
                            "clicks": today["left"] + today["right"] + today["other"]},
            "usage_total": format_distance(self.usage.totals()["inches"]),
            "autostart": winutil.autostart_enabled(APP_NAME),
            "profile_labels": {str(n): self.profile_label(n) for n in range(1, (i.get("profile_count") or 5) + 1)},
            "sessions": self.sessions(8), "session_active": self.session["game"] if self.session else None,
            "packs": self.pack_stats(), "update": self.update_info,
            "settings": self.settings,
        }

    def change_setting(self, key: str, value):
        self.settings[key] = value
        if key == "language":
            self.t.set(value)
        elif key == "osd":
            self.osd.enabled = value
        elif key == "hotkeys":
            self.apply_hotkeys()
        elif key == "usage_tracking" and value:
            self.counter.start()
        elif key in ("polling_control", "auto_profile", "auto_profile_mode", "desktop_polling", "battery_saver"):
            self.last_auto_target = None
            self.last_polling_target = None
        self.settings_changed()

    def settings_changed(self):
        save_settings(self.settings)
        self.last_auto_target = None
        self.last_polling_target = None
        self.rebuild_menu()
        self._refresh_ui()
        self.wake.set()

    def build_report_file(self) -> Path:
        self.usage.flush()
        return build_report(BATTERY_CSV, DATA / "battery_report.html", self.t.lang,
                            APP_NAME, AUTHOR, DEVICE_NAME, usage=self.usage.days, sessions=self.sessions(20),
                            profile_names={str(n): self.profile_label(n) for n in range(1, 9)},
                            profile_colors=self.settings["profile_colors"])

    def open_folder(self):
        open_path(DATA)

    def toggle_autostart(self, *_):
        winutil.set_autostart(APP_NAME, not winutil.autostart_enabled(APP_NAME), Path(__file__).resolve())
        self.icon.update_menu()

    # ---------- backup ----------
    def export_settings(self, *_):
        out = backup.export(DATA, APP_VERSION)
        self.notify(self.t("exported", f=out.name), important=True)
        backup.reveal(out)

    def import_settings(self, *_):
        def run():
            p = backup.pick_file(self.t("import_title"))
            if not p:
                return
            try:
                files = backup.import_file(p, DATA)
                self.settings = load_settings()
                self.state = load_state()
                self.t.set(self.settings["language"])
                self.rebuild_menu()
                self.notify(self.t("imported", n=len(files)), important=True)
            except Exception as e:
                self.notify(self.t("config_error", e=e), important=True)
        threading.Thread(target=run, daemon=True).start()

    def apply_profile(self, n: int, reason: str = ""):
        try:
            self.proto.set_profile(n)
            self.info["profile"] = n
            if self.settings["notify_profile_change"]:
                self.notify(self.profile_label(n) + (f" ({reason})" if reason else ""))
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
        if key == "K":
            self.open_window()
            return
        if key == "0":
            self.next_profile(self.t("hotkey"))
        elif key.isdigit() and 1 <= int(key) <= self.profile_count:
            self.apply_async(int(key), self.t("hotkey"))

    # ---------- spilregler ----------
    def auto_target(self) -> tuple[int, str]:
        games = {k.lower(): v for k, v in self.settings["game_profiles"].items()}
        if self.active_game and self.active_game in games:
            return int(games[self.active_game]), self.active_game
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

    def assign_polling(self, hz: int):
        def run():
            self.notify(self.t("assign_started_hz", hz=hz), important=True)
            time.sleep(5)
            exe = winutil.foreground_exe()
            if not exe or exe.lower() in ("explorer.exe", "keytray.exe", "python.exe", "pythonw.exe"):
                return
            self.settings["polling_rules"][exe.lower()] = hz
            save_settings(self.settings)
            self.last_polling_target = None
            self.notify(self.t("assigned_hz", exe=exe, hz=hz), important=True)
            self.rebuild_menu()
        threading.Thread(target=run, daemon=True).start()

    def remove_polling_rule(self, exe: str):
        self.settings["polling_rules"].pop(exe, None)
        save_settings(self.settings)
        self.last_polling_target = None
        self.rebuild_menu()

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
            try:
                self.active_game, running = self._scan_games()
                now = time.time()
                self._pack_tick(now - self._last_tick)
                self._last_tick = now
                self._session_tick(running)
                self.game_active = self.active_game is not None
                self._spare_reminder()
                self._auto_light()
                if self.settings["auto_profile"] and self.proto.supports("set_profile") and self.connected \
                        and not self.sleeping:
                    target, why = self.auto_target()
                    if target != self.last_auto_target:  # kun ved ændring, så manuelle valg bevares
                        self.last_auto_target = target
                        if target != self.profile:
                            self.apply_profile(target, why)
                else:
                    self.last_auto_target = None
                self._auto_polling()
            except Exception:
                log.exception("Auto loop failed")

    def apply_hotkeys(self):
        if self.settings["hotkeys"]:
            self.hotkeys.start("0123456789K")
        else:
            self.hotkeys.stop()

    # ---------- diagnostik ----------
    def info_text(self) -> str:
        i = self.info
        lines = [f"{APP_NAME} {APP_VERSION} ({AUTHOR})", DEVICE_NAME]
        for k in ("battery", "charging", "profile", "profile_count", "dpi", "polling_hz",
                  "connection", "firmware", "pid", "dock_firmware", "dock_pid"):
            if i.get(k) is not None:
                lines.append(f"{k}: {i[k]}")
        return "\n".join(lines)

    def open_report(self, *_):
        def run():
            try:
                self.usage.flush()
                out = build_report(BATTERY_CSV, DATA / "battery_report.html", self.t.lang,
                                   APP_NAME, AUTHOR, DEVICE_NAME, usage=self.usage.days)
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
            if self.sleeping:
                return t("sleeping") + (f" · {t('battery', level=self.level)}" if self.level is not None else "")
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
        profiles = [Item(lambda _, n=n: f"{n}  {self.profile_label(n)}",
                         lambda *_, n=n: self.apply_async(n, t("manual")),
                         checked=lambda _, n=n: self.profile == n, radio=True, enabled=can_set,
                         visible=lambda _, n=n: n <= self.profile_count)
                    for n in range(1, 9)]

        rules = [Item(f"{exe} → {t('profile', n=p)}", Menu(Item(t("remove_rule", exe=exe),
                      lambda *_, e=exe: self.remove_rule(e))))
                 for exe, p in sorted(self.settings["game_profiles"].items())] or \
                [Item(t("no_rules"), None, enabled=False)]
        assign = [Item(t("assign_active", n=n), lambda *_, n=n: self.assign_active(n)) for n in range(1, 6)]

        hz_all = [500, 1000, 2000, 4000, 8000, 125, 250]
        prules = [Item(f"{exe} → {hz} Hz", Menu(Item(t("remove_rule", exe=exe),
                       lambda *_, e=exe: self.remove_polling_rule(e))))
                  for exe, hz in sorted(self.settings["polling_rules"].items())] or \
                 [Item(t("no_rules"), None, enabled=False)]
        polling_items = [
            Item(lambda _: t("polling_now", hz=self.info.get("polling_hz") or "–"), None, enabled=False),
            S,
            *[Item(f"{hz} Hz", lambda *_, h=hz: threading.Thread(target=self.apply_polling,
                                                                  args=(h, t("manual"), False), daemon=True).start(),
                   checked=lambda _, h=hz: self.info.get("polling_hz") == h, radio=True,
                   visible=lambda _, h=hz: h in self.avail_hz) for hz in hz_all],
            S,
            Item(t("polling_rules"), Menu(*prules, S, *[
                Item(t("assign_active_hz", hz=hz), lambda *_, h=hz: self.assign_polling(h),
                     visible=lambda _, h=hz: h in self.avail_hz) for hz in hz_all])),
            Item(t("desktop_polling"), Menu(
                Item(t("no_change"), setv("desktop_polling", 0), radio=True,
                     checked=lambda _: not self.settings["desktop_polling"]),
                *[Item(f"{hz} Hz", setv("desktop_polling", hz), radio=True,
                       checked=lambda _, h=hz: self.settings["desktop_polling"] == h,
                       visible=lambda _, h=hz: h in self.avail_hz) for hz in hz_all])),
            Item(lambda _: t("battery_saver_item", below=self.settings["battery_saver_below"],
                             hz=self.settings["battery_saver_hz"]),
                 toggle("battery_saver"), checked=lambda _: self.settings["battery_saver"]),
        ]

        return Menu(
            Item(t("open_app") + "\tCtrl+Alt+K", self.open_window, default=True),
            Item(lambda _: t("update_item", v=(self.update_info or {}).get("version", "")), self.open_update,
                 visible=lambda _: bool(self.update_info)),
            S,
            Item(batt_text, None, enabled=False),
            Item(lambda _: t("active_profile", p=self.profile_label(self.profile) if self.profile else "?"), None, enabled=False),
            S,
            Item(lambda _: t("dock_title"), Menu(
                Item(lambda _: t("dock_mouse_sleeping") if self.sleeping else t("dock_mouse_awake"), None, enabled=False),
                Item(lambda _: t("dock_fw", v=self.info.get("dock_firmware") or "–"), None, enabled=False),
                Item(lambda _: t("dock_mouse_fw", v=self.info.get("firmware") or "–"), None, enabled=False),
                Item(lambda _: t("dock_last", v=self.last_change or t("dock_none")), None, enabled=False),
                S,
                Item(lambda _: t("spare_label", v=self.spare_status()), None, enabled=False),
                Item(t("spare_mark"), self.mark_swap),
                Item(lambda _: t("pack_in_use", p=self.pack_label(self.state.get("pack", "A"))), Menu(
                    Item(lambda _: self.pack_label("A"), lambda *_: self.set_pack("A"), radio=True, checked=lambda _: self.state.get("pack", "A") == "A"),
                    Item(lambda _: self.pack_label("B"), lambda *_: self.set_pack("B"), radio=True, checked=lambda _: self.state.get("pack") == "B"),
                ), visible=lambda _: self.settings["battery_packs"]),
                S,
                Item(t("dock_update"), lambda *_: webbrowser.open("https://launcher.keychron.com")),
            ), visible=lambda _: bool(self.info.get("dock"))),
            S,
            Item(t("switch_profile"), Menu(
                *profiles,
                S,
                Item(t("next_profile") + "\tCtrl+Alt+0", lambda *_: self.next_profile(t("manual")), enabled=can_set),
            )),
            Item(t("auto_profile"), toggle("auto_profile"), checked=lambda _: self.settings["auto_profile"]),
            Item(t("game_rules"), Menu(
                *rules, S, *assign, S,
                Item(t("mode_foreground"), setv("auto_profile_mode", "foreground"), radio=True,
                     checked=lambda _: self.settings["auto_profile_mode"] == "foreground"),
                Item(t("mode_running"), setv("auto_profile_mode", "running"), radio=True,
                     checked=lambda _: self.settings["auto_profile_mode"] == "running"),
            )),
            Item(t("polling"), Menu(*polling_items), visible=lambda _: self.settings["polling_control"]),
            Item(t("info"), Menu(
                info_item("dpi", "info_dpi"),
                info_item("polling_hz", "info_poll"),
                info_item("connection", "info_conn", lambda v: t(f"conn_{v}") if f"conn_{v}" in STRINGS["en"] else v),
                info_item("firmware", "info_fw"),
                Item(lambda _: t("info_dock_fw", v=self.info.get("dock_firmware") or "–"), None, enabled=False,
                     visible=lambda _: bool(self.info.get("dock"))),
                Item(lambda _: t("usage_today", d=format_distance(self.usage.today()["inches"]),
                                 c=f"{sum(self.usage.today()[k] for k in ('left', 'right', 'other')):,}".replace(",", ".")),
                     None, enabled=False, visible=lambda _: self.settings["usage_tracking"]),
                S,
                Item(t("copy_info"), self.copy_info),
            )),
            Item(t("other_devices"), Menu(lambda: (
                [Item(f"{n}: {v}%", None, enabled=False) for n, v in self.bt] or
                [Item(t("no_bt"), None, enabled=False)])), visible=lambda _: self.settings["bt_devices"]),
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
                Item(t("widget_toggle"), toggle("widget"), checked=lambda _: self.settings["widget"]),
                Item(t("osd_toggle"), toggle("osd", lambda: setattr(self.osd, "enabled", self.settings["osd"])),
                     checked=lambda _: self.settings["osd"]),
                Item(t("notify_full"), toggle("notify_full_charge"),
                     checked=lambda _: self.settings["notify_full_charge"]),
                Item(t("quiet_games"), toggle("quiet_in_games"), checked=lambda _: self.settings["quiet_in_games"]),
                Item(t("osd_low_toggle"), toggle("osd_low_battery"), checked=lambda _: self.settings["osd_low_battery"]),
                Item(t("spare_toggle"), toggle("spare_battery_reminder"),
                     checked=lambda _: self.settings["spare_battery_reminder"]),
                Item(t("usage_toggle"), toggle("usage_tracking", lambda: self.counter.start() if self.settings["usage_tracking"] else None),
                     checked=lambda _: self.settings["usage_tracking"]),
                Item(t("bt_toggle"), toggle("bt_devices"), checked=lambda _: self.settings["bt_devices"]),
                S,
                Item(t("polling_control"), toggle("polling_control", lambda: self.wake.set()),
                     checked=lambda _: self.settings["polling_control"]),
                Item(t("light"), Menu(
                    Item(t("light_control"), toggle("light_control"), checked=lambda _: self.settings["light_control"]),
                    S,
                    Item(t("light_off"), self.light_off, enabled=lambda _: self.settings["light_control"]),
                    Item(t("light_on"), self.light_on,
                         enabled=lambda _: self.settings["light_control"] and self.state.get(self._day_key()) is not None),
                    Item(lambda _: t("light_target_dock") if self.info.get("dock") else t("light_target_mouse"),
                         None, enabled=False),
                    Item(t("charge_ind"), self.toggle_charge_indicator,
                         checked=lambda _: self.state.get("charge_indicator", True),
                         enabled=lambda _: self.settings["light_control"],
                         visible=lambda _: bool(self.info.get("dock"))),
                    Item(lambda _: t("night_light", a=self.settings["night_from"], b=self.settings["night_to"]),
                         toggle("night_light"), checked=lambda _: self.settings["night_light"],
                         enabled=lambda _: self.settings["light_control"]),
                )),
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
                Item(t("export"), self.export_settings),
                Item(t("import"), self.import_settings),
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
        self.ui.stop()
        self.counter.stop()
        self.events.stop.set()
        self.stop.set()
        self.wake.set()
        self.hotkeys.stop()
        self.icon.stop()

    def run(self):
        threading.Thread(target=self.poll_loop, daemon=True).start()
        threading.Thread(target=self.auto_loop, daemon=True).start()
        self.apply_hotkeys()
        self.events.start()
        threading.Thread(target=self.bt_loop, daemon=True).start()
        self.ui.start()
        threading.Thread(target=self.update_loop, daemon=True).start()
        self.osd.start_widget(self.widget_state, self.save_widget_pos, self.open_window)
        if self.settings["usage_tracking"]:
            self.counter.start()
        log.info("%s %s started. Protocol: %s", APP_NAME, APP_VERSION, PROTOCOL_FILE)
        self.icon.run()


if __name__ == "__main__":
    if not winutil.single_instance(APP_NAME):
        sys.exit(0)
    TrayApp().run()
