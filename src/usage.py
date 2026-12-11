"""Kilometertæller og klik-tæller.

Bruger Windows' Raw Input, som giver musens rå bevægelse (også i spil, hvor markøren er låst).
Kun enheder fra Keychron (VID 3434) tælles med. Data gemmes kun lokalt i usage.json.
"""
from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
from datetime import date
from pathlib import Path
from typing import Callable

log = logging.getLogger("keytray.usage")
INCH_M = 0.0254


class UsageStore:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        try:
            self.days: dict = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self.days = {}
        self.dirty = False

    def add(self, inches: float = 0.0, left: int = 0, right: int = 0, other: int = 0):
        day = date.today().isoformat()
        with self.lock:
            d = self.days.setdefault(day, {"inches": 0.0, "left": 0, "right": 0, "other": 0})
            d["inches"] += inches
            d["left"] += left
            d["right"] += right
            d["other"] += other
            self.dirty = True

    def flush(self):
        with self.lock:
            if not self.dirty:
                return
            data = json.dumps(self.days, indent=1)
            self.dirty = False
        try:
            self.path.write_text(data, encoding="utf-8")
        except OSError:
            log.warning("usage.json could not be written")

    def today(self) -> dict:
        return self.days.get(date.today().isoformat(), {"inches": 0.0, "left": 0, "right": 0, "other": 0})

    def totals(self) -> dict:
        t = {"inches": 0.0, "clicks": 0}
        for d in self.days.values():
            t["inches"] += d.get("inches", 0)
            t["clicks"] += d.get("left", 0) + d.get("right", 0) + d.get("other", 0)
        return t


def format_distance(inches: float) -> str:
    m = inches * INCH_M
    return f"{m / 1000:.2f} km" if m >= 1000 else f"{m:.0f} m"


class RawInputCounter:
    """Lytter på rå museinput i en skjult beskedvindue-tråd (kun Windows)."""

    def __init__(self, store: UsageStore, dpi_getter: Callable[[], int | None]):
        self.store = store
        self.dpi_getter = dpi_getter
        self.thread: threading.Thread | None = None
        self.thread_id = None
        self._names: dict = {}

    def start(self):
        if os.name != "nt" or self.thread:
            return
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        threading.Thread(target=self._flusher, daemon=True).start()

    def stop(self):
        if self.thread_id:
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)  # WM_QUIT
        self.store.flush()

    def _flusher(self):
        while self.thread and self.thread.is_alive():
            time.sleep(60)
            self.store.flush()

    def _run(self):
        try:
            self._loop()
        except Exception:
            log.exception("Raw input counter stopped")

    def _loop(self):
        import ctypes
        from ctypes import wintypes as wt

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.thread_id = kernel32.GetCurrentThreadId()

        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                        ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                        ("lpszClassName", wt.LPCWSTR)]

        class RAWINPUTDEVICE(ctypes.Structure):
            _fields_ = [("usUsagePage", wt.USHORT), ("usUsage", wt.USHORT), ("dwFlags", wt.DWORD),
                        ("hwndTarget", wt.HWND)]

        class RAWINPUTHEADER(ctypes.Structure):
            _fields_ = [("dwType", wt.DWORD), ("dwSize", wt.DWORD), ("hDevice", wt.HANDLE), ("wParam", wt.WPARAM)]

        class RAWMOUSE(ctypes.Structure):
            # USHORT usFlags; [2 bytes padding]; union{ULONG; struct{USHORT flags; USHORT data}}; ...
            _fields_ = [("usFlags", wt.USHORT), ("_pad", wt.USHORT), ("usButtonFlags", wt.USHORT),
                        ("usButtonData", wt.USHORT), ("ulRawButtons", wt.ULONG), ("lLastX", wt.LONG),
                        ("lLastY", wt.LONG), ("ulExtraInformation", wt.ULONG)]

        class RAWINPUT(ctypes.Structure):
            _fields_ = [("header", RAWINPUTHEADER), ("mouse", RAWMOUSE)]

        user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
        user32.DefWindowProcW.restype = LRESULT
        user32.GetRawInputData.argtypes = [wt.HANDLE, wt.UINT, ctypes.c_void_p, ctypes.POINTER(wt.UINT), wt.UINT]
        user32.GetRawInputDeviceInfoW.argtypes = [wt.HANDLE, wt.UINT, ctypes.c_void_p, ctypes.POINTER(wt.UINT)]
        user32.CreateWindowExW.restype = wt.HWND
        user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]

        WM_INPUT, RID_INPUT, RIM_TYPEMOUSE, RIDI_DEVICENAME = 0x00FF, 0x10000003, 0, 0x20000007
        LEFT, RIGHT = 0x0001, 0x0004
        OTHERS = 0x0010 | 0x0040 | 0x0100  # midterste, knap 4, knap 5
        raw = RAWINPUT()
        size = wt.UINT(ctypes.sizeof(RAWINPUT))
        hdr = ctypes.sizeof(RAWINPUTHEADER)

        def is_keychron(hdev) -> bool:
            key = int(hdev or 0)
            if key not in self._names:
                n = wt.UINT(0)
                user32.GetRawInputDeviceInfoW(hdev, RIDI_DEVICENAME, None, ctypes.byref(n))
                buf = ctypes.create_unicode_buffer(n.value + 1)
                user32.GetRawInputDeviceInfoW(hdev, RIDI_DEVICENAME, buf, ctypes.byref(n))
                self._names[key] = "VID_3434" in buf.value.upper()
            return self._names[key]

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == WM_INPUT:
                sz = wt.UINT(ctypes.sizeof(RAWINPUT))
                if user32.GetRawInputData(lparam, RID_INPUT, ctypes.byref(raw), ctypes.byref(sz), hdr) > 0 \
                        and raw.header.dwType == RIM_TYPEMOUSE and is_keychron(raw.header.hDevice):
                    m = raw.mouse
                    inches = 0.0
                    if not (m.usFlags & 0x01):  # relativ bevægelse
                        dpi = self.dpi_getter() or 800
                        inches = math.hypot(m.lLastX, m.lLastY) / dpi
                    bf = m.usButtonFlags
                    self.store.add(inches, 1 if bf & LEFT else 0, 1 if bf & RIGHT else 0,
                                   bin(bf & OTHERS).count("1"))
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc = WNDPROC(wndproc)  # skal holdes i live
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW(lpfnWndProc=self._wndproc, hInstance=hinst, lpszClassName="KeyTrayRawInput")
        user32.RegisterClassW(ctypes.byref(wc))
        hwnd = user32.CreateWindowExW(0, "KeyTrayRawInput", "KeyTray", 0, 0, 0, 0, 0,
                                      wt.HWND(-3), None, hinst, None)  # HWND_MESSAGE
        dev = RAWINPUTDEVICE(0x01, 0x02, 0x00000100, hwnd)  # generisk mus, RIDEV_INPUTSINK
        if not user32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(dev)):
            log.warning("RegisterRawInputDevices failed: %s", ctypes.get_last_error())
            return
        log.info("Raw input counter started")
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
