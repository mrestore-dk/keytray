def test_info_from_mouse_via_dock(tray):
    i = tray.info
    assert i["battery"] == 64 and i["profile"] == 1 and i["dpi"] == 1000
    assert i["firmware"] == "1.0.11" and i["dock_firmware"] == "1.2.9"
    assert tray.proto.available_hz() == [1000, 2000, 4000, 8000]


def test_set_profile_sends_launcher_command(tray, mouse):
    tray.proto.set_profile(2)
    assert mouse.sent[-1][:4] == [0xB5, 0x0E, 1, 2]  # 0-baseret profil, antal profiler uændret
    assert mouse.state["profile"] == 1


def test_polling_only_chooses_saved_steps(tray, mouse):
    tray.proto.set_polling_hz(8000)
    assert tray.proto.get_info(max_age=0)["polling_hz"] == 8000
    assert mouse.state["pvals"][1][:mouse.state["pnum"][1]] == [2, 3, 4, 5]  # trinene er de samme


def test_dock_light_and_charge_indicator(tray, mouse):
    tray.proto.set_charge_indicator(False)
    assert mouse.sent[-1][:6] == [0xB5, 0x2B, 0, 0, 0, 2] and mouse.state["ci"] == 2
    tray.proto.set_charge_indicator(True)
    assert mouse.state["ci"] == 1


def test_parse_events(tray):
    ev = tray.proto.parse_event([0xE2, 2, 1, 1, 87, 1, 2, 5])
    assert ev["type"] == "base" and ev["battery"] == 87 and ev["charging"] and ev["awake"]
    assert tray.proto.parse_event([0xE5, 1]) == {"type": "profile", "profile": 2}
    assert tray.proto.parse_event([0x01, 2, 3]) is None
