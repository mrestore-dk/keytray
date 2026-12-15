"""Laver THIRD_PARTY_NOTICES.md ud fra de pakker, KeyTray faktisk bygges med.

    python tools/third_party.py

Køres også af GitHub Actions før hver build, så filen altid passer til den udgivne version.
Den indeholder navn, version og licens for hver pakke og den fulde licenstekst.
"""
from __future__ import annotations

import re
import sys
from importlib import metadata as md
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = ["pystray", "hidapi", "Pillow", "psutil", "pywebview", "pythonnet"]

# Komponenter, der kommer med i exe-filen uden at være Python-pakker
EXTRA = [
    ("Python", "Python Software Foundation License 2.0", "https://docs.python.org/3/license.html",
     "The Python runtime is included in KeyTray.exe."),
    ("PyInstaller bootloader", "GPL 2.0 with a bootloader exception",
     "https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt",
     "The exception allows the bootloader to be distributed with programs under any license."),
    ("Microsoft Edge WebView2 SDK", "Microsoft license, redistributable",
     "https://www.nuget.org/packages/Microsoft.Web.WebView2/",
     "The WebView2 loader DLLs come with pywebview. WebView2 itself is part of Windows."),
    ("Libraries bundled with Pillow", "Various permissive licenses (libjpeg, libpng, zlib, libwebp, FreeType and others)",
     "https://github.com/python-pillow/Pillow/blob/main/LICENSE", "See the Pillow license for the full list."),
]

NOTES = {
    "pystray": ("pystray is licensed under the GNU LGPL v3. KeyTray uses it unmodified as a separate library. "
                "The source code is at https://github.com/moses-palmer/pystray. Because KeyTray is open source, "
                "you can rebuild KeyTray with a modified version of pystray using `build.bat`."),
    "hidapi": "hidapi is available under several licenses. KeyTray uses it under the BSD license.",
}


def _deps(name: str, seen: dict) -> None:
    try:
        dist = md.distribution(name)
    except md.PackageNotFoundError:
        return
    key = dist.metadata["Name"].lower()
    if key in seen:
        return
    seen[key] = dist
    for req in dist.requires or []:
        if "extra ==" in req:
            continue
        marker = req.split(";", 1)[1] if ";" in req else ""
        if marker and ("win32" not in marker and "nt" not in marker and "!=" not in marker):
            continue  # kun til andre styresystemer
        _deps(re.split(r"[ ;<>=!\[~(]", req)[0], seen)


LICENSE_OVERRIDE = {"hidapi": "BSD (one of three license options)", "clr_loader": "MIT"}


def _license(dist) -> str:
    m = dist.metadata
    if m["Name"].lower() in LICENSE_OVERRIDE:
        return LICENSE_OVERRIDE[m["Name"].lower()]
    lic = (m.get("License-Expression") or "").strip()
    if not lic:
        first = (m.get("License") or "").strip().splitlines()
        lic = first[0] if first and len(first[0]) < 60 else ""
    if not lic:
        lic = ", ".join(c.split(" :: ")[-1] for c in m.get_all("Classifier") or [] if c.startswith("License"))
    return lic or "See license text"


def _texts(dist) -> list[tuple[str, str]]:
    out = []
    for f in dist.files or []:
        if re.search(r"(LICEN[CS]E|COPYING)", f.name, re.I):
            try:
                out.append((f.name, Path(dist.locate_file(f)).read_text(encoding="utf-8", errors="replace")))
            except OSError:
                pass
    if dist.metadata["Name"].lower() == "hidapi":
        out = [t for t in out if "bsd" in t[0].lower()] or out
    return out


def build() -> str:
    seen: dict = {}
    for name in TOP:
        _deps(name, seen)
    missing = [n for n in TOP if n.lower() not in seen]
    if missing:
        sys.exit("Install the requirements first: " + ", ".join(missing))
    dists = sorted(seen.values(), key=lambda d: d.metadata["Name"].lower())
    lines = ["# Third-party notices", "",
             "KeyTray is licensed under the MIT License (see LICENSE). KeyTray.exe and the installer also contain "
             "the following third-party software. Thank you to everyone who made it.", "",
             "| Component | Version | License |", "|---|---|---|"]
    for d in dists:
        url = d.metadata.get("Home-page") or next((u.split(", ", 1)[-1] for u in d.metadata.get_all("Project-URL") or []
                                                    if "source" in u.lower() or "home" in u.lower()), "")
        name = f"[{d.metadata['Name']}]({url})" if url else d.metadata["Name"]
        lines.append(f"| {name} | {d.version} | {_license(d)} |")
    for name, lic, url, _ in EXTRA:
        lines.append(f"| [{name}]({url}) | | {lic} |")
    lines += ["", "## Notes", ""]
    for d in dists:
        note = NOTES.get(d.metadata["Name"].lower())
        if note:
            lines += [f"- {note}"]
    for name, _, _, note in EXTRA:
        lines += [f"- **{name}:** {note}"]
    lines += ["", "## License texts", ""]
    for d in dists:
        for fname, text in _texts(d):
            lines += [f"### {d.metadata['Name']} {d.version} ({fname})", "", "```", text.strip(), "```", ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    out = ROOT / "THIRD_PARTY_NOTICES.md"
    out.write_text(build(), encoding="utf-8")
    print(out)
