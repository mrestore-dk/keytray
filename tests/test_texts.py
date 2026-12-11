import re
from pathlib import Path

import i18n
import updates

UI = (Path(__file__).resolve().parents[1] / "src" / "ui.html").read_text(encoding="utf-8")


def test_app_texts_exist_in_both_languages():
    assert set(i18n.STRINGS["da"]) == set(i18n.STRINGS["en"])


def test_window_texts_exist_in_both_languages():
    da, en = UI[UI.index("da:{"):UI.index("en:{")], UI[UI.index("en:{"):]
    keys = lambda s: set(re.findall(r'[{,\s]([a-z0-9_]+):"', s))  # noqa: E731
    used = set(re.findall(r'tr\("([a-z0-9_]+)"\)', UI)) | set(re.findall(r'data-t="([a-z0-9_]+)"', UI))
    assert not used - keys(da), "missing Danish texts"
    assert not used - keys(en), "missing English texts"


def test_window_blocks_browser_shortcuts():
    assert '"contextmenu"' in UI and 'e.key==="F12"' in UI


def test_version_compare():
    assert updates.newer("v1.7.1", "1.7.0")
    assert not updates.newer("v1.6.0", "1.7.0")
    assert not updates.newer("garbage", "1.7.0")
