import json
import urllib.error
import urllib.request

import pytest


def call(url, path, data=None, token=None, host=None):
    req = urllib.request.Request(url.split("/?")[0] + path, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    if token:
        req.add_header("X-KeyTray-Token", token)
    if host:
        req.add_header("Host", host)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


@pytest.fixture
def server(tray):
    tray.ui.start()
    return tray.ui.url(), tray.ui.token, tray


def test_requires_token(server):
    url, token, _ = server
    assert call(url, "/api/state")[0] == 403
    assert call(url, "/api/state", token="wrong")[0] == 403
    assert call(url, "/api/state", token=token)[0] == 200


def test_rejects_foreign_host(server):
    url, token, _ = server
    assert call(url, "/api/state", token=token, host="evil.example")[0] == 403


def test_pack_meta_validation(server):
    url, token, tray = server
    assert call(url, "/api/pack_meta", {"p": "A", "name": "Pink", "color": "#E2457E"}, token)[0] == 200
    assert tray.settings["pack_names"]["A"] == "Pink"
    assert call(url, "/api/pack_meta", {"p": "C", "name": "x"}, token)[0] == 400
    assert call(url, "/api/pack_meta", {"p": "A", "color": "red;"}, token)[0] == 400


def test_score_validation(server):
    url, token, tray = server
    assert call(url, "/api/score", {"kind": "cps", "value": 9.3}, token)[0] == 200
    assert call(url, "/api/score", {"kind": "reaction", "value": 5}, token)[0] == 400
    assert call(url, "/api/score", {"kind": "cps", "value": 500}, token)[0] == 400
    assert tray.state["scores"] == {"cps": 9.3}


def test_only_whitelisted_settings(server):
    url, token, tray = server
    assert call(url, "/api/setting", {"key": "milestones", "value": False}, token)[0] == 200
    assert tray.settings["milestones"] is False
    assert call(url, "/api/setting", {"key": "game_profiles", "value": {}}, token)[0] == 400
