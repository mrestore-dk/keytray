import io

from PIL import Image

import urllib.error
import urllib.request

from test_ui_server import call


def _png(size=(1200, 800), exif_gps=True) -> bytes:
    im = Image.new("RGB", size, (40, 90, 200))
    buf = io.BytesIO()
    if exif_gps:
        ex = Image.Exif()
        ex[0x8825] = {1: "N", 2: (55.0, 40.0, 0.0)}  # GPS
        im.save(buf, "JPEG", exif=ex.tobytes())
    else:
        im.save(buf, "PNG")
    return buf.getvalue()


def _upload(url, token, raw, ctype="image/jpeg"):
    req = urllib.request.Request(url.split("/?")[0] + "/api/background", data=raw,
                                 headers={"Content-Type": ctype, "X-KeyTray-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except urllib.error.URLError:  # serveren afviste og lukkede, før hele filen var sendt
        return 413


def test_upload_strips_metadata_and_scales(tray):
    import app as M
    tray.ui.start()
    url, token = tray.ui.url(), tray.ui.token
    assert _upload(url, token, _png((6000, 4000))) == 200
    assert tray.settings["bg_image"] is True and tray.settings["bg_version"] > 0
    with Image.open(M.DATA / "background.jpg") as im:
        assert im.size == (3240, 2160) and im.format == "JPEG"
        assert 0x8825 not in im.getexif()
    status, body = call(url, "/background?t=" + token)
    assert status == 200 and body[:2] == b"\xff\xd8"


def test_rejects_bad_files(tray):
    tray.ui.start()
    url, token = tray.ui.url(), tray.ui.token
    assert _upload(url, token, b"not an image") == 400
    assert _upload(url, "wrong", _png()) == 403
    assert _upload(url, token, b"x" * (16 * 1024 * 1024)) == 413
    assert tray.settings["bg_image"] is False


def test_remove_and_clamp(tray):
    import app as M
    tray.ui.start()
    url, token = tray.ui.url(), tray.ui.token
    _upload(url, token, _png(exif_gps=False), "image/png")
    tray.change_setting("bg_dim", 500)
    assert tray.settings["bg_dim"] == 90
    assert call(url, "/api/action", {"name": "bg_remove"}, token)[0] == 200
    assert tray.settings["bg_image"] is False and not (M.DATA / "background.jpg").exists()
