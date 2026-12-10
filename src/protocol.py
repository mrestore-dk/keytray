"""HID-kommunikation med Keychron G6 HE ("8k"-protokollen fra Keychron Launcher).

Alle kommandoer er læst ud af Keychron Launchers egen kildekode
(launcher.keychron.com). KeyTray sender kun:
  * get_info    0xB3 [06]       -> profil, batteri, DPI, polling-rate
  * get_version 0xB5 [02 00]    -> firmware, forbindelsestype, funktionsflag
  * set_profile 0xB5 [0E p n]   -> skifter aktiv profil
Programmet gætter aldrig selv kommandoer.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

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
        return d is not None

    # ---------- transport ----------
    def _transact(self, report_id: int, payload: list[int], length: int, match: list[int]) -> list[int]:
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
                        if cand[: len(match)] == match:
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
    def get_version(self) -> dict:
        """Firmware, forbindelsestype og funktionsflag. Caches indtil musen kobles fra."""
        if self._version is not None:
            return self._version
        if not self.supports("get_version"):
            return {}
        r = self._run("get_version")
        wm = r[9] & 0x07
        self._version = {
            "firmware": f"{r[8]}.{r[7] >> 4 & 15}.{r[7] & 15}",
            "protocol_version": r[2] << 8 | r[1],
            "pid": f"{r[6] << 8 | r[5]:04X}",
            "work_mode": wm,
            "connection": WORK_MODES.get(wm, f"mode {wm}"),
            "polling_gears": bool(r[11] & 16),
        }
        return self._version

    def get_info(self, max_age: float = 1.0) -> dict:
        if self._info_cache and time.monotonic() - self._info_cache[0] < max_age:
            return self._info_cache[1]
        c = self.cmds["get_info"]
        r = self._run("get_info")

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
            if lvl < len(vals) and vals[lvl]:
                info["dpi"] = vals[lvl]
        except IndexError:
            pass
        # Polling: niveau i høj nibble af byte 2-4; med "gears" peger det ind i koderne i byte 43-48
        try:
            plvl = r[2 + wm] >> 4 & 0x0F
            code = r[43 + plvl] if ver.get("polling_gears") and plvl < 6 else plvl
            if code < len(POLL_HZ):
                info["polling_hz"] = POLL_HZ[code]
        except IndexError:
            pass

        self._info_cache = (time.monotonic(), info)
        return info

    def get_battery(self) -> tuple[int, bool | None]:
        i = self.get_info()
        return i["battery"], i["charging"]

    def get_profile(self) -> int:
        return self.get_info()["profile"]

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
