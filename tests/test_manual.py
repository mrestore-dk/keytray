import re
from pathlib import Path

import manual
from test_ui_server import call

DOCS = Path(__file__).resolve().parents[1] / "docs"


def _md(lang):
    return manual.source(DOCS, lang).read_text(encoding="utf-8")


def test_every_internal_link_has_a_heading():
    for lang in ("en", "da"):
        md = _md(lang)
        anchors = {manual.slug(h) for h in re.findall(r"^#{1,4} (.+)$", md, re.M)}
        links = set(re.findall(r"\]\(#([^)]+)\)", md))
        assert links and links <= anchors, (lang, links - anchors)


def test_images_exist_and_languages_match():
    imgs = {lang: re.findall(r"!\[[^\]]*\]\(([^)]+)\)", _md(lang)) for lang in ("en", "da")}
    for paths in imgs.values():
        for p in paths:
            assert (DOCS / p).is_file(), p
    assert [p.split("/")[-1] for p in imgs["en"]] == [p.split("/")[-1] for p in imgs["da"]]
    count = lambda lang: len(re.findall(r"^## ", _md(lang), re.M))  # noqa: E731
    assert count("en") == count("da")


def test_html_escapes_text():
    out = manual.to_html("Hello <script>x</script> **bold** `a<b`", lambda t: (t, False), lambda s: s)
    assert "<script>" not in out and "&lt;script&gt;" in out and "<strong>bold</strong>" in out


def test_help_page_in_window(tray):
    tray.ui.start()
    url, token = tray.ui.url(), tray.ui.token
    status, body = call(url, f"/help?t={token}&lang=da&theme=dark")
    html = body.decode()
    assert status == 200 and "KeyTray-manual" in html and 'id="fejlfinding"' in html
    assert "/help-img/da/overview.png?t=" in html and "contextmenu" in html
    assert call(url, f"/help-img/da/overview.png?t={token}")[0] == 200
    assert call(url, f"/help-img/../../src/app.py?t={token}")[0] == 404
    assert call(url, "/help-img/da/overview.png")[0] == 403


def test_pdf_html_embeds_images():
    html = manual.pdf_html(DOCS, "en")
    assert html.count("data:image/png;base64,") == len(re.findall(r"!\[", _md("en")))
    assert 'data-theme="light"' in html
