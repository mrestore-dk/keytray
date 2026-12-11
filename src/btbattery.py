"""Batteri for andre Bluetooth-enheder (fx et Keychron-tastatur i Bluetooth-tilstand).

Windows gemmer batteriniveauet for Bluetooth-enheder, der understøtter det, i egenskaben
DEVPKEY_Bluetooth_Battery. Den læses med PowerShell. Keychron-tastaturer i 2.4G- eller
kabeltilstand oplyser ikke batteri til Windows og kan derfor ikke vises.
"""
from __future__ import annotations

import logging
import os
import subprocess

log = logging.getLogger("keytray.bt")

PS = r"""
$key = '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2'
Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
  Where-Object { $_.FriendlyName -like '*FILTER*' } |
  ForEach-Object {
    $b = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName $key -ErrorAction SilentlyContinue
    if ($b -and $b.Data -ne $null) { "$($_.FriendlyName)|$($b.Data)" }
  } | Sort-Object -Unique
"""


def query(name_filter: str = "Keychron") -> list[tuple[str, int]]:
    if os.name != "nt":
        return []
    flt = name_filter.replace("'", "").replace("*", "")
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", PS.replace("FILTER", flt)],
            capture_output=True, text=True, timeout=30, creationflags=0x08000000,
        ).stdout
    except Exception as e:
        log.warning("Bluetooth battery query failed: %s", e)
        return []
    res = {}
    for line in out.splitlines():
        if "|" in line:
            name, val = line.rsplit("|", 1)
            try:
                res[name.strip()] = int(val)
            except ValueError:
                pass
    return sorted(res.items())
