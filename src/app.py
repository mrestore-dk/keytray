"""KeyTray by mrestore: batteri, profiler og musinfo for Keychron G6 HE i Windows' proceslinje.

Uofficielt værktøj. Ikke tilknyttet eller godkendt af Keychron.
"""
from __future__ import annotations

import json
import logging
import os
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
from protocol import EventListener
from usage import UsageStore, RawInputCounter, format_distance
import btbattery
import background
import backup
import cli
from ui_server import UIServer
import storage
import updates
import window
import wrapped
from icons import GameIcons

APP_NAME = "KeyTray"
APP_VERSION = "1.10.1"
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
# manualen: lagt med i exe-filen, eller docs-mappen i repoet under udvikling
DOCS = BUNDLE / "docs" if (BUNDLE / "docs" / "MANUAL.md").exists() else BUNDLE.parent / "docs"
DATA = data_dir()
SETTINGS_FILE = DATA / "settings.json"
LOG_FILE = DATA / "keytray.log"
BATTERY_CSV = DATA / "battery_log.csv"
STATE_FILE = DATA / "state.json"
SESSIONS_FILE = DATA / "sessions.json"
USAGE_FILE = DATA / "usage.json"
# protocol.json i datamappen overstyrer den indbyggede (til fremtidige firmwareændringer)
PROTOCOL_FILE = DATA / "protocol.json" if (DATA / "protocol.json").exists() else BUNDLE / "protocol.json"

DIST_MILESTONES = [(330, "m_eiffel"), (1000, "m_1k"), (5000, "m_5k"), (10000, "m_10k"), (21097, "m_half"),
                   (42195, "m_marathon"), (100000, "m_100k"), (250000, "m_250k"), (500000, "m_500k"),
                   (1000000, "m_1000k")]
CLICK_MILESTONES = [10_000, 50_000, 100_000, 250_000, 500_000, 1_000_000, 2_000_000, 5_000_000, 10_000_000]

