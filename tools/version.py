"""Skriver KeyTrays version (APP_VERSION i src/app.py). Bruges af byggetrinene."""
import re
from pathlib import Path

src = (Path(__file__).resolve().parents[1] / "src" / "app.py").read_text(encoding="utf-8")
print(re.search(r'APP_VERSION = "(.+?)"', src)[1])
