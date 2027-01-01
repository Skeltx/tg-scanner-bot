from __future__ import annotations

import io
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from bot.config import Settings

_FONT_CANDIDATES = [
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def find_font() -> str:
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            return path
    raise RuntimeError("No Cyrillic-capable font found for tests")


def make_page(
    lines: Sequence[str],
    size: tuple[int, int] = (1240, 1754),
    font_size: int = 44,
) -> Image.Image:
    img = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(find_font(), font_size)
    y = 150
    for line in lines:
        draw.text((100, y), line, font=font, fill="black")
        y += int(font_size * 1.6)
    return img


def page_to_bgr(img: Image.Image) -> np.ndarray:
    rgb = np.array(img.convert("RGB"))
    return np.ascontiguousarray(rgb[:, :, ::-1])


def to_jpeg_bytes(img: Image.Image, quality: int = 92) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def make_settings(**overrides) -> Settings:
    base: dict = {"bot_token": "test", "allowed_user_ids": frozenset({1})}
    base.update(overrides)
    return Settings(**base)