DEFAULT_SETTINGS = {
    "language": "auto",
    # 1.7
    "milestones": True,                     # besked ved fx 42,2 km eller 1 mio. klik
    "weekly_summary": True,                 # opsummering søndag aften
    "game_sens": 0.0,                       # til sensitivitetsberegneren
    "mica": True,                           # Windows 11-glas bag vinduet (mørke temaer)
    "native_window": True,                  # eget vindue med WebView2 (ellers Edge)
    # 1.8
    "pregame_warning": True,                # advarsel før du plejer at spille, hvis batteriet ikke holder
    "theme": "auto",
    "bg_image": False,                      # egen baggrund i vinduet
    "bg_version": 0,                        # skifter, når billedet skiftes (så vinduet henter det nye)
    "bg_dim": 55,                           # mørklægning i procent, så teksten kan læses
    "bg_blur": 0,                           # sløring i pixels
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


# temaer, der har skiftet navn (1.8.1)
THEME_RENAMES = {"super-mario": "red-plumber", "mario-pipe": "green-pipe", "bowser-castle": "lava-castle",
                 "star-power": "golden-star", "heimdal-xtp": "electric-blue"}


def load_settings() -> dict:
    s = json.loads(json.dumps(DEFAULT_SETTINGS))
    saved = storage.read_json(SETTINGS_FILE, {})
    for k, v in saved.items():
        # en værdi af forkert type (fx håndredigeret) ignoreres, så standarden bruges
        if k in DEFAULT_SETTINGS and DEFAULT_SETTINGS[k] is not None and v is not None \
                and not isinstance(v, type(DEFAULT_SETTINGS[k])) \
                and not (isinstance(DEFAULT_SETTINGS[k], float) and isinstance(v, int)):
            log.warning("settings.json: %s has the wrong type, using default", k)
            continue
        s[k] = v
    s["theme"] = THEME_RENAMES.get(s.get("theme"), s.get("theme"))
    save_settings(s)
    return s


def save_settings(s: dict) -> None:
    storage.write_json(SETTINGS_FILE, s)


def load_state() -> dict:
    return storage.read_json(STATE_FILE, {})


def save_state(st: dict) -> None:
    storage.write_json(STATE_FILE, st)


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
        first_run = not SETTINGS_FILE.exists()  # skal tjekkes, før standardindstillingerne gemmes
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
        self.icons = GameIcons(DATA / "icons")
        self.state = load_state()
        if "welcome_done" not in self.state:
            self.state["welcome_done"] = not first_run  # velkomstguiden vises kun for nye brugere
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
        self.updating = False
        self._last_tick = time.time()
        self.ui = UIServer(self, BUNDLE / "ui.html", DATA, DOCS)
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

    def hours_left(self) -> float | None:
        """Timer tilbage. Bruger batteriets kendte timer pr. opladning, så snart de findes,
        og ellers faldet siden sidste opladning (kræver en halv time og 2 %)."""
        if self.level is None or self.charging:
            return None
        if self.settings.get("battery_packs"):
            runtime = self.pack_stats()["packs"].get(self.state.get("pack", "A"), {}).get("runtime")
            if runtime:
                return self.level / 100 * runtime
        return self.tracker.hours_left()

    def _remaining(self) -> str | None:
        h = self.hours_left()
        return self.t("remaining", time=format_hours(h, self.t.lang)) if h else None

    def _tooltip(self) -> str:
        if not self.connected:
            return self.t("tooltip_off", name=DEVICE_NAME)
        parts = [DEVICE_NAME + (" · TurboLink" if self.info.get("dock") else "")]
        if self.sleeping:
            parts.append(self.t("sleeping"))
        if self.level is not None:
            b = f"{self.level}%" + (" ⚡" if self.charging else "")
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
                self.last_profile_osd = time.time()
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
                    # et profilskift ændrer også DPI; så står profilvisningen alene
                    if time.time() - getattr(self, "last_profile_osd", 0) > 2:
                        self.show_dpi_osd()
                if was_sleeping:
                    self.wake.set()
            self._battery_notifications()
        self._refresh_ui()

    def show_dpi_osd(self):
        dpi, hz = self.info.get("dpi"), self.info.get("polling_hz")
        levels = [v for v in getattr(self.proto, "dpi_values", []) if v]
        sub = [self.t("osd_dpi_step", n=levels.index(dpi) + 1, of=len(levels))] if dpi in levels and len(levels) > 1 else []
        if hz:
            sub.append(f"{self.fmt_int(hz)} Hz")
        self.osd.show(f"{self.fmt_int(dpi) if dpi else '–'} DPI", ", ".join(sub),
                      self.profile_color(self.profile) or "#7FE0C8")

    def show_battery_osd(self, *_):
        """Ctrl+Alt+B: batteri oven på spillet, også når skærmvisninger ellers er slået fra."""
        lvl = self.level
        if lvl is None:
            title, sub, col = self.t("osd_batt_none"), "", "#9D96B3"
        else:
            title = self.t("osd_batt", level=lvl)
            if self.charging:
                sub = self.t("osd_charging")
            elif self.sleeping:
                sub = self.t("sleeping")
            else:
                rem = self._remaining()
                sub = self.t("osd_batt_left", left=rem) if rem else ""
            col = "#7FE0C8" if lvl > 30 else "#F2C14E" if lvl > 15 else "#F06A6A"
        was = self.osd.enabled
        self.osd.enabled = True
        try:
            self.osd.show(title, sub, col)
        finally:
            self.osd.enabled = was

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
                    self._pack()["c_drop"] = self._pack().get("c_drop", 0) + drop
                    save_state(self.state)
        self.prev_level = lvl

    def mark_swap(self, *_, auto: bool = False):
        now = time.time()
        recent = now - self.state.get("last_swap", 0) < 600  # undgå dobbelt skift (manuelt + automatisk)
        self.state["last_swap"] = now
        self.state["spare_notified"] = False
        if not recent:
            log_ = self.state.setdefault("swap_log", [])
            log_.append(int(now))
            del log_[:-100]
        if self.settings["battery_packs"] and not recent:
            self._close_cycle(self.state.get("pack", "A"))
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

    def _close_cycle(self, p: str):
        """Gemmer, hvor længe batteri p holdt i den opladning, der lige er slut."""
        d = self._pack(p)
        drop, hours = d.get("c_drop", 0), d.get("c_hours", 0)
        if drop >= 25 and hours >= 1:
            hist = self.state.setdefault("pack_history", [])
            hist.append({"p": p, "t": int(time.time()), "runtime": round(hours * 100 / drop, 1)})
            del hist[:-200]
        d["c_drop"] = 0
        d["c_hours"] = 0

    def pack_history(self, p: str) -> list:
        return [h["runtime"] for h in self.state.get("pack_history", []) if h.get("p") == p][-24:]

    @staticmethod
    def trend(values: list) -> int | None:
        """Ændring i procent mellem de første og de seneste målinger (kræver mindst 6)."""
        if len(values) < 6:
            return None
        k = min(3, len(values) // 2)
        first, last = sum(values[:k]) / k, sum(values[-k:]) / k
        return round((last - first) / first * 100) if first else None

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
            self._pack()["c_hours"] = self._pack().get("c_hours", 0) + dt / 3600

    def pack_stats(self) -> dict:
        out = {}
        for p in ("A", "B"):
            d = self._pack(p)
            rate = d["drop"] / d["hours"] if d["hours"] >= 1 and d["drop"] >= 5 else None
            out[p] = {"label": self.pack_label(p), "color": self.settings["pack_colors"].get(p),
                      "name": self.settings["pack_names"].get(p, ""),
                      "runtime": round(100 / rate, 1) if rate else None, "hours": round(d["hours"], 1),
                      "swaps": d["swaps"], "rate": round(rate, 2) if rate else None,
                      "history": self.pack_history(p), "trend": self.trend(self.pack_history(p))}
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
        data = (storage.read_json(SESSIONS_FILE, []) + [rec])[-300:]
        storage.write_json(SESSIONS_FILE, data, indent=1)
        log.info("Session ended: %s", rec)
        if self.settings["session_summary"]:
            self.notify(self.t("session_done", game=rec["game"].removesuffix(".exe"),
                               dur=format_hours(dur / 3600, self.t.lang), drain=rec["drain"],
                               dist=format_distance(rec["meters"] / 0.0254), clicks=f"{rec['clicks']:,}".replace(",", ".")))

    def sessions(self, n: int = 10) -> list:
        return storage.read_json(SESSIONS_FILE, [])[-n:][::-1]

    # ---------- milepæle ----------
    def fmt_dist(self, meters: float) -> str:
        if meters < 1000:
            return f"{meters:.0f} m"
        km = meters / 1000
        txt = f"{km:.0f}" if km >= 100 or abs(km - round(km)) < 0.05 else f"{km:.1f}"
        return (txt.replace(".", ",") if self.t.lang == "da" else txt) + " km"

    def fmt_int(self, n: int) -> str:
        return f"{n:,}".replace(",", "." if self.t.lang == "da" else ",")

    def _milestone_tick(self):
        if not self.settings.get("milestones") or not self.settings.get("usage_tracking"):
            return
        if self.settings.get("quiet_in_games") and self.game_active:
            return  # vent til spillet er lukket, så beskeden ikke går tabt
        tot = self.usage.totals()
        meters, clicks = tot["inches"] * 0.0254, tot["clicks"]
        hit = self.state.get("milestones")
        if hit is None:  # første gang: markér det, der allerede er nået, uden at sende beskeder
            self.state["milestones"] = {"dist": max([d for d, _ in DIST_MILESTONES if d <= meters], default=0),
                                        "clicks": max([c for c in CLICK_MILESTONES if c <= clicks], default=0)}
            save_state(self.state)
            return
        for d, key in DIST_MILESTONES:
            if hit.get("dist", 0) < d <= meters:
                hit["dist"] = d
                save_state(self.state)
                self.notify(self.t("milestone_dist", dist=self.fmt_dist(d), what=self.t(key)))
                return
        for c in CLICK_MILESTONES:
            if hit.get("clicks", 0) < c <= clicks:
                hit["clicks"] = c
                save_state(self.state)
                self.notify(self.t("milestone_clicks", n=self.fmt_int(c)))
                return

    def milestone_next(self) -> str | None:
        if not self.settings.get("milestones") or not self.settings.get("usage_tracking"):
            return None
        meters = self.usage.totals()["inches"] * 0.0254
        for d, key in DIST_MILESTONES:
            if d > meters:
                return self.t("milestone_next", what=self.t(key), left=self.fmt_dist(d - meters))
        return None

    # ---------- ugeopsummering ----------
    def weekly_text(self) -> str:
        cutoff = time.time() - 7 * 86400
        sess = []
        for s in self.sessions(1000):
            try:
                if time.mktime(time.strptime(s["start"], "%Y-%m-%d %H:%M")) >= cutoff:
                    sess.append(s)
            except (KeyError, ValueError):
                pass
        days = {time.strftime("%Y-%m-%d", time.localtime(time.time() - k * 86400)) for k in range(7)}
        inches = clicks = 0
        for day, d in self.usage.days.items():
            if day in days:
                inches += d.get("inches", 0)
                clicks += d.get("left", 0) + d.get("right", 0) + d.get("other", 0)
        swaps = sum(1 for ts in self.state.get("swap_log", []) if ts >= cutoff)
        txt = self.t("weekly", dist=self.fmt_dist(inches * 0.0254), clicks=self.fmt_int(clicks), swaps=swaps)
        if sess:
            longest = max(sess, key=lambda s: s.get("minutes", 0))
            play = sum(s.get("minutes", 0) for s in sess)
            txt += " " + self.t("weekly_play", play=format_hours(play / 60, self.t.lang), n=len(sess)) + " " + \
                self.t("weekly_longest", game=longest["game"].removesuffix(".exe"),
                       dur=format_hours(longest.get("minutes", 0) / 60, self.t.lang))
        return txt

    def _weekly_tick(self):
        if not self.settings.get("weekly_summary"):
            return
        now = time.localtime()
        if now.tm_wday != 6 or now.tm_hour < 20:
            return
        week = time.strftime("%G-W%V", now)
        if self.state.get("weekly_done") == week:
            return
        if self.settings.get("quiet_in_games") and self.game_active:
            return
        self.state["weekly_done"] = week
        save_state(self.state)
        self.notify(self.weekly_text(), important=True)

    def weekly_now(self, *_):
        self.notify(self.weekly_text(), important=True)

    # ---------- statistik pr. spil ----------
    @staticmethod
    def _session_ts(s: dict) -> float:
        try:
            return time.mktime(time.strptime(s["start"], "%Y-%m-%d %H:%M"))
        except (KeyError, ValueError, OverflowError):
            return 0.0

    @staticmethod
    def game_label(exe: str) -> str:
        name = exe.removesuffix(".exe").removesuffix(".EXE")
        return name.upper() if len(name) <= 4 else name[:1].upper() + name[1:]

    def game_stats(self, since: float = 0, until: float | None = None) -> list[dict]:
        """Timer, km, klik og batteriforbrug pr. spil, sorteret efter spilletid."""
        out: dict[str, dict] = {}
        for s in self.sessions(1000):
            ts = self._session_ts(s)
            if ts < since or (until is not None and ts >= until):
                continue
            g = out.setdefault(s["game"], {"game": s["game"], "label": self.game_label(s["game"]), "sessions": 0,
                                           "minutes": 0, "meters": 0, "clicks": 0, "_drain": 0, "_dmin": 0,
                                           "longest": 0})
            mins = s.get("minutes", 0)
            g["sessions"] += 1
            g["minutes"] += mins
            g["meters"] += s.get("meters", 0)
            g["clicks"] += s.get("clicks", 0)
            g["longest"] = max(g["longest"], mins)
            if s.get("drain", 0) > 0 and mins >= 20:
                g["_drain"] += s["drain"]
                g["_dmin"] += mins
        res = []
        for g in out.values():
            g["drain_h"] = round(g["_drain"] / (g["_dmin"] / 60), 1) if g["_dmin"] else None
            g["play"] = format_hours(g["minutes"] / 60, self.t.lang)
            res.append({k: v for k, v in g.items() if not k.startswith("_")})
        return sorted(res, key=lambda g: g["minutes"], reverse=True)

    def game_habit(self) -> dict | None:
        """Hvornår og hvor længe du plejer at spille dit mest spillede spil (seneste 30 dage)."""
        cutoff = time.time() - 30 * 86400
        by_game: dict[str, list] = {}
        for s in self.sessions(1000):
            if self._session_ts(s) >= cutoff:
                by_game.setdefault(s["game"], []).append(s)
        if not by_game:
            return None
        game, sess = max(by_game.items(), key=lambda kv: len(kv[1]))
        if len(sess) < 3:
            return None
        starts = sorted(time.localtime(self._session_ts(s)).tm_hour * 60 + time.localtime(self._session_ts(s)).tm_min
                        for s in sess)
        mins = sorted(s.get("minutes", 0) for s in sess)
        drained = [s for s in sess if s.get("drain", 0) > 0 and s.get("minutes", 0) >= 20]
        rate = (sum(s["drain"] for s in drained) / (sum(s["minutes"] for s in drained) / 60)) if drained else None
        return {"game": game, "start_min": starts[len(starts) // 2], "minutes": mins[len(mins) // 2],
                "drain_h": rate}

    def _pregame_tick(self):
        if not self.settings.get("pregame_warning") or self.game_active or self.charging or self.level is None:
            return
        today = time.strftime("%Y-%m-%d")
        if self.state.get("pregame_day") == today:
            return
        h = self.game_habit()
        if not h or not h["drain_h"]:
            return
        now = time.localtime()
        now_min = now.tm_hour * 60 + now.tm_min
        if not h["start_min"] - 60 <= now_min <= h["start_min"] + 10:
            return
        need = h["minutes"] / 60 * h["drain_h"]
        if self.level - need >= 10:
            return
        self.state["pregame_day"] = today
        save_state(self.state)
        self.notify(self.t("pregame", game=self.game_label(h["game"]),
                           at=f"{h['start_min'] // 60:02d}:{h['start_min'] % 60:02d}",
                           dur=format_hours(h["minutes"] / 60, self.t.lang), need=round(need), level=self.level),
                    important=True)

    def wrapped_texts(self, period: str) -> dict:
        """Tallene til KeyTray Wrapped for 'month', 'year' eller 'all'."""
        now = time.localtime()
        if period == "month":
            since = time.mktime((now.tm_year, now.tm_mon, 1, 0, 0, 0, 0, 0, -1))
            months = self.t("months").split(",")
            title, prefix = f"{months[now.tm_mon - 1]} {now.tm_year}", time.strftime("%Y-%m")
        elif period == "year":
            since = time.mktime((now.tm_year, 1, 1, 0, 0, 0, 0, 0, -1))
            title, prefix = str(now.tm_year), str(now.tm_year)
        else:
            since, title, prefix = 0, self.t("wr_all"), ""
        inches = clicks = 0
        for day, d in self.usage.days.items():
            if day.startswith(prefix):
                inches += d.get("inches", 0)
                clicks += d.get("left", 0) + d.get("right", 0) + d.get("other", 0)
        meters = inches * 0.0254
        games = self.game_stats(since)
        minutes = sum(g["minutes"] for g in games)
        longest = max((g["longest"] for g in games), default=0)
        swaps = sum(1 for ts in self.state.get("swap_log", []) if ts >= since)
        if meters >= 42195:
            cmp = self.t("wr_cmp_marathons", n=f"{meters / 42195:.1f}".replace(".", "," if self.t.lang == "da" else "."))
        elif meters >= 1000:
            cmp = self.t("wr_cmp_marathon_pct", p=round(meters / 42195 * 100))
        else:
            cmp = self.t("wr_cmp_eiffel", n=f"{meters / 330:.1f}".replace(".", "," if self.t.lang == "da" else "."))
        sc = self.state.get("scores", {})
        dash = "–"
        return {
            "period": title, "device": DEVICE_NAME + (" + TurboLink 8K" if self.info.get("dock") else ""),
            "distance": self.fmt_dist(meters), "distance_cmp": cmp, "clicks": self.fmt_int(clicks),
            "play": format_hours(minutes / 60, self.t.lang) if minutes else dash,
            "sessions": self.fmt_int(sum(g["sessions"] for g in games)),
            "longest": format_hours(longest / 60, self.t.lang) if longest else dash,
            "swaps": self.fmt_int(swaps), "game": games[0]["label"] if games else dash,
            "cps": self.t("wr_cps", v=f"{sc['cps']:.1f}".replace(".", "," if self.t.lang == "da" else ".")) if sc.get("cps") else dash,
            "reaction": f"{sc['reaction']} ms" if sc.get("reaction") else dash,
            **{k: self.t(k) for k in ("l_distance", "l_clicks", "l_play", "l_sessions", "l_longest", "l_swaps",
                                       "l_game", "l_cps", "l_reaction")},
        }

    def build_wrapped(self, period: str = "month") -> Path:
        self.usage.flush()
        return wrapped.render({}, self.wrapped_texts(period), DATA / f"wrapped-{period}.png")

    def save_wrapped(self, period: str = "month") -> Path:
        """Gemmer billedet i Dokumenter og viser det i Stifinder."""
        src = self.build_wrapped(period)
        docs = Path(os.environ.get("USERPROFILE", Path.home())) / "Documents"
        tag = {"month": time.strftime("%Y-%m"), "year": time.strftime("%Y")}.get(period, "all-time")
        out = docs / f"KeyTray-Wrapped-{tag}.png"
        docs.mkdir(parents=True, exist_ok=True)
        out.write_bytes(src.read_bytes())
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", str(out)])
        return out

    def wrapped_menu(self, *_):
        threading.Thread(target=lambda: self._safe(self.save_wrapped, "month"), daemon=True).start()

    def _safe(self, fn, *args):
        try:
            return fn(*args)
        except Exception:
            log.exception("%s failed", getattr(fn, "__name__", fn))

    # ---------- egen baggrund ----------
    def set_background(self, raw: bytes) -> None:
        background.save(raw, DATA)
        self.settings["bg_image"] = True
        self.settings["bg_version"] = int(time.time())
        save_settings(self.settings)
        log.info("Custom background saved")

    def remove_background(self) -> None:
        background.remove(DATA)
        self.settings["bg_image"] = False
        save_settings(self.settings)

    # ---------- test-scorer ----------
    def save_score(self, kind: str, value: float) -> dict:
        scores = self.state.setdefault("scores", {})
        better = (lambda new, old: new > old) if kind == "cps" else (lambda new, old: new < old)
        if kind not in scores or better(value, scores[kind]):
            scores[kind] = value
            save_state(self.state)
        return scores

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

    def set_welcome(self, done: bool) -> None:
        self.state["welcome_done"] = done
        save_state(self.state)

    def can_update_now(self) -> bool:
        return updates.is_installed() and updates.can_install(self.update_info)

    def update_now(self, *_):
        """Henter, tjekker og installerer den nye version. Den bærbare udgave åbner release-siden."""
        if not self.can_update_now():
            self.open_update()
            return
        if self.updating:
            return
        self.updating = True

        def run():
            try:
                self.notify(self.t("update_downloading", v=self.update_info["version"]), important=True)
                path = updates.download_setup(self.update_info, DATA / "updates")
                log.info("Update verified: %s", path)
                updates.run_setup(path)
                time.sleep(1)
                self.quit()
            except Exception as e:
                log.warning("Update failed: %s", e)
                self.notify(self.t("update_failed", e=e), important=True)
                self.open_update()
            finally:
                self.updating = False
        threading.Thread(target=run, daemon=True).start()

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
        self._game_icons(known & running)
        if self.settings["auto_profile_mode"] == "foreground" and fg is not None:
            active = fg if fg in known else None
        else:
            active = next((g for g in sorted(known) if g in running), None)
        return active, running

    def _game_icons(self, games: set) -> None:
        missing = {g for g in games if not self.icons.path(g) and g not in self.icons._tried}
        if not missing:
            return
        try:
            for p in psutil.process_iter(["name", "exe"]):
                n = (p.info["name"] or "").lower()
                if n in missing:
                    self.icons.ensure(n, p.info.get("exe"))
                    missing.discard(n)
        except Exception as e:
            log.info("Game icons: %s", e)

    def usage_week(self) -> list:
        """Distance og klik pr. dag de sidste 7 dage, ældste først."""
        out = []
        for k in range(6, -1, -1):
            day = time.strftime("%Y-%m-%d", time.localtime(time.time() - k * 86400))
            d = self.usage.days.get(day, {})
            out.append({"day": day, "m": round(d.get("inches", 0) * 0.0254),
                        "clicks": d.get("left", 0) + d.get("right", 0) + d.get("other", 0)})
        return out

    def play_days(self, days: int = 14) -> list:
        """Spilletid i minutter pr. dag, ældste først."""
        per: dict = {}
        for s in storage.read_json(SESSIONS_FILE, []):
            per[s["start"][:10]] = per.get(s["start"][:10], 0) + s.get("minutes", 0)
        out = []
        for k in range(days - 1, -1, -1):
            day = time.strftime("%Y-%m-%d", time.localtime(time.time() - k * 86400))
            out.append({"day": day, "min": per.get(day, 0)})
        return out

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
            self.osd.show(f"{self.fmt_int(hz)} Hz", reason or self.t("polling"), "#4cc8c0")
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
                                            "connection", "firmware", "dock", "dock_firmware", "dock_pid", "pid")},
            "dpi_levels": [v for v in getattr(self.proto, "dpi_values", []) if v],
            "remaining": None if self.charging else self._remaining(),
            "last_change": self.last_change, "spare": self.spare_status() if i.get("dock") else None,
            "spare_pct": self.spare_pct(),
            "avail_hz": self.avail_hz, "bt": self.bt, "active_game": self.active_game,
            "usage_today": {"dist": self.fmt_dist(today["inches"] * 0.0254),
                            "clicks": today["left"] + today["right"] + today["other"]},
            "usage_total": self.fmt_dist(self.usage.totals()["inches"] * 0.0254),
            "autostart": winutil.autostart_enabled(APP_NAME),
            "profile_labels": {str(n): self.profile_label(n) for n in range(1, (i.get("profile_count") or 5) + 1)},
            "sessions": self.sessions(8), "session_active": self.session["game"] if self.session else None,
            "packs": self.pack_stats(), "update": self.update_info, "update_now": self.can_update_now(),
            "installed": updates.is_installed(), "welcome": not self.state.get("welcome_done"),
            "milestone": self.milestone_next(), "scores": self.state.get("scores", {}),
            "game_stats": self.game_stats()[:6], "usage_week": self.usage_week(), "play_days": self.play_days(),
            "icons": self.icons.known(),
            "settings": self.settings,
        }

    def change_setting(self, key: str, value):
        if key == "bg_dim":
            value = max(0, min(90, int(value)))
        elif key == "bg_blur":
            value = max(0, min(30, int(value)))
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
            # skærmvisning også når KeyTray selv skifter (fx ved spilstart); beskeder skjules i spil
            self.last_profile_osd = time.time()
            self.osd.show(self.profile_label(n), reason or self.t("osd_profile_sub"),
                          self.profile_color(n) or "#C9B8F0")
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
        if key == "B":
            self.show_battery_osd()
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
                self._milestone_tick()
                self._pregame_tick()
                self._weekly_tick()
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
            self.hotkeys.start("0123456789KB")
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
            Item(lambda _: t("update_now_item" if self.can_update_now() else "update_item",
                             v=(self.update_info or {}).get("version", "")), self.update_now,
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
            Item("KeyTray Wrapped", self.wrapped_menu),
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
        if not self.state.get("welcome_done"):
            threading.Timer(2.0, self.open_window).start()
        self.icon.run()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--window":
        window.run(sys.argv[2])
    if cli.is_cli(sys.argv):
        sys.exit(cli.main(sys.argv, DATA))
    if not winutil.single_instance(APP_NAME):
        sys.exit(0)
    TrayApp().run()
