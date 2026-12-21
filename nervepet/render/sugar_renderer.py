"""Draws consumable treats and the play bubble.

A treat is a little golden star cookie: recognisable at 16 px, warm on any
wallpaper, and clearly something a pet would chase.  The play toy is a soap
bubble with an iridescent rim — the pet follows it with the same odour-to-DNa
pathway used for food, but the toy is not edible.
"""

from __future__ import annotations

import math

import cairo

TILE = 48  # comfortably larger than the biggest treat plus its shadow
TOY_TILE = 72


class SugarRenderer:
    def __init__(self, tile: int = TILE):
        self.tile = tile
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, tile, tile)
        self.cr = cairo.Context(self.surface)
        self.cr.set_antialias(cairo.ANTIALIAS_GOOD)

    def render(self, drop) -> cairo.ImageSurface:
        cr = self.cr
        cr.save()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_OVER)
        c = self.tile / 2.0
        r = max(3.0, drop.draw_radius * 1.15)
        self._draw_shadow(cr, c, r)
        self._draw_cookie(cr, c, r, drop)
        self.surface.flush()
        return self.surface

    def _draw_shadow(self, cr, c: float, r: float) -> None:
        cr.save()
        cr.translate(c, c + r * 0.38)
        cr.scale(1.0, 0.42)
        g = cairo.RadialGradient(0, 0, r * 0.15, 0, 0, r * 1.25)
        g.add_color_stop_rgba(0.0, 0.25, 0.15, 0.02, 0.34)
        g.add_color_stop_rgba(1.0, 0.25, 0.15, 0.02, 0.0)
        cr.set_source(g)
        cr.arc(0, 0, r * 1.25, 0, 2 * math.pi)
        cr.fill()
        cr.restore()

    def _draw_cookie(self, cr, c: float, r: float, drop) -> None:
        cr.save()
        cr.translate(c, c)
        cr.rotate(-0.18 + drop.age * 0.08)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.move_to(0, -r)
        for i in range(1, 10):
            rr = r if i % 2 == 0 else r * 0.50
            ang = -math.pi / 2 + i * math.pi / 5
            cr.line_to(math.cos(ang) * rr, math.sin(ang) * rr)
        cr.close_path()
        body = cairo.RadialGradient(-r * 0.32, -r * 0.38, r * 0.08, 0, 0, r * 1.15)
        body.add_color_stop_rgba(0.0, 1.00, 0.93, 0.62, 1.0)
        body.add_color_stop_rgba(0.5, 0.99, 0.76, 0.29, 1.0)
        body.add_color_stop_rgba(1.0, 0.82, 0.52, 0.13, 1.0)
        cr.set_source(body)
        cr.fill_preserve()
        cr.set_source_rgba(0.58, 0.34, 0.09, 0.9)
        cr.set_line_width(max(1.2, r * 0.15))
        cr.stroke()
        # chocolate dots
        cr.set_source_rgba(0.43, 0.23, 0.10, 0.85)
        for dx, dy, rad in ((-0.28, -0.05, 0.09), (0.22, 0.16, 0.08),
                            (0.05, -0.34, 0.07)):
            cr.arc(dx * r, dy * r, rad * r, 0, 2 * math.pi)
            cr.fill()
        self._draw_heart(cr, r)
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.arc(-r * 0.38, -r * 0.58, max(1.0, r * 0.12), 0, 2 * math.pi)
        cr.fill()
        cr.restore()

    @staticmethod
    def _draw_heart(cr, r: float) -> None:
        cr.set_source_rgba(1.0, 0.93, 0.80, 0.9)
        s = r * 0.34
        cr.move_to(0, 0.33 * s)
        cr.curve_to(-0.1 * s, 0.22 * s, -1.0 * s, -0.1 * s, -0.5 * s, -0.55 * s)
        cr.curve_to(-0.25 * s, -0.75 * s, 0, -0.5 * s, 0, -0.32 * s)
        cr.curve_to(0, -0.5 * s, 0.25 * s, -0.75 * s, 0.5 * s, -0.55 * s)
        cr.curve_to(1.0 * s, -0.1 * s, 0.1 * s, 0.22 * s, 0, 0.33 * s)
        cr.fill()


class BubbleRenderer:
    """An iridescent soap bubble used as the play toy."""

    def __init__(self, tile: int = TOY_TILE):
        self.tile = tile
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, tile, tile)
        self.cr = cairo.Context(self.surface)
        self.cr.set_antialias(cairo.ANTIALIAS_GOOD)

    def render(self, drop) -> cairo.ImageSurface:
        cr = self.cr
        cr.save()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_OVER)
        c = self.tile / 2.0
        bob = math.sin(drop.age * 3.0) * 2.0
        r = max(6.0, drop.draw_radius * 2.2)
        cr.save()
        cr.translate(c, c + bob)
        self._draw_halo(cr, r)
        self._draw_body(cr, r)
        self._draw_glints(cr, r, drop)
        cr.restore()
        self.surface.flush()
        return self.surface

    @staticmethod
    def _draw_halo(cr, r: float) -> None:
        halo = cairo.RadialGradient(0, 0, r * 0.55, 0, 0, r * 1.45)
        halo.add_color_stop_rgba(0.0, 0.55, 0.85, 1.0, 0.16)
        halo.add_color_stop_rgba(1.0, 0.55, 0.85, 1.0, 0.0)
        cr.set_source(halo)
        cr.arc(0, 0, r * 1.45, 0, 2 * math.pi)
        cr.fill()

    @staticmethod
    def _draw_body(cr, r: float) -> None:
        body = cairo.RadialGradient(-r * 0.3, -r * 0.35, r * 0.05, 0, 0, r * 1.05)
        body.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.50)
        body.add_color_stop_rgba(0.35, 0.78, 0.94, 1.0, 0.20)
        body.add_color_stop_rgba(0.72, 1.0, 0.83, 0.94, 0.18)
        body.add_color_stop_rgba(0.94, 0.72, 0.92, 1.0, 0.42)
        body.add_color_stop_rgba(1.0, 0.82, 0.97, 1.0, 0.15)
        cr.set_source(body)
        cr.arc(0, 0, r, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.80)
        cr.set_line_width(max(1.2, r * 0.09))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.arc(0, 0, r * 0.94, -2.65, -1.35)
        cr.stroke()
        cr.set_source_rgba(0.86, 0.97, 1.0, 0.55)
        cr.set_line_width(max(0.8, r * 0.05))
        cr.arc(0, 0, r * 0.92, 0.35, 1.1)
        cr.stroke()

    @staticmethod
    def _draw_glints(cr, r: float, drop) -> None:
        cr.set_source_rgba(1, 1, 1, 0.85)
        cr.arc(-r * 0.34, -r * 0.40, r * 0.16, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.arc(-r * 0.10, -r * 0.58, r * 0.06, 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(1.0, 0.97, 0.72, 0.9)
        cr.save()
        cr.translate(r * 0.55, -r * 0.55)
        cr.rotate(drop.age * 0.8)
        cr.move_to(0, -r * 0.20)
        cr.curve_to(r * 0.04, -r * 0.04, r * 0.04, -r * 0.04, r * 0.20, 0)
        cr.curve_to(r * 0.04, r * 0.04, r * 0.04, r * 0.04, 0, r * 0.20)
        cr.curve_to(-r * 0.04, r * 0.04, -r * 0.04, r * 0.04, -r * 0.20, 0)
        cr.curve_to(-r * 0.04, -r * 0.04, -r * 0.04, -r * 0.04, 0, -r * 0.20)
        cr.fill()
        cr.restore()
