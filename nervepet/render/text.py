"""CJK-capable text rendered through Pillow into cairo-friendly surfaces.

The project deliberately avoids the GI/cairo bridge, so cairo's own toy text
API is the only text path available and it has no dependable font fallback for
Chinese.  Pillow does: it loads the system Noto CJK font, lays out wrapped
lines, and hands back an RGBA bitmap that is converted to a premultiplied
ARGB32 surface here.  Results are cached, so a bubble's text is shaped once.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = (
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 2),
    ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 2),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", 2),
    ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf", None),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", None),
)

_FONT: ImageFont.FreeTypeFont | None = None
_FONT_SIZE: int = -1


def _font_path() -> tuple[str, int | None]:
    for path, index in _FONT_CANDIDATES:
        if os.path.exists(path):
            return path, index
    return "", None


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    global _FONT, _FONT_SIZE
    if _FONT is not None and _FONT_SIZE == size:
        return _FONT
    path, index = _font_path()
    if path:
        try:
            if index is None:
                _FONT = ImageFont.truetype(path, size)
            else:
                _FONT = ImageFont.truetype(path, size, index=index)
        except Exception:
            _FONT = ImageFont.truetype(path, size)
    else:  # pragma: no cover - every supported desktop has a sans font
        _FONT = ImageFont.load_default()
    _FONT_SIZE = size
    return _FONT


@dataclass
class TextImage:
    surface: cairo.ImageSurface = field(repr=False)
    width: int
    height: int
    _buffer: bytearray = field(default_factory=bytearray, repr=False)


_CACHE: dict[tuple, TextImage] = {}


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for raw in text.split("\n"):
        if not raw:
            lines.append("")
            continue
        line = ""
        for ch in raw:
            if not line or font.getlength(line + ch) <= max_width:
                line += ch
            else:
                lines.append(line)
                line = ch
        lines.append(line)
    return lines or [""]


def text_image(text: str, size: int = 15, color: tuple[int, int, int] = (74, 54, 46),
               alpha: int = 255, max_width: int = 220, line_spacing: int = 4) -> TextImage:
    """Render (possibly multi-line) text to a cached ARGB32 surface."""
    key = (text, size, color, alpha, max_width, line_spacing)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit

    font = _load_font(size)
    lines = _wrap(text, font, max_width)
    line_h = max(1, int(font.getbbox("国Ag")[3] - font.getbbox("国Ag")[1]) + 2)
    widths = [font.getlength(line) for line in lines] or [0.0]
    pad = 2
    w = max(4, int(max(widths)) + pad * 2)
    h = max(4, line_h * len(lines) + line_spacing * (len(lines) - 1) + pad * 2)

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    y = pad
    for line in lines:
        draw.text((pad, y), line, font=font, fill=(*color, alpha))
        y += line_h + line_spacing

    arr = np.array(img, dtype=np.uint8)  # RGBA, straight alpha
    a = arr[..., 3:4].astype(np.uint16)
    prem = np.empty_like(arr)
    # cairo's FORMAT_ARGB32 on little-endian is B,G,R,A (premultiplied)
    prem[..., 0] = (arr[..., 2].astype(np.uint16) * a[..., 0] // 255).astype(np.uint8)
    prem[..., 1] = (arr[..., 1].astype(np.uint16) * a[..., 0] // 255).astype(np.uint8)
    prem[..., 2] = (arr[..., 0].astype(np.uint16) * a[..., 0] // 255).astype(np.uint8)
    prem[..., 3] = arr[..., 3]
    buf = bytearray(np.ascontiguousarray(prem).tobytes())
    surface = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, w, h, w * 4)
    out = TextImage(surface=surface, width=w, height=h, _buffer=buf)
    _CACHE[key] = out
    return out
