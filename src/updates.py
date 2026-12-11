"""Opdateringstjek mod GitHub Releases (kan slås fra i indstillingerne).

Sender kun en almindelig forespørgsel til GitHubs API om den nyeste version.
Ingen oplysninger om brugeren, musen eller indstillingerne sendes med.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.request

log = logging.getLogger("keytray.updates")
API = "https://api.github.com/repos/mrestore-dk/keytray/releases/latest"


def parse_version(v: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", v or "")
    return tuple(int(n) for n in nums[:3]) or (0,)


def latest_release(timeout: float = 8.0) -> dict | None:
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json",
                                                "User-Agent": "KeyTray-update-check"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return {"version": data.get("tag_name", ""), "url": data.get("html_url", ""),
                "name": data.get("name", "")}
    except Exception as e:
        log.info("Update check failed: %s", e)
        return None


def newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)
