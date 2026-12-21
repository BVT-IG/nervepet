#!/usr/bin/env python3
"""Regenerate the README artwork (docs/img/skins.png, docs/img/pets.gif).

Everything is rendered from the same procedural renderers the app uses, so the
pictures cannot drift away from the product.  Run from the repository root:

    python3 tools/make_art.py
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import cairo
import numpy as np
from PIL import Image

from nervepet.body.fly import Fly, State
from nervepet.pet.skins import MAIN_SKINS, SKIN_ORDER, SKINS
from nervepet.pet.soul import PetSoul
from nervepet.render.pet_renderer import TILE, make_pet_renderer
from nervepet.render.text import text_image


def _bg(cr, w, h):
    g = cairo.LinearGradient(0, 0, 0, h)
    g.add_color_stop_rgb(0.0, 0.992, 0.972, 0.938)
    g.add_color_stop_rgb(1.0, 0.955, 0.915, 0.855)
    cr.set_source(g)
    cr.rectangle(0, 0, w, h)
    cr.fill()


def _surface_to_rgb(surface: cairo.ImageSurface, w: int, h: int) -> np.ndarray:
    surface.flush()
    arr = np.frombuffer(surface.get_data(), dtype=np.uint8)
    arr = arr.reshape(h, surface.get_stride() // 4, 4)[:, :w]
    return np.ascontiguousarray(arr[..., [2, 1, 0]])


def _tile(skin: str, pose: str, bubble: str | None = None,
          neural: dict | None = None, startle: float = 0.0) -> cairo.ImageSurface:
    fly = Fly(0.0, 0.0)
    fly.heading = 0.0
    fly.state = State.IDLE
    soul = PetSoul(profile=None, skin=skin)
    if pose == "happy":
        soul.happy = 1.0
        soul.petted = 1.0
    if bubble:
        soul.talk(bubble, seconds=3.0, force=True)
    if startle:
        soul.startled = startle
    renderer = make_pet_renderer(skin, TILE)
    return renderer.render(fly, soul, neural=neural)


def _compose(tile: cairo.ImageSurface) -> Image.Image:
    out = cairo.ImageSurface(cairo.FORMAT_RGB24, TILE, TILE)
    cr = cairo.Context(out)
    _bg(cr, TILE, TILE)
    cr.set_source_surface(tile, 0, 0)
    cr.paint()
    out.flush()
    return Image.fromarray(_surface_to_rgb(out, TILE, TILE))


def _frame(skin: str, pose: str, bubble: str | None = None) -> Image.Image:
    return _compose(_tile(skin, pose, bubble))


def make_sheet(path: str) -> None:
    # The two built-in characters, idle and happy, in a 2x2 sheet.
    cols, cell_w, cell_h, header = 2, 320, 396, 92
    rows = 2
    w, h = cols * cell_w, header + rows * cell_h
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    cr = cairo.Context(surf)
    cr.set_antialias(cairo.ANTIALIAS_GOOD)
    _bg(cr, w, h)

    title = text_image("NervePet · 神经小宠", size=30, color=(70, 50, 40), max_width=900)
    cr.set_source_surface(title.surface, 28, 20)
    cr.paint()
    sub = text_image("同一个 668 神经元连接组：咕咕、初代小飞，以及可拼接的零件角色。", size=15,
                     color=(140, 111, 88), max_width=900)
    cr.set_source_surface(sub.surface, 30, 58)
    cr.paint()

    for row, pose in enumerate(("idle", "happy")):
        for col, skin in enumerate(SKIN_ORDER):
            x = col * cell_w
            y = header + row * cell_h
            cr.set_source_rgba(0.83, 0.74, 0.64, 0.35)
            cr.set_line_width(1)
            cr.move_to(x, y)
            cr.line_to(x + cell_w, y)
            cr.stroke()
            tile = _tile(skin, pose,
                         f"我是{SKINS[skin].short}，请多关照！" if pose == "happy" else None)
            cr.set_source_surface(tile, x + (cell_w - TILE) / 2, y + 4)
            cr.paint()
            name = text_image(SKINS[skin].name, size=18, color=(72, 52, 40), max_width=280)
            cr.set_source_surface(name.surface, x + (cell_w - name.width) / 2, y + TILE + 3)
            cr.paint()
            tag = text_image(SKINS[skin].tagline, size=11, color=(150, 122, 100), max_width=286)
            cr.set_source_surface(tag.surface, x + (cell_w - tag.width) / 2, y + TILE + 31)
            cr.paint()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    surf.write_to_png(path)
    print(f"wrote {path}")


def make_gif(path: str) -> None:
    """A real-time loop: breathing, a pat, hearts, and a wardrobe change."""
    frames: list[Image.Image] = []
    fps, per_skin = 12, 16
    for skin in MAIN_SKINS:
        fly = Fly(0.0, 0.0)
        fly.heading = 0.0
        fly.state = State.IDLE
        soul = PetSoul(profile=None, skin=skin)
        renderer = make_pet_renderer(skin, TILE)
        for i in range(per_skin):
            t = i / fps
            fly.time = t
            fly.gait_phase = (t * 0.7) % 1.0
            if i == 6:
                soul.pet()
                soul.talk(f"我是{SKINS[skin].short}，请多关照！", seconds=2.0, force=True)
            soul.tick(1.0 / fps, fly, None, 0.0, 0.0)
            frames.append(_compose(renderer.render(fly, soul)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pal = [f.convert("P", palette=Image.Palette.ADAPTIVE, colors=128) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=int(1000 / fps), loop=0,
                optimize=True, disposal=2)
    print(f"wrote {path} ({len(frames)} frames)")


def main() -> int:
    make_sheet(os.path.join(ROOT, "docs", "img", "skins.png"))
    make_gif(os.path.join(ROOT, "docs", "img", "pets.gif"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
