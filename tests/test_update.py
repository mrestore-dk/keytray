import hashlib
import io

import pytest

import updates

SETUP = b"MZ fake installer " * 1000


class FakeResp(io.BytesIO):
    def __init__(self, data, url):
        super().__init__(data)
        self._url = url

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _rel(sums=None, setup_url="https://github.com/mrestore-dk/keytray/releases/download/v9.9.0/KeyTray-Setup.exe"):
    return {"version": "v9.9.0", "url": "https://github.com/x", "assets": {
        "KeyTray-Setup.exe": {"url": setup_url, "size": len(SETUP)},
        "SHA256SUMS.txt": {"url": "https://github.com/mrestore-dk/keytray/releases/download/v9.9.0/SHA256SUMS.txt"}}}


def _serve(monkeypatch, sums_text, setup=SETUP, final_host="objects.githubusercontent.com"):
    def fake_urlopen(req, timeout=0):
        url = req.full_url
        if url.endswith("SHA256SUMS.txt"):
            return FakeResp(sums_text.encode(), url)
        return FakeResp(setup, f"https://{final_host}/download/KeyTray-Setup.exe")
    monkeypatch.setattr(updates.urllib.request, "urlopen", fake_urlopen)


def _sums(data=SETUP):
    return f"{hashlib.sha256(data).hexdigest()}  KeyTray-Setup.exe\nabc  KeyTray.exe\n"


def test_downloads_and_verifies(tmp_path, monkeypatch):
    _serve(monkeypatch, _sums())
    out = updates.download_setup(_rel(), tmp_path)
    assert out.name == "KeyTray-Setup-9.9.0.exe" and out.read_bytes() == SETUP


def test_wrong_checksum_is_not_kept(tmp_path, monkeypatch):
    _serve(monkeypatch, _sums(b"something else"))
    with pytest.raises(updates.UpdateError, match="checksum"):
        updates.download_setup(_rel(), tmp_path)
    assert not list(tmp_path.iterdir())


def test_refuses_foreign_hosts(tmp_path, monkeypatch):
    _serve(monkeypatch, _sums())
    with pytest.raises(updates.UpdateError):
        updates.download_setup(_rel(setup_url="https://evil.example/KeyTray-Setup.exe"), tmp_path)
    with pytest.raises(updates.UpdateError):
        updates.download_setup(_rel(setup_url="http://github.com/KeyTray-Setup.exe"), tmp_path)
    _serve(monkeypatch, _sums(), final_host="evil.example")  # omdirigeret til en fremmed vært
    with pytest.raises(updates.UpdateError):
        updates.download_setup(_rel(), tmp_path)


def test_missing_installer_in_release():
    assert not updates.can_install({"assets": {"KeyTray.exe": {}}})
    with pytest.raises(updates.UpdateError):
        updates.expected_sha256("abc  other.exe", "KeyTray-Setup.exe")


def test_portable_opens_release_page(tray, monkeypatch):
    opened = []
    tray.update_info = _rel()
    monkeypatch.setattr(updates, "is_installed", lambda: False)
    monkeypatch.setattr(tray, "open_update", lambda *a: opened.append(1))
    tray.update_now()
    assert opened == [1] and tray.ui_state()["update_now"] is False


def test_installed_downloads_runs_setup_and_quits(tray, monkeypatch, tmp_path):
    import threading
    tray.update_info = _rel()
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    monkeypatch.setattr(updates, "download_setup", lambda rel, d: tmp_path / "KeyTray-Setup-9.9.0.exe")
    ran, done = [], threading.Event()
    monkeypatch.setattr(updates, "run_setup", lambda p: ran.append(p))
    monkeypatch.setattr(tray, "quit", lambda *a: done.set())
    monkeypatch.setattr("time.sleep", lambda s: None)
    assert tray.ui_state()["update_now"] is True
    tray.update_now()
    assert done.wait(5) and ran and tray.notes[-1].startswith("Henter KeyTray v9.9.0")


def test_welcome_only_for_new_users(tray):
    import app as M
    assert tray.ui_state()["welcome"] is True  # tom datamappe = ny bruger
    tray.set_welcome(True)
    M.STATE_FILE.unlink()  # en eksisterende bruger fra før 1.9, der har settings.json, men ingen markering
    again = M.TrayApp()
    try:
        assert again.ui_state()["welcome"] is False
    finally:
        again.stop.set()
