import json
import time

import app as M


def test_profile_names_and_colors(tray):
    tray.settings["profile_names"] = {"2": "BF6"}
    tray.settings["profile_colors"] = {"2": "#FFA24C"}
    assert tray.profile_label(2) == "BF6"
    assert tray.profile_color(2) == "#FFA24C"


def test_battery_swap_names_and_osd(tray, mouse):
    tray.settings["pack_names"] = {"B": "Lilla"}
    tray.settings["pack_colors"] = {"B": "#9B5CF0"}
    tray.state.update(pack="A", last_swap=0)
    mouse.state["batt"] = 98
    tray.prev_level = 40
    tray.poll()
    assert tray.state["pack"] == "B"
    assert tray.osd_log[-1][0] == "Lilla i brug" and tray.osd_log[-1][2] == "#9B5CF0"


def test_swap_right_after_previous_is_ignored(tray):
    tray.state.update(pack="A", last_swap=time.time())
    tray.mark_swap()
    assert tray.state["pack"] == "A"


def test_battery_health_history_and_trend(tray):
    tray.state.update(pack="A", packs={}, pack_history=[])
    for hours in (16, 16, 16, 14, 13, 12.5):
        for _p, h in ((tray.state["pack"], hours), (None, 16)):
            d = tray._pack()
            d["c_drop"], d["c_hours"] = 80, h
            tray.state["last_swap"] = 0
            tray.mark_swap(auto=True)
    s = tray.pack_stats()["packs"]
    assert s["A"]["history"] == [20.0, 20.0, 20.0, 17.5, 16.2, 15.6]
    assert s["A"]["trend"] < -15 and s["B"]["trend"] == 0


def test_short_cycles_are_not_recorded(tray):
    tray.state.update(pack="A", packs={}, pack_history=[], last_swap=0)
    tray._pack().update(c_drop=10, c_hours=2)
    tray.mark_swap(auto=True)
    assert tray.state["pack_history"] == []


def test_milestones_silent_first_then_notify(tray):
    tray.settings.update(quiet_in_games=False, milestones=True, usage_tracking=True)
    tray.usage.days = {"2026-12-01": {"inches": 20000 / 0.0254, "left": 9000, "right": 0, "other": 0}}
    tray.state.pop("milestones", None)
    tray._milestone_tick()
    assert tray.notes == []
    tray.usage.days["2026-12-02"] = {"inches": 23000 / 0.0254, "left": 2000, "right": 0, "other": 0}
    for _ in range(4):
        tray._milestone_tick()
    assert tray.notes == ["Din mus har nu kørt 21,1 km: et halvmaraton!",
                          "Din mus har nu kørt 42,2 km: et helt maraton!",
                          "10.000 klik i alt. Din G6 HE kan mærke det!"]


def test_milestone_waits_while_gaming(tray):
    tray.settings.update(quiet_in_games=True)
    tray.state["milestones"] = {"dist": 0, "clicks": 0}
    tray.usage.days = {"d": {"inches": 2000 / 0.0254, "left": 0, "right": 0, "other": 0}}
    tray.game_active = True
    tray._milestone_tick()
    assert tray.notes == []
    tray.game_active = False
    tray._milestone_tick()
    assert len(tray.notes) == 1


def test_weekly_summary(tray):
    now = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - 3600))
    M.SESSIONS_FILE.write_text(json.dumps([
        {"game": "bf6.exe", "start": now, "minutes": 190},
        {"game": "bf6.exe", "start": now, "minutes": 75},
        {"game": "bf6.exe", "start": "2020-01-01 10:00", "minutes": 999}]), encoding="utf-8")
    tray.usage.days = {time.strftime("%Y-%m-%d"): {"inches": 3200 / 0.0254, "left": 5000, "right": 400, "other": 0}}
    tray.state["swap_log"] = [int(time.time()) - 100, 1]
    txt = tray.weekly_text()
    assert txt.startswith("Ugen der gik: 3,2 km, 5.400 klik, 1 batteriskift.")
    assert "på 2 sessioner" in txt and "bf6, 3 t 10 min" in txt


def test_scores_keep_best(tray):
    tray.save_score("cps", 8.4)
    tray.save_score("cps", 7.0)
    tray.save_score("reaction", 230)
    assert tray.save_score("reaction", 199) == {"cps": 8.4, "reaction": 199}


def test_auto_profile_for_game_in_foreground(tray, monkeypatch):
    import winutil
    tray.settings.update(auto_profile=True, auto_profile_mode="foreground", game_profiles={"bf6.exe": 2},
                         default_profile=1)
    monkeypatch.setattr(winutil, "foreground_exe", lambda: "bf6.exe")
    tray.active_game, _ = tray._scan_games()
    assert tray.auto_target()[0] == 2
    monkeypatch.setattr(winutil, "foreground_exe", lambda: "explorer.exe")
    tray.active_game, _ = tray._scan_games()
    assert tray.auto_target()[0] == 1


def test_settings_with_wrong_type_fall_back(tray):
    M.SETTINGS_FILE.write_text(json.dumps({"low_battery_warning": "tyve", "language": "en", "game_sens": 2}),
                               encoding="utf-8")
    s = M.load_settings()
    assert s["low_battery_warning"] == M.DEFAULT_SETTINGS["low_battery_warning"]
    assert s["language"] == "en" and s["game_sens"] == 2
