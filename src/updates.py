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
        assets = {a.get("name"): {"url": a.get("browser_download_url", ""), "size": a.get("size", 0)}
                  for a in data.get("assets") or [] if a.get("name")}
        return {"version": data.get("tag_name", ""), "url": data.get("html_url", ""),
                "name": data.get("name", ""), "assets": assets}
    except Exception as e:
        log.info("Update check failed: %s", e)
        return None


def newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


# ---------- opdatering med ét klik (kun den installerede udgave) ----------
SETUP_ASSET = "KeyTray-Setup.exe"
SUMS_ASSET = "SHA256SUMS.txt"
MAX_SETUP = 300 * 1024 * 1024
ALLOWED_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


class UpdateError(Exception):
    pass


def is_installed() -> bool:
    """Sand, når KeyTray er installeret med KeyTray-Setup.exe (Inno Setup lægger unins000.exe ved siden af)."""
    import sys
    from pathlib import Path
    return bool(getattr(sys, "frozen", False)) and (Path(sys.executable).parent / "unins000.exe").exists()


def can_install(rel: dict | None) -> bool:
    assets = (rel or {}).get("assets") or {}
    return SETUP_ASSET in assets and SUMS_ASSET in assets


def _host_ok(url: str) -> bool:
    from urllib.parse import urlparse
    u = urlparse(url)
    return u.scheme == "https" and (u.hostname or "") in ALLOWED_HOSTS


def _open(url: str, timeout: float):
    if not _host_ok(url):
        raise UpdateError(f"Refusing to download from {url}")
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "KeyTray-updater"}), timeout=timeout)
    if not _host_ok(r.geturl()):  # også efter omdirigering
        r.close()
        raise UpdateError("Unexpected download host")
    return r


def expected_sha256(sums: str, name: str) -> str:
    for line in sums.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1].lstrip("*") == name and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            return parts[0].lower()
    raise UpdateError(f"{name} is not in {SUMS_ASSET}")


def download_setup(rel: dict, dest_dir, timeout: float = 30.0):
    """Henter KeyTray-Setup.exe og tjekker den mod SHA256SUMS.txt fra samme release. Returnerer stien."""
    import hashlib
    from pathlib import Path
    if not can_install(rel):
        raise UpdateError("This release has no installer")
    assets = rel["assets"]
    with _open(assets[SUMS_ASSET]["url"], timeout) as r:
        want = expected_sha256(r.read(65536).decode("utf-8", "replace"), SETUP_ASSET)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    part = dest_dir / (SETUP_ASSET + ".part")
    h, total = hashlib.sha256(), 0
    with _open(assets[SETUP_ASSET]["url"], timeout) as r, open(part, "wb") as f:
        while chunk := r.read(1024 * 256):
            total += len(chunk)
            if total > MAX_SETUP:
                raise UpdateError("The installer is unexpectedly large")
            h.update(chunk)
            f.write(chunk)
    if h.hexdigest() != want:
        part.unlink(missing_ok=True)
        raise UpdateError("The checksum does not match. The download was not installed")
    out = dest_dir / f"KeyTray-Setup-{rel['version'].lstrip('v')}.exe"
    part.replace(out)
    return out


def run_setup(path) -> None:
    """Starter installationen i baggrunden. Den lukker KeyTray, opdaterer og starter KeyTray igen."""
    import subprocess
    subprocess.Popen([str(path), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                     close_fds=True)
