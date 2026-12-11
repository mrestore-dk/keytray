"""Windows-hjælpere: enkeltinstans, autostart, globale genvejstaster, aktivt vindue, udklipsholder."""
from __future__ import annotations

import ctypes
import logging
import os
import sys
import threading
from pathlib import Path

log = logging.getLogger("keytray.win")
IS_WIN = os.name == "nt"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def single_instance(name: str) -> bool:
    if not IS_WIN:
        return True
    ctypes.windll.kernel32.CreateMutexW(None, False, f"Global\\{name}Mutex")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def _launch_cmd(script: Path) -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pyw}" "{script}"'


def autostart_enabled(app: str) -> bool:
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, app)
            return True
    except OSError:
        return False


def set_autostart(app: str, on: bool, script: Path) -> None:
    if not IS_WIN:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, app, 0, winreg.REG_SZ, _launch_cmd(script))
        else:
            try:
                winreg.DeleteValue(k, app)
            except OSError:
                pass


def foreground_exe() -> str | None:
    """Navnet på programmet i forgrunden, fx 'bf6.exe'."""
    if not IS_WIN:
        return None
    import psutil
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name()
    except Exception:
        return None


def foreground_fullscreen() -> bool:
    """Sand når forgrundsvinduet dækker hele sin skærm (fx et spil i fuldskærm)."""
    if not IS_WIN:
        return False
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd or hwnd in (user32.GetDesktopWindow(), user32.GetShellWindow()):
        return False
    cls = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, cls, 64)
    if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):  # skrivebordet og proceslinjen
        return False
    r = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return False

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    mon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    if not user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        return False
    m = mi.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


def copy_to_clipboard(text: str) -> bool:
    if not IS_WIN:
        return False
    import subprocess
    try:
        subprocess.run(["clip"], input=text.encode("utf-16le"), check=True, creationflags=0x08000000)
        return True
    except Exception:
        return False


class Hotkeys:
    """Globale genvejstaster via RegisterHotKey i sin egen tråd med beskedløkke."""

    MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
    WM_HOTKEY, WM_QUIT = 0x0312, 0x0012

    def __init__(self, callback):
        self.callback = callback  # callback(key: str) med key "0".."9"
        self.thread: threading.Thread | None = None
        self.thread_id = None

    def start(self, keys: str = "0123456789"):
        if not IS_WIN or self.thread:
            return
        self.thread = threading.Thread(target=self._loop, args=(keys,), daemon=True)
        self.thread.start()

    def stop(self):
        if self.thread_id:
            ctypes.windll.user32.PostThreadMessageW(self.thread_id, self.WM_QUIT, 0, 0)
        self.thread = None
        self.thread_id = None

    def _loop(self, keys: str):
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        ids = {}
        for i, ch in enumerate(keys, start=1):
            mods = self.MOD_CONTROL | self.MOD_ALT | self.MOD_NOREPEAT
            if user32.RegisterHotKey(None, i, mods, ord(ch)):
                ids[i] = ch
            else:
                log.warning("Ctrl+Alt+%s er optaget af et andet program", ch)
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == self.WM_HOTKEY and msg.wParam in ids:
                try:
                    self.callback(ids[msg.wParam])
                except Exception:
                    log.exception("Fejl i genvejstast")
        for i in ids:
            user32.UnregisterHotKey(None, i)


def focus_process_window(pid: int) -> bool:
    """Henter et synligt vindue fra processen pid frem. Returnerer False, hvis der ikke er noget."""
    if os.name != "nt":
        return False
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    found = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(proto(cb), 0)
    if not found:
        return False
    if user32.IsIconic(found[0]):
        user32.ShowWindow(found[0], 9)  # SW_RESTORE
    user32.SetForegroundWindow(found[0])
    return True
