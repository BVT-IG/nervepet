"""Tiny, cheap particle effects that make a pet feel alive.

Effects live in the pet's local frame (origin at its feet, +x right, -y up), so
they travel with the pet for free.  Everything is drawn with cairo primitives;
no images and no GPU.  The renderer is deliberately forgiving: a particle kind
it does not know is simply skipped.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import cairo


@dataclass
class Particle:
    kind: str
    x: float
    y: float
    vx: float
    vy: float
    life: float
    age: float = 0.0
    size: float = 8.0
    color: tuple[float, float, float] = (1.0, 0.55, 0.65)
    spin: float = 0.0
    angle: float = 0.0
    gravity: float = 0.0
    sway: float = 0.0
    seed: float = 0.0

    @property
    def t(self) -> float:
        return min(1.0, self.age / self.life) if self.life > 0 else 1.0

    @property
    def alpha(self) -> float:
        # quick fade-in, gentler fade-out
        t = self.t
        return max(0.0, min(1.0, (t / 0.12) if t < 0.12 else (1.0 - (t - 0.12) / 0.88)))


class ParticleField:
    """A small pool of particles; every spawning method is intentionally cheap."""

    def __init__(self) -> None:
        self.items: list[Particle] = []
        self.max_items = 140

    def clear(self) -> None:
        self.items.clear()

    def _add(self, p: Particle) -> None:
        if len(self.items) < self.max_items:
            self.items.append(p)

    # ------------------------------------------------------------ spawners

    def hearts(self, x: float = 0.0, y: float = -78.0, count: int = 3,
               spread: float = 26.0, size: float = 7.0,
               color: tuple[float, float, float] = (1.0, 0.38, 0.52)) -> None:
        for i in range(count):
            self._add(Particle(
                kind="heart",
                x=x + random.uniform(-spread, spread),
                y=y + random.uniform(-8, 8),
                vx=random.uniform(-10, 10),
                vy=random.uniform(-34, -20),
                life=random.uniform(0.9, 1.5),
                size=size * random.uniform(0.7, 1.2),
                color=color,
                spin=random.uniform(-0.4, 0.4),
                angle=random.uniform(-0.25, 0.25),
                sway=random.uniform(8, 20),
                seed=random.uniform(0, 6.28),
            ))

    def stars(self, x: float = 0.0, y: float = -80.0, count: int = 4,
              color: tuple[float, float, float] = (1.0, 0.83, 0.30)) -> None:
        for _ in range(count):
            self._add(Particle(
                kind="star",
                x=x + random.uniform(-30, 30),
                y=y + random.uniform(-14, 10),
                vx=random.uniform(-22, 22),
                vy=random.uniform(-40, -16),
                life=random.uniform(0.55, 0.95),
                size=random.uniform(4, 7),
                color=color,
                spin=random.uniform(-4, 4),
                gravity=30,
                sway=random.uniform(0, 10),
                seed=random.uniform(0, 6.28),
            ))

    def sparkles(self, x: float = 0.0, y: float = -70.0, count: int = 5,
                 color: tuple[float, float, float] = (1.0, 0.95, 0.62)) -> None:
        for _ in range(count):
            ang = random.uniform(0, 2 * math.pi)
            speed = random.uniform(18, 46)
            self._add(Particle(
                kind="sparkle",
                x=x + random.uniform(-12, 12),
                y=y + random.uniform(-12, 12),
                vx=math.cos(ang) * speed,
                vy=math.sin(ang) * speed * 0.7,
                life=random.uniform(0.4, 0.8),
                size=random.uniform(3, 6),
                color=color,
                spin=random.uniform(-3, 3),
                angle=random.uniform(0, 1.5),
                sway=0,
            ))

    def notes(self, x: float = 0.0, y: float = -82.0, count: int = 2,
              color: tuple[float, float, float] = (0.45, 0.62, 0.92)) -> None:
        for _ in range(count):
            self._add(Particle(
                kind="note",
                x=x + random.uniform(-30, 30),
                y=y + random.uniform(-10, 8),
                vx=random.uniform(-16, 16),
                vy=random.uniform(-30, -16),
                life=random.uniform(0.9, 1.4),
                size=random.uniform(6, 9),
                color=color,
                angle=random.uniform(-0.25, 0.25),
                spin=random.uniform(-0.3, 0.3),
                sway=random.uniform(6, 14),
                seed=random.uniform(0, 6.28),
            ))

    def crumbs(self, x: float = 0.0, y: float = -62.0, count: int = 2) -> None:
        for _ in range(count):
            self._add(Particle(
                kind="crumb",
                x=x + random.uniform(-16, 16),
                y=y + random.uniform(-6, 4),
                vx=random.uniform(-12, 12),
                vy=random.uniform(-18, -6),
                life=random.uniform(0.5, 0.9),
                size=random.uniform(1.5, 3.0),
                color=(0.72, 0.47, 0.22),
                gravity=170,
                spin=random.uniform(-2, 2),
            ))

    def zzz(self, x: float = 26.0, y: float = -92.0) -> None:
        self._add(Particle(
            kind="zzz",
            x=x, y=y, vx=random.uniform(4, 9), vy=random.uniform(-12, -8),
            life=1.8, size=random.uniform(10, 15),
            color=(0.62, 0.72, 0.96), sway=4, seed=random.uniform(0, 6.28),
        ))

    def exclaim(self, x: float = 28.0, y: float = -96.0) -> None:
        self._add(Particle(
            kind="exclaim",
            x=x, y=y, vx=0, vy=-4, life=0.75, size=20,
            color=(0.98, 0.32, 0.28), gravity=40,
        ))

    def sweat(self, x: float = 26.0, y: float = -78.0) -> None:
        self._add(Particle(
            kind="drop",
            x=x, y=y, vx=random.uniform(4, 12), vy=random.uniform(-4, 4),
            life=0.8, size=6, color=(0.55, 0.78, 1.0), gravity=110,
            sway=3,
        ))

    def puff(self, x: float = 0.0, y: float = -14.0, count: int = 4) -> None:
        for _ in range(count):
            ang = random.uniform(0, 2 * math.pi)
            self._add(Particle(
                kind="puff",
                x=x + random.uniform(-16, 16),
                y=y + random.uniform(-4, 4),
                vx=math.cos(ang) * random.uniform(10, 30),
                vy=math.sin(ang) * random.uniform(4, 14) - 6,
                life=random.uniform(0.35, 0.6),
                size=random.uniform(5, 10),
                color=(0.96, 0.94, 0.90),
            ))

    def ring(self, x: float = 0.0, y: float = -72.0) -> None:
        self._add(Particle(
            kind="ring", x=x, y=y, vx=0, vy=0, life=0.45,
            size=8, color=(0.62, 0.88, 1.0), sway=0,
        ))

    # -------------------------------------------------------------- update

    def update(self, dt: float) -> None:
        items = self.items
        if not items:
            return
        # Stable in-place compaction keeps ordering and particle identities,
        # without allocating a replacement list on every render frame.
        decay = math.exp(-0.35 * dt)
        write = 0
        for read, particle in enumerate(items):
            particle.age += dt
            if particle.age >= particle.life:
                continue
            particle.vy += particle.gravity * dt
            particle.vx *= decay
            sway = particle.sway
            particle.x += particle.vx * dt + (
                math.sin(particle.age * 4.5 + particle.seed) * sway * dt
                if sway else 0.0
            )
            particle.y += particle.vy * dt
            particle.angle += particle.spin * dt
            if write != read:
                items[write] = particle
            write += 1
        del items[write:]

    # ---------------------------------------------------------------- draw

    def draw(self, cr: cairo.Context) -> None:
        for p in self.items:
            if p.alpha > 0.01:
                self._draw_one(cr, p)

    def _draw_one(self, cr: cairo.Context, p) -> None:
        a = p.alpha
        cr.save()
        cr.translate(p.x, p.y)
        cr.rotate(p.angle)
        size = p.size
        kind = p.kind
        if kind == "heart":
            self._heart(cr, size, p.color, a)
        elif kind == "star":
            self._star(cr, size, p.color, a)
        elif kind == "sparkle":
            self._sparkle(cr, size, p.color, a)
        elif kind == "note":
            self._note(cr, size, p.color, a)
        elif kind == "drop":
            self._drop(cr, size, p.color, a)
        elif kind in ("crumb", "puff", "ring"):
            self._draw_shape(cr, p, kind, a, size)
        elif kind in ("zzz", "exclaim"):
            self._draw_text(cr, p, kind, a, size)
        cr.restore()

    def _draw_shape(self, cr, p, kind: str, a: float, size: float) -> None:
        if kind == "crumb":
            cr.set_source_rgba(*p.color, a)
            cr.arc(0, 0, size, 0, 2 * math.pi)
            cr.fill()
            cr.set_source_rgba(1, 1, 1, a * 0.35)
            cr.arc(-size * 0.3, -size * 0.3, size * 0.35, 0, 2 * math.pi)
            cr.fill()
        elif kind == "puff":
            g = cairo.RadialGradient(0, 0, 0, 0, 0, size)
            g.add_color_stop_rgba(0.0, *p.color, a * 0.6)
            g.add_color_stop_rgba(1.0, *p.color, 0.0)
            cr.set_source(g)
            cr.arc(0, 0, size, 0, 2 * math.pi)
            cr.fill()
        else:
            cr.set_source_rgba(*p.color, a * 0.85)
            cr.set_line_width(1.8)
            cr.arc(0, 0, size + p.t * 16, 0, 2 * math.pi)
            cr.stroke()

    def _draw_text(self, cr, p, kind: str, a: float, size: float) -> None:
        cr.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL,
                            cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size)
        if kind == "zzz":
            cr.set_source_rgba(*p.color, a * 0.9)
            cr.move_to(-size * 0.3, 0)
            cr.show_text("z")
            return
        cr.set_source_rgba(*p.color, a)
        xb = cr.text_extents("!")
        cr.move_to(-xb.width / 2, 0)
        cr.show_text("!")

    @staticmethod
    def _heart(cr, s, color, a):
        cr.scale(s, s)
        cr.move_to(0, 0.42)
        cr.curve_to(-0.10, 0.30, -1.05, -0.15, -0.55, -0.62)
        cr.curve_to(-0.28, -0.88, 0.0, -0.62, 0.0, -0.40)
        cr.curve_to(0.0, -0.62, 0.28, -0.88, 0.55, -0.62)
        cr.curve_to(1.05, -0.15, 0.10, 0.30, 0, 0.42)
        cr.set_source_rgba(*color, a)
        cr.fill_preserve()
        cr.set_source_rgba(1, 0.85, 0.90, a * 0.55)
        cr.set_line_width(0.07)
        cr.stroke()

    @staticmethod
    def _star(cr, s, color, a):
        cr.set_source_rgba(*color, a)
        cr.move_to(0, -s)
        for i in range(1, 10):
            r = s if i % 2 == 0 else s * 0.45
            ang = -math.pi / 2 + i * math.pi / 5
            cr.line_to(math.cos(ang) * r, math.sin(ang) * r)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(1, 1, 1, a * 0.60)
        cr.set_line_width(s * 0.10)
        cr.stroke()

    @staticmethod
    def _sparkle(cr, s, color, a):
        cr.set_source_rgba(*color, a)
        cr.move_to(0, -s)
        cr.curve_to(s * 0.10, -s * 0.18, s * 0.18, -s * 0.10, s, 0)
        cr.curve_to(s * 0.18, s * 0.10, s * 0.10, s * 0.18, 0, s)
        cr.curve_to(-s * 0.10, s * 0.18, -s * 0.18, s * 0.10, -s, 0)
        cr.curve_to(-s * 0.18, -s * 0.10, -s * 0.10, -s * 0.18, 0, -s)
        cr.close_path()
        cr.fill()

    @staticmethod
    def _note(cr, s, color, a):
        cr.set_source_rgba(*color, a)
        cr.save()
        cr.rotate(-0.2)
        cr.translate(-s * 0.18, s * 0.30)
        cr.scale(1.0, 0.72)
        cr.arc(0, 0, s * 0.32, 0, 2 * math.pi)
        cr.fill()
        cr.restore()
        cr.set_line_width(max(1.4, s * 0.16))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(s * 0.08, s * 0.28)
        cr.line_to(s * 0.08, -s * 0.72)
        cr.stroke()
        cr.move_to(s * 0.08, -s * 0.72)
        cr.curve_to(s * 0.52, -s * 0.52, s * 0.62, -s * 0.22, s * 0.44, -s * 0.06)
        cr.stroke()

    @staticmethod
    def _drop(cr, s, color, a):
        cr.set_source_rgba(*color, a)
        cr.move_to(0, -s)
        cr.curve_to(s * 0.65, -s * 0.1, s * 0.75, s * 0.75, 0, s * 0.75)
        cr.curve_to(-s * 0.75, s * 0.75, -s * 0.65, -s * 0.1, 0, -s)
        cr.close_path()
        cr.fill()
        cr.set_source_rgba(1, 1, 1, a * 0.55)
        cr.arc(-s * 0.2, s * 0.15, s * 0.2, 0, 2 * math.pi)
        cr.fill()
