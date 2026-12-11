"""KeyTray Wrapped: et billede med måneden, året eller hele tiden i tal, lige til at dele.

Tegnes med Pillow i KeyTrays farver: grafit baggrund, lavendel og de orange Nixie-tal med glød.
"""
from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
GRAPHITE, SURFACE, RULE = (28, 25, 38), (37, 33, 49), (58, 52, 80)
FROST, MINT, NIXIE, INK, MIST = (201, 184, 240), (127, 224, 200), (255, 162, 76), (238, 234, 246), (157, 150, 179)

_FONT_DIRS = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/usr/share/fonts/truetype/dejavu")]


def _font(names: list[str], size: int) -> ImageFont.FreeTypeFont:
    for d in _FONT_DIRS:
        for n in names:
            p = d / n
            if p.exists():
                try:
                    return ImageFont.truetype(str(p), size)
                except OSError:
                    pass
    return ImageFont.load_default(size)


def _fonts():
    num = ["bahnschrift.ttf", "DejaVuSansCondensed-Bold.ttf", "DejaVuSans-Bold.ttf"]
    body = ["segoeui.ttf", "DejaVuSans.ttf"]
    bold = ["segoeuib.ttf", "DejaVuSans-Bold.ttf"]
    return {"hero": _font(num, 210), "big": _font(num, 76), "mid": _font(num, 52), "title": _font(bold, 64),
            "label": _font(body, 30), "small": _font(body, 26), "bold": _font(bold, 30)}


def _glow_text(img: Image.Image, xy, text, font, fill, radius=18):
    """Tekst med en blød glød bag, som de orange tal i KeyTray."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=font, fill=fill + (170,))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius)))
    ImageDraw.Draw(img).text(xy, text, font=font, fill=fill)


def render(d: dict, tx: dict, out: Path) -> Path:
    """d: tallene (se TrayApp.wrapped_data). tx: færdige tekster på brugerens sprog."""
    img = Image.new("RGBA", (W, H), GRAPHITE + (255,))
    f = _fonts()
    dr = ImageDraw.Draw(img)

    # svag lavendel glød øverst
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((-200, -520, W + 200, 420), fill=FROST + (40,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    dr = ImageDraw.Draw(img)

    m = 84
    dr.text((m, 86), "KeyTray Wrapped", font=f["bold"], fill=FROST)
    dr.text((m, 132), tx["period"], font=f["title"], fill=INK)
    dr.text((m, 214), tx["device"], font=f["small"], fill=MIST)

    # helten: distancen
    dr.text((m, 300), tx["l_distance"], font=f["label"], fill=MIST)
    _glow_text(img, (m - 6, 330), tx["distance"], f["hero"], NIXIE)
    dr = ImageDraw.Draw(img)
    dr.text((m, 560), tx["distance_cmp"], font=f["label"], fill=INK)

    # gitter med 2 x 3 tal
    cells = [(tx["l_clicks"], tx["clicks"]), (tx["l_play"], tx["play"]),
             (tx["l_sessions"], tx["sessions"]), (tx["l_longest"], tx["longest"]),
             (tx["l_swaps"], tx["swaps"]), (tx["l_game"], tx["game"])]
    top, colw, rowh = 650, (W - 2 * m) // 2, 150
    dr.line((m, top - 24, W - m, top - 24), fill=RULE, width=2)
    fits = all(dr.textlength(v, font=f["big"]) <= colw - 30 for _, v in cells)
    font = f["big"] if fits else f["mid"]  # samme størrelse i hele gitteret
    for k, (label, value) in enumerate(cells):
        x, y = m + (k % 2) * colw, top + (k // 2) * rowh
        dr.text((x, y), label, font=f["label"], fill=MIST)
        dr.text((x, y + 40 + (0 if fits else 10)), value, font=font, fill=INK)

    # personlige rekorder
    y = top + 3 * rowh + 10
    dr.rounded_rectangle((m, y, W - m, y + 150), radius=26, fill=SURFACE, outline=RULE, width=2)
    for k, (label, value) in enumerate([(tx["l_cps"], tx["cps"]), (tx["l_reaction"], tx["reaction"])]):
        x = m + 36 + k * colw
        dr.text((x, y + 26), label, font=f["label"], fill=MIST)
        dr.text((x, y + 64), value, font=f["mid"], fill=MINT)

    dr.text((m, H - 74), "github.com/mrestore-dk/keytray", font=f["small"], fill=MIST)
    w = dr.textlength("by mrestore", font=f["small"])
    dr.text((W - m - w, H - 74), "by mrestore", font=f["small"], fill=FROST)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, "PNG")
    return out
