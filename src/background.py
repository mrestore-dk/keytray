"""Egen baggrund i KeyTray-vinduet.

Billedet tjekkes og gemmes som en ny JPEG i KeyTrays mappe: højst 3840 x 2160 og uden metadata
(fx GPS-position fra en telefon). Originalen bliver ikke rørt.
"""
from __future__ import annotations

import io
import os
from pathlib import Path

from PIL import Image, ImageOps

MAX_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 60_000_000  # beskytter mod "dekompressionsbomber"
FILE_NAME = "background.jpg"


def save(raw: bytes, data_dir: Path) -> Path:
    if not raw:
        raise ValueError("Empty file")
    if len(raw) > MAX_BYTES:
        raise ValueError("The image is larger than 15 MB")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ("PNG", "JPEG", "WEBP", "GIF", "BMP"):
                raise ValueError("Use a PNG, JPG, WebP, GIF or BMP image")
            im = ImageOps.exif_transpose(im)
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (28, 25, 38))
                bg.paste(im, mask=im.getchannel("A"))
                im = bg
            else:
                im = im.convert("RGB")
            im.thumbnail((3840, 2160), Image.LANCZOS)
            out = data_dir / FILE_NAME
            tmp = data_dir / (FILE_NAME + ".tmp")
            im.save(tmp, "JPEG", quality=88, optimize=True)  # gemmes uden EXIF og andre metadata
            os.replace(tmp, out)
            return out
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError("The image is too large") from None
    except OSError:
        raise ValueError("The file is not an image KeyTray can read") from None


def remove(data_dir: Path) -> None:
    try:
        (data_dir / FILE_NAME).unlink(missing_ok=True)
    except OSError:
        pass


def path(data_dir: Path) -> Path | None:
    p = data_dir / FILE_NAME
    return p if p.exists() else None
