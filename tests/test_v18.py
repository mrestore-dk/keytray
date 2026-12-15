import json
import time

import app as M
import cli


def _sessions(tray, rows):
    M.SESSIONS_FILE.write_text(json.dumps(rows), encoding="utf-8")


def _start(days_ago, hhmm):
    t = time.localtime(time.time() - days_ago * 86400)
    return time.strftime("%Y-%m-%d ", t) + hhmm


def test_game_stats(tray):
    _sessions(tray, [
        {"game": "bf6.exe", "start": _start(1, "19:00"), "minutes": 180, "drain": 45, "meters": 900, "clicks": 3000},
        {"game": "bf6.exe", "start": _start(2, "19:10"), "minutes": 120, "drain": 30, "meters": 600, "clicks": 2000},
        {"game": "cs2.exe", "start": _start(3, "20:00"), "minutes": 60, "drain": 10, "meters": 400, "clicks": 900}])
    gs = tray.game_stats()
    assert [g["label"] for g in gs] == ["BF6", "CS2"]
    assert gs[0]["sessions"] == 2 and gs[0]["minutes"] == 300 and gs[0]["drain_h"] == 15.0
    assert gs[0]["longest"] == 180 and gs[0]["play"] == "5 t 00 min"


def test_pregame_warning_once_per_day(tray, monkeypatch):
    now = time.localtime()
    at = f"{now.tm_hour:02d}:{now.tm_min:02d}"
    _sessions(tray, [{"game": "bf6.exe", "start": _start(d, at), "minutes": 180, "drain": 45} for d in (1, 2, 3)])
    tray.settings["pregame_warning"] = True
    tray.game_active, tray.state["pregame_day"] = False, None
    monkeypatch.setattr(type(tray), "charging", property(lambda s: False))
    monkeypatch.setattr(type(tray), "level", property(lambda s: 30))
    tray._pregame_tick()
    tray._pregame_tick()
    assert len(tray.notes) == 1
    assert "BF6" in tray.notes[0] and "45 % batteri" in tray.notes[0] and "30 %" in tray.notes[0]


def test_no_pregame_warning_when_battery_is_enough(tray, monkeypatch):
    now = time.localtime()
    at = f"{now.tm_hour:02d}:{now.tm_min:02d}"
    _sessions(tray, [{"game": "bf6.exe", "start": _start(d, at), "minutes": 60, "drain": 15} for d in (1, 2, 3)])
    monkeypatch.setattr(type(tray), "charging", property(lambda s: False))
    monkeypatch.setattr(type(tray), "level", property(lambda s: 80))
    tray._pregame_tick()
    assert tray.notes == []


def test_wrapped_image_and_texts(tray):
    tray.usage.days = {time.strftime("%Y-%m-%d"): {"inches": 38400 / 0.0254, "left": 48000, "right": 213, "other": 0}}
    tray.state["scores"] = {"cps": 8.4, "reaction": 212}
    tx = tray.wrapped_texts("month")
    assert tx["distance"] == "38,4 km" and tx["clicks"] == "48.213" and tx["cps"] == "8,4 klik/s"
    assert tx["distance_cmp"] == "Det svarer til 91 % af et maraton"
    png = tray.build_wrapped("year").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 20000


def test_battery_hotkey_shows_even_when_osd_is_off(tray):
    tray.osd.enabled = False
    tray.on_hotkey("B")
    assert tray.osd_log[-1][0] == "Batteri 64 %"
    assert tray.osd.enabled is False


def test_dpi_osd_shows_step_but_not_after_profile_change(tray):
    tray.proto.dpi_values = [400, 1000, 1600, 3200, 6400]
    tray.info.update(dpi=1000, polling_hz=4000)
    tray.on_event({"type": "base", "awake": True, "charging": False, "battery": 64, "dpi": 1600, "polling_hz": 4000})
    assert tray.osd_log[-1][:2] == ("1.600 DPI", "Trin 3 af 5, 4.000 Hz")
    n = len(tray.osd_log)
    tray.on_event({"type": "profile", "profile": 2})
    tray.on_event({"type": "base", "awake": True, "charging": False, "battery": 64, "dpi": 400, "polling_hz": 4000})
    assert len(tray.osd_log) == n + 1  # kun profilvisningen


def test_cli_controls_running_keytray(tray, mouse):
    tray.ui.start()
    assert cli.main(["KeyTray.exe", "--profile", "2"], M.DATA) == 0
    assert mouse.state["profile"] == 1
    assert cli.main(["KeyTray.exe", "--profile", "x"], M.DATA) == 1
    tray.ui.stop()
    tray.ui.httpd = None
    assert not (M.DATA / "ipc.json").exists()
    assert cli.main(["KeyTray.exe", "--battery"], M.DATA) == 2


def test_hub_themes_are_allowed(tray):
    import ui_server
    assert {"threatlab-4k", "cobalt-glass", "dracula", "light-clean"} <= ui_server.THEME_IDS


def test_renamed_themes_are_migrated(tray):
    M.SETTINGS_FILE.write_text(json.dumps({"theme": "heimdal-xtp"}), encoding="utf-8")
    assert M.load_settings()["theme"] == "electric-blue"


def test_auto_profile_switch_shows_osd_once(tray):
    tray.settings["profile_names"] = {"2": "BF6"}
    tray.apply_profile(2, "bf6.exe")
    assert tray.osd_log[-1][:2] == ("BF6", "bf6.exe")
    n = len(tray.osd_log)
    tray.on_event({"type": "profile", "profile": 2})  # musen bekræfter skiftet
    tray.on_event({"type": "base", "awake": True, "charging": False, "battery": 64, "dpi": 400, "polling_hz": 4000})
    assert len(tray.osd_log) == n  # ingen dobbelt visning og ingen DPI-visning oveni
