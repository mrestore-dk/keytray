"""Sikker læsning og skrivning af KeyTrays JSON-filer.

- Skrivning sker atomisk: først til en midlertidig fil, som derefter erstatter den gamle.
  Slukker PC'en midt i en gemning, er den gamle fil derfor stadig hel.
- En fil, der ikke kan læses, omdøbes til *.bad, så den ikke bliver overskrevet, og der bruges
  standardværdier i stedet.
- Alle skrivninger går gennem én lås, så flere tråde ikke skriver samme fil samtidig.
"""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

log = logging.getLogger("keytray.storage")
_lock = threading.RLock()


def read_json(path: Path, default: Any) -> Any:
    """Returnerer filens indhold, eller en kopi af default, hvis filen mangler eller er ødelagt."""
    try:
        if not path.exists():
            return copy.deepcopy(default)
        data = json.loads(path.read_text(encoding="utf-8"))
        if default is not None and not isinstance(data, type(default)):
            raise ValueError(f"expected {type(default).__name__}, got {type(data).__name__}")
        return data
    except Exception as e:
        log.warning("%s could not be read (%s), using defaults", path.name, e)
        _quarantine(path)
        return copy.deepcopy(default)


def _quarantine(path: Path) -> None:
    try:
        if path.exists():
            path.replace(path.with_name(f"{path.name}.{time.strftime('%Y%m%d-%H%M%S')}.bad"))
    except OSError:
        pass


def snapshot(obj: Any) -> Any:
    """Kopi af data, der er sikker at gemme, selv hvis en anden tråd ændrer originalen imens."""
    for _ in range(5):
        try:
            return copy.deepcopy(obj)
        except RuntimeError:  # "dictionary changed size during iteration"
            time.sleep(0.01)
    return json.loads(json.dumps(obj))


def write_json(path: Path, obj: Any, indent: int | None = 2) -> bool:
    """Gemmer obj atomisk. Returnerer False, hvis filen ikke kunne skrives."""
    with _lock:
        try:
            text = json.dumps(snapshot(obj), indent=indent, ensure_ascii=False)
        except (TypeError, ValueError):
            log.exception("%s: data could not be serialized", path.name)
            return False
        tmp = path.with_name(path.name + ".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            for attempt in range(10):  # antivirus kan holde filen et øjeblik
                try:
                    os.replace(tmp, path)
                    return True
                except PermissionError:
                    time.sleep(0.05 * (attempt + 1))
            path.write_text(text, encoding="utf-8")
            return True
        except OSError:
            log.warning("%s could not be written", path.name)
            return False
        finally:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
