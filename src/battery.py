"""Batterilog (CSV) og estimat af resterende tid."""
from __future__ import annotations

import csv
import time
from pathlib import Path


class BatteryTracker:
    def __init__(self, csv_path: Path):
        self.csv_path = csv_path
        self.samples: list[tuple[float, int]] = []  # (tid, niveau) siden sidste opladning/batteriskift

    def add(self, level: int, charging: bool | None, profile: int | None = None) -> None:
        now = time.time()
        self._log(now, level, charging, profile)
        if charging:
            self.samples = []
            return
        # Niveauet steg (nyt batteri eller opladet): start forfra
        if self.samples and level > self.samples[-1][1] + 1:
            self.samples = []
        self.samples.append((now, level))
        cutoff = now - 12 * 3600
        self.samples = [s for s in self.samples if s[0] >= cutoff]

    def hours_left(self) -> float | None:
        if len(self.samples) < 2:
            return None
        (t0, l0), (t1, l1) = self.samples[0], self.samples[-1]
        hours, drop = (t1 - t0) / 3600, l0 - l1
        if hours < 0.5 or drop < 2:
            return None
        return l1 / (drop / hours)

    def _log(self, ts: float, level: int, charging: bool | None, profile: int | None) -> None:
        new = not self.csv_path.exists()
        try:
            with open(self.csv_path, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["timestamp", "battery", "charging", "profile"])
                w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)), level,
                            int(bool(charging)), profile or ""])
        except OSError:
            pass


def format_hours(h: float, lang: str) -> str:
    total = int(round(h * 60))
    hh, mm = divmod(total, 60)
    unit = "t" if lang == "da" else "h"
    return f"{hh} {unit} {mm:02d} min" if hh else f"{mm} min"
