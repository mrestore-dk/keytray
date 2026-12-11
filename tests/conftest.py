"""Fælles opsætning til KeyTrays tests.

Testene kører uden Windows og uden mus: `hid` erstattes af en simuleret G6 HE på en TurboLink 8K,
som svarer på de samme kommandoer som den rigtige (se docs i protocol.py), og alle data gemmes
i en midlertidig mappe.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="keytray-test-"))
os.environ["APPDATA"] = str(TMP)
os.environ["USERPROFILE"] = str(TMP)
os.environ["PYSTRAY_BACKEND"] = "dummy"
sys.path.insert(0, str(ROOT / "src"))


class FakeMouse:
    """Simuleret G6 HE via TurboLink 8K. `state` kan ændres i testene."""

    def __init__(self):
        self.sent: list[list[int]] = []
        self.state = {"profile": 0, "count": 2, "plvl": [3, 2], "pvals": [[1, 2, 3, 4, 5, 0], [2, 3, 4, 5, 0, 0]],
                      "pnum": [5, 4], "bright": 80, "dbright": 204, "ci": 1, "batt": 64}

    # hid.device-API
    def open_path(self, _p): pass
    def close(self): pass
    def set_nonblocking(self, _x): pass

    def write(self, d):
        self.sent.append(list(d))
        return len(d)

    def read(self, _n, _t=0):
        if not self.sent:
            return []
        s, (rid, b) = self.state, (self.sent[-1][0], self.sent[-1][1:])
        if rid == 0xB3 and b[0] == 6:
            r = [0] * 63
            r[0], r[1], r[3] = 6, s["profile"], (s["plvl"][1] << 4) | 1
            for i, v in enumerate([400, 1000, 1600, 3200, 6400]):
                r[5 + 2 * i], r[6 + 2 * i] = v & 255, v >> 8
            r[19], r[50] = s["batt"], s["count"]
            return [0xB3] + r
        if rid == 0xB5 and b[0] == 0x02:
            r = [0] * 20
            r[0], r[1], r[11], r[13] = 2, 7, 16, 2
            r[5], r[6], r[7], r[8] = (0x5A, 0xD0, 0x29, 1) if b[1] == 0 else (0x9D, 0xD0, 0x0B, 1)
            return [0xB5] + r
        if rid == 0xB5 and b[0] == 0x4B:
            r = [0] * 20
            r[0], (r[1], r[2]), (r[3], r[4]) = 0x4B, s["plvl"], s["pnum"]
            r[5:11], r[11:17] = s["pvals"][0], s["pvals"][1]
            return [0xB5] + r
        if rid == 0xB5 and b[0] == 0x4A:
            s["plvl"], s["pnum"], s["pvals"] = [b[1], b[2]], [b[3], b[4]], [b[5:11], b[11:17]]
            return [0xE4, 0, 0x4A] + [0] * 17
        if rid == 0xB5 and b[0] == 0x23:
            return [0xB5, 0x21, 1, s["bright"], 2, 255, 0, 128] + [0] * 13
        if rid == 0xB5 and b[0] == 0x20 and b[1] == 0:
            return [0xB5, 0x20, 0, 0, 0, 1, s["dbright"], 102, 255, 255, 255] + [0] * 10
        if rid == 0xB5 and b[0] == 0x2A and b[1] == 0:
            return [0xB5, 0x2A, 0, 0, 0, s["ci"]] + [0] * 15
        if rid == 0xB5 and b[0] == 0x2B and b[1] == 0:
            s["ci"] = b[4]
            return [0xE4, 0, 0x2B] + [0] * 17
        if rid == 0xB5 and b[0] == 0x0E:
            s["profile"] = b[1]
            return [0xE4, 0, 0x0E] + [0] * 17
        return []


MOUSE = FakeMouse()
fake_hid = types.ModuleType("hid")
fake_hid.device = lambda: MOUSE
fake_hid.enumerate = lambda *_a: [{"path": b"x", "vendor_id": 0x3434, "product_id": 0xD05A, "usage_page": 0xFFC1,
                                   "usage": 1, "product_string": "Keychron TurboLink 8K", "interface_number": 2}]
sys.modules["hid"] = fake_hid


@pytest.fixture
def mouse():
    MOUSE.__init__()
    return MOUSE


@pytest.fixture
def tray(mouse):
    """Et frisk TrayApp med tom datamappe. Beskeder og skærmvisninger gemmes i lister."""
    import app
    for p in app.DATA.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    a = app.TrayApp()
    a.icon._update_menu = lambda: None
    a.notes, a.osd_log = [], []
    a.icon.notify = lambda m, t=None: a.notes.append(m)
    a.osd.show = lambda *x, **k: a.osd_log.append(x)
    a.t.set("da")
    a.poll()
    yield a
    a.stop.set()
    if a.ui.httpd:
        a.ui.stop()
