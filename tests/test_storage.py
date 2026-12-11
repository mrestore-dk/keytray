import json
import threading

import storage


def test_atomic_write_and_read(tmp_path):
    p = tmp_path / "x.json"
    assert storage.write_json(p, {"a": 1})
    assert storage.read_json(p, {}) == {"a": 1}
    assert not list(tmp_path.glob("*.tmp"))


def test_corrupt_file_is_kept_aside(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"language": "da", ', encoding="utf-8")  # halvt skrevet fil
    assert storage.read_json(p, {"x": 1}) == {"x": 1}
    assert not p.exists()
    assert len(list(tmp_path.glob("settings.json.*.bad"))) == 1


def test_wrong_top_level_type(tmp_path):
    p = tmp_path / "sessions.json"
    p.write_text('{"not": "a list"}', encoding="utf-8")
    assert storage.read_json(p, []) == []


def test_default_is_copied(tmp_path):
    default = {"list": []}
    storage.read_json(tmp_path / "missing.json", default)["list"].append(1)
    assert default == {"list": []}


def test_save_while_other_thread_changes_data(tmp_path):
    p, data, stop = tmp_path / "state.json", {}, threading.Event()

    def churn():
        i = 0
        while not stop.is_set():
            data[f"k{i % 500}"] = i
            data.pop(f"k{(i + 250) % 500}", None)
            i += 1

    t = threading.Thread(target=churn)
    t.start()
    try:
        for _ in range(200):
            assert storage.write_json(p, data)
    finally:
        stop.set()
        t.join()
    json.loads(p.read_text(encoding="utf-8"))
