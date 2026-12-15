"""Spilikoner, grafdata og Windows 11-glas."""
import urllib.request

from PIL import Image

from icons import GameIcons


def test_icon_names_are_safe(tmp_path):
    gi = GameIcons(tmp_path)
    assert gi.path("../../evil.exe") is None and gi.path("bf6.png") is None
    Image.new("RGBA", (48, 48), (255, 0, 0, 255)).save(tmp_path / "bf6.exe.png")
    assert gi.path("BF6.exe") and gi.known() == ["bf6.exe"]


def test_graph_data(tray):
    tray.usage.add(inches=1000, left=5)
    st = tray.ui_state()
    assert len(st["usage_week"]) == 7 and st["usage_week"][-1]["clicks"] == 5
    assert len(st["play_days"]) == 14 and st["settings"]["mica"] is True


def test_icon_endpoint(tray):
    tray.icons.folder.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (48, 48)).save(tray.icons.folder / "bf6.exe.png")
    tray.ui.start()
    base = tray.ui.url().split("/?t=")[0]
    tok = tray.ui.token
    r = urllib.request.urlopen(f"{base}/gameicon/bf6.exe.png?t={tok}")
    assert r.headers["Content-Type"] == "image/png"
    try:
        urllib.request.urlopen(f"{base}/gameicon/bf6.exe.png?t=wrong")
        raise AssertionError("token not checked")
    except urllib.error.HTTPError as e:
        assert e.code == 403
