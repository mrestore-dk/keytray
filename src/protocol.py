"""HID-kommunikation med Keychron G6 HE ("8k"-protokollen fra Keychron Launcher).

Alle kommandoer er læst ud af Keychron Launchers egen kildekode
(launcher.keychron.com). KeyTray sender kun:
  * get_info    0xB3 [06]       -> profil, batteri, DPI, polling-rate
  * get_version 0xB5 [02 w]     -> firmware m.m. (w=0: enheden/docken, w=1: musen via docken)
  * set_profile 0xB5 [0E p n]   -> skifter aktiv profil
Fra 1.3 kan KeyTray også (når det er slået til i indstillingerne):
  * polling-rate  0xB5 [41 lvl lvl v0..v5 n]  eller med separate værdier [4A ...], læses med [4B]
  * lys (mus)     0xB5 [23] -> [21 mode lysstyrke hastighed r g b], sættes med [24 mode lys hast r g b]
  * lys (dock)    0xB5 [20 00] -> [20 00 . . mode lys hast r g b], sættes med [24 00 mode lys hast r g b]
  * ladeindikator 0xB5 [2A 00] -> [2A 00 . . v], sættes med [2B 00 00 00 v] (v: 1 = til, 2 = fra)
KeyTray vælger kun mellem de polling-trin, der allerede ligger i musen, og ændrer kun lysstyrken.

Desuden lytter KeyTray på de beskeder, musen og docken selv sender (input-rapporter):
  * 0xE2 [mode, forbundet, lader, batteri, dpi-niveau, polling-niveau, antal dpi-niveauer]
  * 0xE5 [profil (0-baseret)]
Programmet gætter aldrig selv kommandoer.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Callable

import hid

log = logging.getLogger("keytray.protocol")

POLL_HZ = [125, 500, 1000, 2000, 4000, 8000, 250]
WORK_MODES = {0: "wired", 1: "2.4g"}


class ProtocolError(Exception):
    pass


def _int(v) -> int:
    if isinstance(v, int):
        return v
    return int(str(v), 0)


def parse_hex(template: str, **values: int) -> list[int]:
    out = []
    for tok in template.split():
        if tok.startswith("{") and tok.endswith("}"):
            key = tok[1:-1]
            if key not in values:
                raise ProtocolError(f"Template needs value {key}")
            out.append(values[key] & 0xFF)
        else:
            out.append(int(tok, 16))
    return out


def to_hex(data) -> str:
    return " ".join(f"{b:02x}" for b in data)


class Protocol:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self._info_cache: tuple[float, dict] | None = None
        self._version: dict | None = None
        self._mouse_version: dict | None = None
        self.dpi_values: list[int] = []
        self.poll_codes: list[int] = []
        self.polling_gears = False
        self._raw_info: list[int] = []
        self.reload()

    # ---------- konfiguration ----------
    def reload(self) -> None:
        with open(self.path, encoding="utf-8") as f:
            cfg = json.load(f)
        self.cfg = cfg
        self.vid = _int(cfg.get("vendor_id", "0x3434"))
        self.pids = [_int(p) for p in cfg.get("product_ids", [])]
        iface = cfg.get("interface", {})
        self.usage_page = _int(iface["usage_page"]) if iface.get("usage_page") else None
        self.usage = _int(iface["usage"]) if iface.get("usage") else None
        self.timeout_ms = _int(cfg.get("timeout_ms", 800))
        self.cmds = cfg.get("commands", {})
        self.profile_count = _int(cfg.get("profile_count", 5))
        self._info_cache = None
        self._version = None
        self._mouse_version = None
        self.dock_override = cfg.get("dock_mode", "auto")

    def supports(self, name: str) -> bool:
        if name in ("get_battery", "get_profile"):
            name = "get_info"
        return bool(self.cmds.get(name, {}).get("send", "").strip())

    # ---------- enheder ----------
    def keychron_devices(self) -> list[dict]:
        devs = hid.enumerate(self.vid, 0)
        if self.pids:
            devs = [d for d in devs if d["product_id"] in self.pids]
        return devs

    def find_device(self) -> dict | None:
        for d in self.keychron_devices():
            if self.usage_page is not None and d.get("usage_page") != self.usage_page:
                continue
            if self.usage is not None and d.get("usage") != self.usage:
                continue
            return d
        return None

    def is_connected(self) -> bool:
        d = self.find_device()
        if d is None:
            self._version = None
            self._mouse_version = None
        return d is not None

    def dock_mode(self) -> bool:
        """Sand når musen er forbundet via TurboLink-docken/2.4G-modtageren."""
        if isinstance(self.dock_override, bool):
            return self.dock_override
        d = self.find_device()
        name = (d or {}).get("product_string") or ""
        return any(w in name.lower() for w in ("link", "receiver", "dongle"))

    # ---------- transport ----------
    def _transact(self, report_id: int, payload: list[int], length: int, match) -> list[int]:
        """match er en byte-liste (præfiks) eller en funktion, der godkender svaret."""
        d = self.find_device()
        if d is None:
            raise ProtocolError("Mouse not found")
        body = (payload + [0] * length)[:length]
        dev = hid.device()
        with self.lock:
            dev.open_path(d["path"])
            try:
                dev.write([report_id] + body)
                log.debug("OUT id=%02x -> %s", report_id, to_hex(body[:8]))
                if not match:
                    return []
                deadline = time.monotonic() + self.timeout_ms / 1000
                while time.monotonic() < deadline:
                    resp = dev.read(256, 50)
                    if not resp:
                        continue
                    log.debug("IN  <- %s", to_hex(resp[:12]))
                    for cand in (resp, resp[1:]):  # Windows: rapport-id kan stå forrest
                        ok = match(cand) if callable(match) else cand[: len(match)] == match
                        if ok:
                            return cand
                raise ProtocolError("No reply from mouse")
            finally:
                dev.close()

    def _run(self, name: str, **values: int) -> list[int]:
        c = self.cmds.get(name, {})
        if not c.get("send", "").strip():
            raise ProtocolError(f"Command '{name}' is not configured in protocol.json")
        payload = parse_hex(c["send"], **values)
        match = parse_hex(c["response_match"]) if c.get("response_match") else []
        return self._transact(_int(c.get("report_id", 0)), payload, _int(c.get("length", 32)), match)

    # ---------- læsning ----------
    def _read_version(self, target: int) -> dict:
        r = self._run("get_version", w=target)
        wm = r[9] & 0x07
        return {
            "firmware": f"{r[8]}.{r[7] >> 4 & 15}.{r[7] & 15}",
            "protocol_version": r[2] << 8 | r[1],
            "pid": f"{r[6] << 8 | r[5]:04X}",
            "work_mode": wm,
            "polling_gears": bool(r[11] & 16),
            "rr_separate": bool(r[13] >> 1 & 1),
        }

    def get_version(self) -> dict:
        """Firmware, forbindelsestype og funktionsflag. Caches indtil musen kobles fra.

        Via docken svarer [02 00] for docken og [02 01] for musen, ligesom i Launcher.
        """
        if self._version is not None:
            return self._version
        if not self.supports("get_version"):
            return {}
        dev = self._read_version(0)
        if self.dock_mode():
            out = {"dock": True, "dock_firmware": dev["firmware"], "dock_pid": dev["pid"],
                   "work_mode": 1, "connection": WORK_MODES[1]}
            try:
                mouse = self._read_version(1)
                out.update(firmware=mouse["firmware"], pid=mouse["pid"], protocol_version=mouse["protocol_version"],
                           polling_gears=mouse["polling_gears"], rr_separate=mouse["rr_separate"])
            except ProtocolError:
                out.update(polling_gears=dev["polling_gears"], rr_separate=dev["rr_separate"])
        else:
            out = {**dev, "dock": False, "connection": WORK_MODES.get(dev["work_mode"], f"mode {dev['work_mode']}")}
        self.polling_gears = out.get("polling_gears", False)
        self._version = out
        return out

    def get_info(self, max_age: float = 1.0) -> dict:
        if self._info_cache and time.monotonic() - self._info_cache[0] < max_age:
            return self._info_cache[1]
        c = self.cmds["get_info"]
        r = self._run("get_info")
        self._raw_info = list(r)

        def field(spec):
            v = r[_int(spec["byte"])]
            v >>= _int(spec.get("shift", 0))
            return v & _int(spec.get("mask", "0xff"))

        try:
            ver = self.get_version()
        except ProtocolError:
            ver = {}
        wm = min(ver.get("work_mode", 0), 2)

        info = {
            "battery": max(0, min(100, field(c["battery"]))),
            "charging": bool(field(c["charging"])) if "charging" in c else None,
            "profile": field(c["profile"]) + 1,
            "profile_count": field(c["profile_count"]) if "profile_count" in c else self.profile_count,
            "dpi": None,
            "polling_hz": None,
            **ver,
        }
        if not 1 <= info["profile_count"] <= 8:
            info["profile_count"] = self.profile_count

        # DPI: niveau pr. forbindelsestype i byte 2-4 (lav nibble), 5 værdier fra byte 5 (little endian)
        try:
            lvl = r[2 + wm] & 0x0F
            vals = [r[5 + i * 2] | r[6 + i * 2] << 8 for i in range(5)]
            self.dpi_values = vals
            if lvl < len(vals) and vals[lvl]:
                info["dpi"] = vals[lvl]
        except IndexError:
            pass
        # Polling: med separate trin for kabel/trådløs læses de med [4B], ellers fra base-info
        if ver.get("rr_separate"):
            try:
                gid = self._cmd("polling", "get_separate")
                p = self._transact(self._cmd("polling", "report_id"), [gid], 20, [gid])
                lvl, vals = p[1 + wm], list(p[5 + 6 * wm:11 + 6 * wm])
                self.poll_codes = vals
                if lvl < len(vals) and vals[lvl] < len(POLL_HZ):
                    info["polling_hz"] = POLL_HZ[vals[lvl]]
            except (ProtocolError, KeyError, IndexError):
                pass
        # ellers: niveau i høj nibble af byte 2-4; med "gears" peger det ind i koderne i byte 43-48
        if info["polling_hz"] is None and len(r) > 49:
            plvl = r[2 + wm] >> 4 & 0x0F
            self.poll_codes = list(r[43:49])
            code = r[43 + plvl] if ver.get("polling_gears") and plvl < 6 else plvl
            if code < len(POLL_HZ):
                info["polling_hz"] = POLL_HZ[code]

        self._info_cache = (time.monotonic(), info)
        return info

    # ---------- beskeder fra musen ----------
    def dpi_from_level(self, level: int) -> int | None:
        if 0 <= level < len(self.dpi_values) and self.dpi_values[level]:
            return self.dpi_values[level]
        return None

    def hz_from_level(self, level: int) -> int | None:
        code = self.poll_codes[level] if self.polling_gears and 0 <= level < len(self.poll_codes) else level
        return POLL_HZ[code] if 0 <= code < len(POLL_HZ) else None

    def parse_event(self, data: list[int]) -> dict | None:
        """Fortolker en input-rapport, som musen/docken selv har sendt."""
        for d in (data, data[1:]):
            if len(d) >= 8 and d[0] == 0xE2:
                return {"type": "base", "work_mode": d[1], "awake": d[2] == 1, "charging": bool(d[3]),
                        "battery": max(0, min(100, d[4])), "dpi": self.dpi_from_level(d[5] & 0x0F),
                        "polling_hz": self.hz_from_level(d[6] & 0x0F)}
            if len(d) >= 2 and d[0] == 0xE5:
                return {"type": "profile", "profile": d[1] + 1}
        return None

    def get_battery(self) -> tuple[int, bool | None]:
        i = self.get_info()
        return i["battery"], i["charging"]

    def get_profile(self) -> int:
        return self.get_info()["profile"]

    # ---------- polling-rate ----------
    def _cmd(self, name: str, key: str) -> int:
        return _int(self.cmds[name][key])

    def get_polling_config(self) -> dict:
        """Polling-trin pr. forbindelsestype, som Launcher læser dem."""
        ver = self.get_version()
        wm = 1 if ver.get("dock") else min(ver.get("work_mode", 0), 1)
        if ver.get("rr_separate"):
            get_id = self._cmd("polling", "get_separate")
            r = self._transact(self._cmd("polling", "report_id"), [get_id], 20, [get_id])
            modes = [{"level": r[1], "num": r[3], "vals": list(r[5:11])},
                     {"level": r[2], "num": r[4], "vals": list(r[11:17])}]
        else:
            r = self._raw_info or self._run("get_info")
            modes = [{"level": r[2 + i] >> 4 & 15, "num": r[49] or 6, "vals": list(r[43:49])} for i in (0, 1)]
        return {"mode": wm, "separate": bool(ver.get("rr_separate")), "gears": bool(ver.get("polling_gears")),
                "modes": modes}

    def available_hz(self) -> list[int]:
        cfg = self.get_polling_config()
        if not cfg["gears"]:
            return [125, 250, 500, 1000, 2000, 4000, 8000]
        m = cfg["modes"][cfg["mode"]]
        return sorted({POLL_HZ[v] for v in m["vals"][: m["num"]] if v < len(POLL_HZ)})

    @staticmethod
    def _sorted_gears(mode: dict) -> dict:
        """Samme sortering som Launcher bruger, før trinene sendes."""
        n = max(1, min(mode["num"], 6))
        cur = min(mode["level"], n - 1)
        items = sorted(({"v": v, "i": i} for i, v in enumerate(mode["vals"][:n])),
                       key=lambda x: POLL_HZ[x["v"]] if x["v"] < len(POLL_HZ) else 0)
        return {"level": next(k for k, x in enumerate(items) if x["i"] == cur),
                "num": n, "vals": [x["v"] for x in items] + mode["vals"][n:]}

    def set_polling_hz(self, hz: int) -> None:
        if hz not in POLL_HZ:
            raise ProtocolError(f"{hz} Hz is not a valid polling rate")
        cfg = self.get_polling_config()
        code = POLL_HZ.index(hz)
        modes = [dict(m) for m in cfg["modes"]]
        if cfg["gears"]:
            modes = [self._sorted_gears(m) for m in modes]
            m = modes[cfg["mode"]]
            if code not in m["vals"][: m["num"]]:
                raise ProtocolError(f"{hz} Hz is not one of the polling steps saved on the mouse")
            m["level"] = m["vals"].index(code)
        else:
            modes[cfg["mode"]]["level"] = code
        rid = self._cmd("polling", "report_id")
        ok = lambda d: d[0] in (0xE4, self._cmd("polling", "set"), self._cmd("polling", "set_separate"))
        if cfg["separate"]:
            buf = [0] * 20
            buf[0] = self._cmd("polling", "set_separate")
            for i, m in enumerate(modes):
                buf[1 + i], buf[3 + i] = m["level"], m["num"]
                for k in range(6):
                    buf[5 + 6 * i + k] = (m["vals"] + [0] * 6)[k]
        else:
            m = modes[cfg["mode"]]
            buf = [0] * 20
            buf[0], buf[1], buf[2], buf[9] = self._cmd("polling", "set"), m["level"], m["level"], m["num"]
            for k in range(6):
                buf[3 + k] = (m["vals"] + [0] * 6)[k]
        self._transact(rid, buf, 20, ok)
        self._info_cache = None

    # ---------- lys ----------
    def get_light(self) -> dict:
        c = self.cmds["light"]
        r = self._transact(_int(c["report_id"]), [_int(c["get"])], 20, [_int(c["reply"])])
        return {"mode": r[1], "brightness": r[2], "speed": r[3], "rgb": [r[4], r[5], r[6]]}

    # TurboLink-docken bruger Launchers "bridge"-format med et mål (0 = docken)
    def get_dock_light(self) -> dict:
        c = self.cmds["dock_light"]
        g, tgt = _int(c["get"]), _int(c["target"])
        r = self._transact(_int(c["report_id"]), [g, tgt], 20, lambda d: d[0] == g and d[1] == tgt)
        return {"mode": r[4], "brightness": r[5], "speed": r[6], "rgb": [r[7], r[8], r[9]]}

    def set_dock_brightness(self, brightness: int, current: dict | None = None) -> None:
        c = self.cmds["dock_light"]
        cur = current or self.get_dock_light()
        buf = [_int(c["set"]), _int(c["target"]), cur["mode"], max(0, min(255, brightness)), cur["speed"], *cur["rgb"]]
        self._transact(_int(c["report_id"]), buf, 20, [])

    def get_charge_indicator(self) -> bool:
        c = self.cmds["dock_light"]
        g, tgt = _int(c["indicator_get"]), _int(c["target"])
        r = self._transact(_int(c["report_id"]), [g, tgt], 20, lambda d: d[0] == g and d[1] == tgt)
        return r[4] == 1

    def set_charge_indicator(self, on: bool) -> None:
        c = self.cmds["dock_light"]
        s_ = _int(c["indicator_set"])
        self._transact(_int(c["report_id"]), [s_, _int(c["target"]), 0, 0, 1 if on else 2], 20,
                       lambda d: d[0] == 0xE4 and d[2] == s_)

    def set_light_brightness(self, brightness: int, current: dict | None = None) -> None:
        """Ændrer kun lysstyrken; tilstand, hastighed og farve sendes uændret tilbage."""
        c = self.cmds["light"]
        cur = current or self.get_light()
        buf = [_int(c["set"]), cur["mode"], max(0, min(255, brightness)), cur["speed"], *cur["rgb"]]
        self._transact(_int(c["report_id"]), buf, 20, [])

    # ---------- skrivning ----------
    def set_profile(self, profile: int) -> None:
        """profile er 1-baseret, som i Launcher."""
        count = self.profile_count
        try:
            count = self.get_info(max_age=30)["profile_count"]
        except ProtocolError:
            pass
        if not 1 <= profile <= count:
            raise ProtocolError(f"Profile {profile} does not exist (mouse has {count})")
        self._run("set_profile", p=profile - 1, n=count)  # antal sendes uændret med
        self._info_cache = None


class EventListener:
    """Lytter i baggrunden på de beskeder, musen og docken sender af sig selv."""

    def __init__(self, proto: Protocol, callback: Callable[[dict], None]):
        self.proto = proto
        self.callback = callback
        self.stop = threading.Event()
        self.thread: threading.Thread | None = None

    def start(self):
        if self.thread:
            return
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        while not self.stop.is_set():
            d = self.proto.find_device()
            if d is None:
                self.stop.wait(3)
                continue
            dev = hid.device()
            try:
                dev.open_path(d["path"])
                while not self.stop.is_set():
                    data = dev.read(256, 250)
                    if not data:
                        continue
                    ev = self.proto.parse_event(list(data))
                    if ev:
                        log.debug("EVENT %s", ev)
                        try:
                            self.callback(ev)
                        except Exception:
                            log.exception("Event callback failed")
            except (OSError, ValueError):
                pass
            finally:
                try:
                    dev.close()
                except Exception:
                    pass
            self.stop.wait(2)
