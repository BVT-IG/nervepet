"""Original procedural artwork for the neural pets.

Everything is cairo vector art: no bitmaps, no textures, no copied character
assets.  The three headliners are drawn from primitives in a chibi side view
and animated from the *same* body state the FlyWire connectome drives:

* ``state``     — walking / grooming / feeding / sleeping / flying
* ``gait_phase`` — limb swing
* ``alt``       — lift during escape flights
* ``heading``   — facing direction (horizontal flip)
* ``satiety``   — eaten enough to look content

The renderer only reads those fields; it never invents behaviour.  Facial
expressions, blush, sparkles and speech bubbles come from the optional
``PetSoul`` companionship layer.
"""

from __future__ import annotations

import math

import cairo

from ..body.fly import State
from ..pet.skins import ANIMAL_DNA, DEFAULT_SKIN, Skin, get_skin
from .fly_renderer import FlyRenderer
from .text import text_image

# Tile geometry.  The pet's feet are at (ANCHOR_X, ANCHOR_Y) in tile space;
# the large empty area above the head is reserved for speech bubbles and
# particles, and the input shape only covers the pet itself.
TILE = 300
ANCHOR_X = 150.0
ANCHOR_Y = 228.0
# The pet's body and clickable ellipse are drawn at 70% of the original
# size; the 300x300 tile still leaves room for bubbles and particles.
PET_SCALE = 0.70
BUBBLE_TAIL_Y = 118.0  # keep the speech tail just above the smaller pet

# Cohesive quadruped specs.  One continuous head/body silhouette is drawn per
# animal; ears, tails, legs and markings are layered around it.
OUTLINE = (0.27, 0.19, 0.14)


# --------------------------------------------------------------------------
# small drawing helpers
# --------------------------------------------------------------------------

def _rgba(color, alpha=1.0):
    return (float(color[0]), float(color[1]), float(color[2]), float(alpha))


def _mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _shade(color, f):
    return tuple(max(0.0, min(1.0, c * f)) for c in color)


def _round_rect(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _ellipse(cr, cx, cy, rx, ry, rot=0.0):
    if rx <= 0 or ry <= 0:
        return
    cr.save()
    cr.translate(cx, cy)
    if rot:
        cr.rotate(rot)
    cr.scale(max(rx, 0.01), max(ry, 0.01))
    cr.arc(0.0, 0.0, 1.0, 0, 2 * math.pi)
    cr.restore()


def _fill_ellipse(cr, cx, cy, rx, ry, fill, stroke=None, lw=2.0, rot=0.0, alpha=1.0):
    _ellipse(cr, cx, cy, rx, ry, rot)
    if isinstance(fill, cairo.Pattern):
        cr.set_source(fill)
    else:
        cr.set_source_rgba(*_rgba(fill, alpha))
    if stroke is not None:
        cr.fill_preserve()
        cr.set_source_rgba(*_rgba(stroke, 0.92))
        cr.set_line_width(lw)
        cr.stroke()
    else:
        cr.fill()


def _body_grad(cx, cy, rx, ry, base, light=None):
    light = light or _mix(base, (1, 1, 1), 0.42)
    dark = _shade(base, 0.78)
    g = cairo.RadialGradient(cx - rx * 0.34, cy - ry * 0.42, 2,
                             cx, cy, max(rx, ry) * 1.18)
    g.add_color_stop_rgba(0.0, *light, 1.0)
    g.add_color_stop_rgba(0.58, *base, 1.0)
    g.add_color_stop_rgba(1.0, *dark, 1.0)
    return g


def _blush(cr, cx, cy, rx, ry, color=(1.0, 0.50, 0.55), alpha=0.32):
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, max(rx, ry))
    g.add_color_stop_rgba(0.0, *color, alpha)
    g.add_color_stop_rgba(0.65, *color, alpha * 0.55)
    g.add_color_stop_rgba(1.0, *color, 0.0)
    cr.save()
    cr.translate(cx, cy)
    cr.scale(rx / max(rx, ry), ry / max(rx, ry))
    cr.set_source(g)
    cr.arc(0, 0, max(rx, ry), 0, 2 * math.pi)
    cr.fill()
    cr.restore()


def _closed_eye(cr, x, y, w, color, lw=2.6, happy=False):
    cr.set_source_rgba(*_rgba(color, 0.94))
    cr.set_line_width(lw)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(x - w, y)
    if happy:
        cr.curve_to(x - w * 0.35, y - w * 0.9, x + w * 0.35, y - w * 0.9, x + w, y)
    else:
        cr.curve_to(x - w * 0.35, y + w * 0.55, x + w * 0.35, y + w * 0.55, x + w, y)
    cr.stroke()


def _big_eye(cr, x, y, rx, ry, pose, iris=(0.53, 0.34, 0.16),
             outline=(0.20, 0.14, 0.11), lid_color=None):
    """White-sclera cartoon eye with a warm iris and two highlights."""
    if pose.sleeping or pose.eye_mode == "closed":
        _closed_eye(cr, x, y, rx * 1.05, outline, 2.6)
        return
    if pose.eye_mode == "happy":
        _closed_eye(cr, x, y, rx * 1.05, outline, 2.9, happy=True)
        return
    w = rx * (1.12 if pose.eye_mode == "wide" else 1.0)
    h = ry * (1.18 if pose.eye_mode == "wide" else 1.0)
    h *= max(0.12, 1.0 - 0.9 * pose.blink)
    _fill_ellipse(cr, x, y, w + 1.2, h + 1.2, (1.0, 0.985, 0.95),
                  stroke=outline, lw=1.8)
    k = 0.78 if pose.eye_mode != "wide" else 0.62
    _fill_ellipse(cr, x + w * 0.08, y + h * 0.04, w * k, h * k, iris)
    _fill_ellipse(cr, x + w * 0.10, y + h * 0.06, w * k * 0.56, h * k * 0.62,
                  (0.13, 0.09, 0.07))
    if pose.blink < 0.5:
        cr.set_source_rgba(1, 1, 1, 0.95)
        cr.arc(x - w * 0.25, y - h * 0.33, max(1.0, w * 0.28), 0, 2 * math.pi)
        cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.55)
        cr.arc(x + w * 0.30, y + h * 0.30, max(0.7, w * 0.13), 0, 2 * math.pi)
        cr.fill()
    if pose.eye_mode == "sad":
        lid = lid_color or (0.97, 0.95, 0.90)
        cr.save()
        _ellipse(cr, x, y, w + 1.5, h + 1.5)
        cr.clip()
        cr.set_source_rgba(*_rgba(lid, 1.0))
        cr.rectangle(x - w * 2, y - h * 2, w * 4, h * 1.28)
        cr.fill()
        cr.restore()


def _smile(cr, x, y, w, depth, color=OUTLINE, lw=2.2, open_mouth=0.0):
    if open_mouth > 0.08:
        _fill_ellipse(cr, x, y + depth * 0.15, w * 0.55, depth * (0.55 + open_mouth * 0.6),
                      (0.35, 0.13, 0.12), stroke=color, lw=1.8)
        _fill_ellipse(cr, x, y + depth * (0.45 + open_mouth * 0.35),
                      w * 0.30, depth * 0.30, (0.94, 0.52, 0.55))
        return
    cr.set_source_rgba(*_rgba(color, 0.9))
    cr.set_line_width(lw)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(x - w, y)
    cr.curve_to(x - w * 0.35, y + depth, x + w * 0.35, y + depth, x + w, y)
    cr.stroke()


def _paw(cr, cx, cy, rx, ry, color, pad=None, rot=0.0, stripe=False):
    _fill_ellipse(cr, cx, cy, rx, ry, color, stroke=_shade(color, 0.7), lw=1.8, rot=rot)
    if pad is not None:
        _fill_ellipse(cr, cx, cy + ry * 0.28, rx * 0.46, ry * 0.40, pad, rot=rot)
        for dx in (-0.48, 0.0, 0.48):
            _fill_ellipse(cr, cx + dx * rx, cy - ry * 0.18, rx * 0.18, ry * 0.22, pad, rot=rot)
    if stripe:
        cr.set_source_rgba(*_rgba(_shade(color, 0.6), 0.6))
        cr.set_line_width(1.5)
        for i in (-0.35, 0.0, 0.35):
            cr.move_to(cx + i * rx, cy - ry * 0.6)
            cr.line_to(cx + i * rx, cy + ry * 0.1)
        cr.stroke()


# --------------------------------------------------------------------------
# pose
# --------------------------------------------------------------------------

class Pose:
    """A cheap snapshot of fly state + soul expression used by the artwork."""

    def __init__(self, fly, soul=None, neural: dict | None = None):
        self.t = float(getattr(fly, "time", 0.0))
        self.state = getattr(fly, "state", State.IDLE)
        self.phase = float(getattr(fly, "gait_phase", 0.0))
        self.speed = float(getattr(fly, "speed", 0.0))
        self.alt = float(getattr(fly, "alt", 0.0))
        self.satiety = float(getattr(fly, "satiety", 0.0))
        self.heading = float(getattr(fly, "heading", 0.0))
        self.walking = self.state is State.WALKING and abs(self.speed) > 2.0
        self.flying = self.state is State.FLYING
        self.sleeping = self.state is State.SLEEPING
        self.grooming = self.state is State.GROOMING
        self.feeding = self.state is State.FEEDING
        self.happy = bool(soul is not None and (soul.happy > 0.55 or soul.petted > 0.12))
        self.petted = bool(soul is not None and soul.petted > 0.12)
        self.startled = bool(soul is not None and soul.startled > 0.05)
        self.sad = bool(soul is not None and soul.mood < 0.32)
        self.carried = bool(soul is not None and soul.carried)
        self.pounce = float(soul.pounce) if soul is not None else 0.0
        self.drop = float(soul.drop) if soul is not None else 0.0
        self.typing = float(soul.typing) if soul is not None else 0.0
        self.mood = float(soul.mood) if soul is not None else 0.65
        # ``neural`` is accepted for API compatibility but deliberately has no
        # continuous visual effect: no aura, no body shake.  Only the transient
        # giant-fibre electric ring below reads soul.startled.
        self.startle = float(soul.startled) if soul is not None else 0.0
        self.blink = self._blink(soul)
        self.eye_mode = self._eye_mode()
        life = getattr(soul, "life", None) if soul is not None else None
        traits = getattr(life, "personality", {}) if life is not None else {}
        emotions = getattr(life, "emotions", {}) if life is not None else {}
        self.curiosity_trait = max(0.0, min(1.0, float(traits.get("curiosity", 0.5))))
        self.playfulness_trait = max(0.0, min(1.0, float(traits.get("playfulness", 0.5))))
        self.caution_trait = max(0.0, min(1.0, float(traits.get("caution", 0.5))))
        self.stress = max(0.0, min(1.0, float(emotions.get("stress", 0.0))))
        self.breath = math.sin(self.t * (1.45 if self.sleeping else 2.1))
        self.step = math.sin(self.phase * 2 * math.pi)
        self.bounce = self._bounce()
        self.lift = self._lift()
        self.tilt = self._tilt()
        # Idle body language is a visual expression of the learned individual,
        # not a scripted action and never a replacement for neural movement.
        if not (self.walking or self.flying or self.grooming or self.feeding
                or self.carried or self.startled):
            self.tilt += math.sin(self.t * 0.82) * (self.curiosity_trait - 0.5) * 0.065
            self.tilt += (self.caution_trait - 0.5) * 0.018
            self.tilt += (self.stress - 0.25) * 0.012
            self.bounce -= abs(math.sin(self.t * 2.35)) * max(
                0.0, self.playfulness_trait - 0.55
            ) * 0.9
        self.flip = math.cos(self.heading) < 0
        self.mouth_open = self._mouth_open()
        self.legs = [
            (float(getattr(leg, "angle", 0.0)),
             float(getattr(leg, "lift", 0.0)),
             float(getattr(leg, "knee", 0.75)))
            for leg in getattr(getattr(fly, "model", None), "legs", [])
        ]

    def _blink(self, soul):
        blink = 0.0 if soul is None else soul.blink(self.t)
        if self.sleeping or self.grooming:
            blink = 1.0
        if self.startled or self.happy:
            blink = 0.0
        if soul is None:
            c = (self.t * 0.9) % 4.0
            blink = min(1.0, c / 0.12) if c < 0.12 else 0.0
        return blink

    def _eye_mode(self) -> str:
        if self.sleeping:
            return "closed"
        if self.startled:
            return "wide"
        if self.happy or self.grooming:
            return "happy"
        if self.sad:
            return "sad"
        return "open"

    def _bounce(self) -> float:
        bounce = -abs(math.sin(self.phase * 2 * math.pi)) * 2.2 if self.walking else 0.0
        if self.happy:
            bounce -= abs(math.sin(self.t * 6.5)) * 2.4
        if self.pounce > 0:
            prog = 1.0 - self.pounce / 0.7
            bounce -= math.sin(max(0.0, min(1.0, prog)) * math.pi) * 15.0
        return bounce

    def _lift(self) -> float:
        return -self.alt * 26.0 - (5.0 if self.startled else 0.0)

    def _tilt(self) -> float:
        tilt = math.sin(self.phase * 2 * math.pi) * 0.022 if self.walking else 0.0
        if self.flying:
            tilt += math.sin(self.t * 7.0) * 0.07
        if self.carried:
            tilt += math.sin(self.t * 6.0) * 0.12
        return tilt

    def _mouth_open(self) -> float:
        if self.feeding:
            return 0.55 + 0.35 * math.sin(self.t * 9.0)
        if self.startled:
            return 0.7
        if self.happy:
            return 0.25
        return 0.0


# --------------------------------------------------------------------------
# renderer
# --------------------------------------------------------------------------

class PetRenderer:
    def __init__(self, skin: str | Skin = DEFAULT_SKIN, size: int = TILE):
        self.skin = skin if isinstance(skin, Skin) else get_skin(skin)
        self.size = size
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        self.cr = cairo.Context(self.surface)
        self.cr.set_antialias(cairo.ANTIALIAS_GOOD)
        self._fly_cache: FlyRenderer | None = None

    # ------------------------------------------------------------- public

    def input_ellipse(self) -> tuple[float, float, float, float]:
        """Clickable ellipse in tile pixels: (cx, cy, rx, ry)."""
        cy = ANCHOR_Y - 66.0
        base = self.skin.base or self.skin.key
        if base == "fly":
            cx, cy, rx, ry = ANCHOR_X, ANCHOR_Y - 60.0, 54.0, 50.0
        elif base == "capybara":
            cx, cy, rx, ry = ANCHOR_X, cy - 4.0, 66.0, 72.0
        elif base == "yier":
            cx, cy, rx, ry = ANCHOR_X, cy - 4.0, 64.0, 72.0
        elif base == "bee":
            cx, cy, rx, ry = ANCHOR_X, ANCHOR_Y - 78.0, 62.0, 54.0
        elif base == "mouse":
            cx, cy, rx, ry = ANCHOR_X, ANCHOR_Y - 72.0, 66.0, 74.0
        elif base == "cat":
            cx, cy, rx, ry = ANCHOR_X, ANCHOR_Y - 76.0, 68.0, 80.0
        elif base == "dog":
            cx, cy, rx, ry = ANCHOR_X, ANCHOR_Y - 78.0, 72.0, 82.0
        else:
            cx, cy, rx, ry = ANCHOR_X, cy - 6.0, 68.0, 76.0
        return (
            ANCHOR_X + (cx - ANCHOR_X) * PET_SCALE,
            ANCHOR_Y + (cy - ANCHOR_Y) * PET_SCALE,
            rx * PET_SCALE,
            ry * PET_SCALE,
        )

    def render(self, fly, soul=None, neural: dict | None = None) -> cairo.ImageSurface:
        cr = self.cr
        self._clear(cr)
        # Scale the pet body (and its shadow/effects) around the foot anchor.
        # Bubbles stay unscaled so their text remains readable.
        cr.save()
        cr.translate(ANCHOR_X, ANCHOR_Y)
        cr.scale(PET_SCALE, PET_SCALE)
        cr.translate(-ANCHOR_X, -ANCHOR_Y)
        pose = Pose(fly, soul, neural)
        self._draw_shadow(cr, pose)
        if pose.startle > 0.05:
            self._draw_electric_ring(cr, pose)
        self._body_transform(cr, pose)
        self._draw_pet(cr, fly, pose)
        cr.restore()
        # particles live in the anchor frame (unflipped) so hearts read correctly
        if soul is not None and soul.particles.items:
            cr.save()
            cr.translate(ANCHOR_X, ANCHOR_Y + pose.lift * 0.55)
            soul.particles.draw(cr)
            cr.restore()
        cr.restore()
        if soul is not None and soul.bubble_text and soul.bubble_t > 0:
            self._draw_bubble(cr, soul, pose)
        self.surface.flush()
        return self.surface

    @staticmethod
    def _clear(cr) -> None:
        cr.save()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_OVER)

    @staticmethod
    def _body_transform(cr, pose) -> None:
        cr.save()
        cr.translate(ANCHOR_X, ANCHOR_Y)
        cr.translate(0, pose.lift)
        if pose.flip:
            cr.scale(-1.0, 1.0)
        cr.translate(0, pose.bounce)
        scale = 1.0 + 0.12 * pose.alt
        if pose.sleeping:
            cr.translate(0, 5)
            cr.scale(1.04 - pose.breath * 0.003, 0.93 + pose.breath * 0.009)
        elif pose.drop > 0:
            k = min(1.0, pose.drop / 0.5)
            cr.scale(1.0 + 0.06 * k, 1.0 - 0.09 * k)
        elif pose.carried:
            cr.scale(0.97, 1.04 + pose.breath * 0.002)
        else:
            # Sub-pixel-scale breathing keeps the idle creature from looking frozen.
            cr.scale(scale * (1.0 - pose.breath * 0.0015),
                     scale * (1.0 + pose.breath * 0.0025))
        if pose.tilt:
            cr.rotate(pose.tilt)

    def _draw_pet(self, cr, fly, pose) -> None:
        base = self.skin.base or self.skin.key
        if self.skin.builtin and base in ANIMAL_DNA:
            self._draw_quadruped(cr, pose, self.skin)
        elif self.skin.dna and int(self.skin.dna.get("version") or 1) >= 2:
            self._draw_parts(cr, pose)
        else:
            self._draw_fly_skin(cr, fly, pose)

    # -------------------------------------------------- giant-fibre flash

    def _draw_electric_ring(self, cr, pose):
        """A brief electric crown, only while the giant fibre is firing.

        This is intentionally transient: it lasts as long as soul.startled,
        about 0.4 s after a real GF spike.  There is no persistent aura.
        """
        a = min(1.0, pose.startle * 2.2)
        if a <= 0.02:
            return
        cx = ANCHOR_X
        cy = ANCHOR_Y - (60.0 if self.skin.key == "fly" else 76.0)
        electric = (0.66, 0.91, 1.0)
        cr.save()
        cr.translate(cx, cy)
        cr.set_source_rgba(*_rgba(electric, 0.58 * a))
        cr.set_line_width(2.2)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for k in range(2):
            rr = 78.0 + 7.0 * k
            cr.arc(0, 0, rr, -2.5 + k * 0.6 + pose.t * 0.5,
                   0.2 + k * 0.7 + pose.t * 0.5)
            cr.stroke()
        for k in range(6):
            ang = k * math.pi / 3.0 + pose.t * 0.9
            r0, r1, r2 = 68.0, 90.0, 78.0
            cr.move_to(math.cos(ang) * r0, math.sin(ang) * r0)
            cr.line_to(math.cos(ang + 0.08) * r1, math.sin(ang + 0.08) * r1)
            cr.line_to(math.cos(ang - 0.06) * r2, math.sin(ang - 0.06) * r2)
            cr.stroke()
        cr.restore()

    # ------------------------------------------------------------- shadow

    def _draw_shadow(self, cr, pose):
        alpha = 0.26 * max(0.0, 1.0 - 0.55 * pose.alt)
        if pose.carried:
            alpha *= 0.35
        if alpha <= 0.01:
            return
        cy = ANCHOR_Y - 2
        cr.save()
        cr.translate(ANCHOR_X - 8 * pose.alt, cy)
        cr.scale(1.0, 0.32)
        g = cairo.RadialGradient(0, 0, 4, 0, 0, 64)
        g.add_color_stop_rgba(0.0, 0.12, 0.09, 0.07, alpha)
        g.add_color_stop_rgba(0.6, 0.12, 0.09, 0.07, alpha * 0.55)
        g.add_color_stop_rgba(1.0, 0.12, 0.09, 0.07, 0.0)
        cr.set_source(g)
        cr.arc(0, 0, 64, 0, 2 * math.pi)
        cr.fill()
        cr.restore()

    # ------------------------------------------------------------- bubble

    def _draw_bubble(self, cr, soul, pose):
        text = soul.bubble_text
        if not text:
            return
        img = text_image(text, size=14, color=(72, 53, 44), max_width=212)
        pad_x, pad_y = 13, 10
        bw = max(62.0, img.width + pad_x * 2)
        bh = img.height + pad_y * 2
        bx = (self.size - bw) / 2.0
        # Put the tail just above the pet's head, however tall the bubble is.
        by = max(8.0, BUBBLE_TAIL_Y - bh - 12.0)
        age = max(0.0, soul.bubble_max - soul.bubble_t)
        appear = min(1.0, age / 0.16)
        alpha = min(1.0, soul.bubble_t / 0.32)
        accent = self.skin.accent
        cr.save()
        cr.translate(self.size / 2.0, by + bh)
        cr.scale(0.94 + 0.06 * appear, 0.94 + 0.06 * appear)
        cr.translate(-self.size / 2.0, -(by + bh))
        cr.push_group()
        self._bubble_shape(cr, bx, by, bw, bh, accent)
        self._bubble_text(cr, img, by, bh, alpha)
        cr.pop_group_to_source()
        cr.paint_with_alpha(alpha)
        cr.restore()

    def _bubble_shape(self, cr, bx: float, by: float, bw: float, bh: float,
                      accent) -> None:
        _round_rect(cr, bx, by, bw, bh, 15)
        cr.set_source_rgba(1.0, 0.985, 0.955, 0.975)
        cr.fill()
        cr.move_to(self.size / 2.0 - 9, by + bh - 1)
        cr.line_to(self.size / 2.0 + 1, by + bh + 12)
        cr.line_to(self.size / 2.0 + 9, by + bh - 1)
        cr.close_path()
        cr.set_source_rgba(1.0, 0.985, 0.955, 0.975)
        cr.fill()
        _round_rect(cr, bx, by, bw, bh, 15)
        cr.set_source_rgba(*_rgba(accent, 0.58))
        cr.set_line_width(1.6)
        cr.stroke()
        cr.move_to(self.size / 2.0 - 9, by + bh)
        cr.line_to(self.size / 2.0 + 1, by + bh + 12)
        cr.line_to(self.size / 2.0 + 9, by + bh)
        cr.stroke()
        # tiny accent dot, a quiet signature of the current skin
        cr.set_source_rgba(*_rgba(accent, 0.85))
        cr.arc(bx + 12, by + 12, 2.0, 0, 2 * math.pi)
        cr.fill()
        # shadow beneath
        cr.save()
        cr.set_operator(cairo.OPERATOR_DEST_OVER)
        cr.translate(0, 2.0)
        _round_rect(cr, bx, by, bw, bh, 15)
        cr.set_source_rgba(0, 0, 0, 0.16)
        cr.fill()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_OVER)

    def _bubble_text(self, cr, img, by: float, bh: float, alpha: float) -> None:
        cr.set_source_surface(img.surface,
                              self.size / 2.0 - img.width / 2.0,
                              by + (bh - img.height) / 2.0)
        cr.paint_with_alpha(alpha)

    # ----------------------------------------------------------- fly skin

    def _draw_fly_skin(self, cr, fly, pose):
        """Wrap the original analytic fly renderer for the easter-egg skin."""
        if self._fly_cache is None or self._fly_cache.size != self.size:
            self._fly_cache = FlyRenderer(self.size, zoom=2.1)
        # The fly renderer draws around the tile centre; shift it so its body
        # sits where the pets' bodies sit relative to the feet anchor.
        surf = self._fly_cache.render(fly)
        # render() above already cleared our surface; clear again to be safe
        cr.save()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_OVER)
        # fly surface is in tile coordinates; draw it offset upward a little
        cr.save()
        cr.translate(0, pose.lift)
        if pose.flip:
            cr.scale(-1, 1)
        # FlyRenderer's own shadow is included; just paint the bitmap.
        cr.set_source_surface(surf, -ANCHOR_X, -ANCHOR_Y + 0.0)
        cr.paint()
        cr.restore()

    # ----------------------------------------------- cohesive quadruped

    def _animal_path(self, cr):
        """One continuous head + neck + body silhouette (facing right)."""
        cr.new_path()
        cr.move_to(-58.0, -94.0)
        cr.curve_to(-80.0, -80.0, -80.0, -50.0, -56.0, -33.0)
        cr.curve_to(-36.0, -26.0, -8.0, -23.0, 20.0, -30.0)
        cr.curve_to(43.0, -36.0, 57.0, -54.0, 62.0, -70.0)
        cr.curve_to(73.0, -73.0, 86.0, -82.0, 88.0, -96.0)
        cr.curve_to(94.0, -115.0, 73.0, -130.0, 50.0, -130.0)
        cr.curve_to(33.0, -133.0, 16.0, -125.0, 6.0, -114.0)
        cr.curve_to(-8.0, -107.0, -24.0, -113.0, -40.0, -110.0)
        cr.curve_to(-49.0, -108.0, -55.0, -102.0, -58.0, -94.0)
        cr.close_path()

    def _draw_quadruped(self, cr, pose, skin):
        spec = skin.dna or ANIMAL_DNA[skin.base]
        cr.save()
        cr.scale(spec["scale"] * spec.get("body_width", 1.0),
                 spec["scale"] * spec.get("body_height", 1.0))
        self._animal_tail(cr, pose, spec)
        self._animal_ears(cr, pose, spec)
        self._animal_wings(cr, pose, spec)
        self._animal_legs(cr, pose, spec)
        self._animal_body(cr, pose, spec)
        self._animal_ears_front(cr, pose, spec)
        self._animal_face(cr, pose, spec)
        self._animal_extras(cr, pose, spec)
        if pose.typing:
            _typing_marks(cr)
        cr.restore()

    def _animal_wings(self, cr, pose, spec):
        """One pair of translucent fly wings behind the animal's back."""
        if not spec.get("wings", True):
            return
        wing = (0.88, 0.93, 1.0)
        edge = (0.42, 0.54, 0.66)
        if pose.sleeping:
            flap = -0.08
        else:
            flap = math.sin(pose.t * (36.0 if pose.flying else 12.0)) * (
                0.24 if pose.flying else 0.10
            )
        for ox, oy, rot, length, width in (
            (-29.0, -108.0, -2.32, 63.0, 20.0),
            (-9.0, -111.0, -0.88, 58.0, 19.0),
        ):
            cr.save()
            cr.translate(ox, oy)
            cr.rotate(rot + flap)
            cr.move_to(0.0, 0.0)
            cr.curve_to(length * 0.30, -width * 0.62,
                        length * 0.80, -width * 0.55,
                        length, -width * 0.05)
            cr.curve_to(length * 0.80, width * 0.62,
                        length * 0.25, width * 0.55, 0.0, 0.0)
            cr.close_path()
            cr.set_source_rgba(*_rgba(wing, 0.34))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(edge, 0.66))
            cr.set_line_width(1.2)
            cr.stroke()
            cr.set_source_rgba(*_rgba(edge, 0.42))
            cr.set_line_width(0.9)
            cr.move_to(0.0, 0.0)
            cr.curve_to(length * 0.30, -1.0, length * 0.75, -width * 0.15,
                        length * 0.95, 0.0)
            cr.stroke()
            for t in (0.35, 0.55, 0.75):
                cr.move_to(length * t, 0.0)
                cr.curve_to(length * t, -width * 0.15,
                            length * (t + 0.08), -width * 0.35,
                            length * (t + 0.18), -width * 0.42)
                cr.stroke()
            cr.restore()

    def _animal_legs(self, cr, pose, spec):
        legs = pose.legs if len(pose.legs) == 6 else []
        # far pair first, then near pair; body covers the hip attachments.
        for idx, x, far in ((1, 22.0, True), (5, -46.0, True),
                            (0, 39.0, False), (4, -30.0, False)):
            if legs:
                angle, lift = legs[idx][0], legs[idx][1]
            else:
                angle = pose.step * 0.35 if pose.walking else 0.0
                lift = (max(0.0, math.sin(pose.phase * 2 * math.pi
                                         + (0.0 if idx % 2 == 0 else math.pi))) * 0.35)
            if pose.carried:
                lift = 0.35 + math.sin(pose.t * 6 + idx) * 0.18
            if pose.sleeping:
                lift = 0.0
            color = spec["leg_color"] if not far else _shade(spec["leg_color"], 0.84)
            hip = (x, -36.0)
            knee = (x + angle * 10.0, -19.0 - lift * 7.0)
            foot = (x + angle * 17.0, -2.0 - lift * 12.0)
            cr.save()
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgba(*_rgba(spec["outline"], 0.88))
            cr.set_line_width(14.0)
            cr.move_to(*hip)
            cr.line_to(*knee)
            cr.line_to(*foot)
            cr.stroke()
            cr.set_source_rgba(*_rgba(color, 1.0))
            cr.set_line_width(10.0)
            cr.move_to(*hip)
            cr.line_to(*knee)
            cr.line_to(*foot)
            cr.stroke()
            cr.restore()
            _paw(cr, foot[0], foot[1] + 1.5, 8.5, 5.6, color,
                 pad=spec["pad"])

    def _animal_tail(self, cr, pose, spec):
        tail = spec["tail"]
        wag = math.sin(pose.t * (7.0 if pose.happy else 2.2)) * (
            8.0 if pose.happy else 4.0
        )
        cr.save()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        if tail == "short":
            _fill_ellipse(cr, -68.0, -60.0, 12.0, 10.0, spec["fur"],
                          stroke=spec["outline"], lw=2.0)
        elif tail == "small":
            _fill_ellipse(cr, -67.0, -62.0, 9.0, 9.0, (0.10, 0.09, 0.10),
                          stroke=spec["outline"], lw=1.8)
        elif tail == "dragon":
            self._animal_dragon_tail(cr, spec, wag)
        elif tail == "mouse":
            self._animal_mouse_tail(cr, wag)
        else:
            self._animal_long_tail(cr, spec, wag, tail)
        cr.restore()

    def _animal_dragon_tail(self, cr, spec, wag: float) -> None:
        for wx, wy, rot in ((-28.0, -104.0, -0.35), (-42.0, -90.0, -0.55)):
            cr.save()
            cr.translate(wx, wy)
            cr.rotate(rot)
            cr.move_to(0.0, 8.0)
            cr.curve_to(-18.0, 2.0, -28.0, -8.0, -32.0, -25.0)
            cr.curve_to(-16.0, -18.0, -4.0, -10.0, 0.0, 8.0)
            cr.close_path()
            cr.set_source_rgba(1.0, 0.76, 0.28, 0.95)
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(spec["outline"], 0.85))
            cr.set_line_width(1.8)
            cr.stroke()
            cr.restore()
        cr.set_source_rgba(*_rgba((0.98, 0.63, 0.24), 0.95))
        cr.set_line_width(11.0)
        cr.move_to(-57.0, -58.0)
        cr.curve_to(-74.0, -56.0, -86.0, -78.0 + wag, -101.0, -80.0 + wag)
        cr.stroke()

    def _animal_mouse_tail(self, cr, wag: float) -> None:
        cr.set_source_rgba(*_rgba((0.72, 0.60, 0.60), 1.0))
        cr.set_line_width(3.0)
        cr.move_to(-58.0, -56.0)
        cr.curve_to(-80.0, -45.0, -92.0, -50.0 + wag, -106.0, -34.0 + wag)
        cr.stroke()

    def _animal_long_tail(self, cr, spec, wag: float, tail: str) -> None:
        color = (0.98, 0.63, 0.24) if tail == "dragon" else spec["fur"]
        cr.set_source_rgba(*_rgba(spec["outline"], 0.88))
        cr.set_line_width(13.0)
        cr.move_to(-57.0, -58.0)
        cr.curve_to(-74.0, -56.0, -86.0, -78.0 + wag, -101.0, -80.0 + wag)
        cr.stroke()
        cr.set_source_rgba(*_rgba(color, 1.0))
        cr.set_line_width(9.0)
        cr.move_to(-57.0, -58.0)
        cr.curve_to(-74.0, -56.0, -86.0, -78.0 + wag, -101.0, -80.0 + wag)
        cr.stroke()
        cr.set_source_rgba(*_rgba(
            (1.0, 0.94, 0.78) if tail == "dragon" else spec["muzzle"], 0.95
        ))
        cr.set_line_width(5.5)
        cr.move_to(-95.0, -78.0 + wag)
        cr.line_to(-101.0, -80.0 + wag)
        cr.stroke()

    def _animal_ears(self, cr, pose, spec):
        ears = spec["ears"]
        fur, outline = spec["fur"], spec["outline"]
        inner = (0.60, 0.41, 0.34) if ears in ("round", "panda") else (0.97, 0.66, 0.70)
        if ears == "round":
            self._ears_round(cr, fur, outline, inner)
        elif ears == "panda":
            self._ears_panda(cr, outline)
        elif ears == "mouse":
            self._ears_mouse(cr, fur, outline, inner)
        elif ears == "cat":
            self._ears_cat(cr, fur, outline, inner)
        elif ears == "horns":
            self._ears_horns(cr, outline)

    @staticmethod
    def _ears_round(cr, fur, outline, inner) -> None:
        for ex in (22.0, 57.0):
            _fill_ellipse(cr, ex, -128.0, 11.0, 12.0, fur,
                          stroke=outline, lw=2.0)
            _fill_ellipse(cr, ex, -127.0, 5.8, 6.8, inner, alpha=0.55)

    @staticmethod
    def _ears_panda(cr, outline) -> None:
        for ex in (18.0, 57.0):
            _fill_ellipse(cr, ex, -130.0, 15.0, 15.0, (0.10, 0.09, 0.10),
                          stroke=outline, lw=2.0)

    @staticmethod
    def _ears_mouse(cr, fur, outline, inner) -> None:
        for ex in (16.0, 64.0):
            _fill_ellipse(cr, ex, -128.0, 21.0, 21.0, _shade(fur, 1.04),
                          stroke=outline, lw=2.0)
            _fill_ellipse(cr, ex, -128.0, 12.0, 12.0, inner, alpha=0.72)

    @staticmethod
    def _ears_cat(cr, fur, outline, inner) -> None:
        for ex, flip in ((20.0, -1.0), (63.0, 1.0)):
            cr.save()
            cr.translate(ex, -120.0)
            cr.rotate(flip * 0.10)
            cr.move_to(-15.0, 10.0)
            cr.line_to(0.0, -18.0)
            cr.line_to(15.0, 10.0)
            cr.close_path()
            cr.set_source_rgba(*_rgba(fur, 1.0))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.92))
            cr.set_line_width(2.0)
            cr.stroke()
            cr.move_to(-8.0, 5.0)
            cr.line_to(0.0, -11.0)
            cr.line_to(8.0, 5.0)
            cr.close_path()
            cr.set_source_rgba(*_rgba(inner, 0.75))
            cr.fill()
            cr.restore()

    @staticmethod
    def _ears_horns(cr, outline) -> None:
        for ex, flip in ((27.0, -1.0), (62.0, 1.0)):
            cr.save()
            cr.translate(ex, -128.0)
            cr.rotate(flip * 0.12)
            cr.move_to(-7.0, 6.0)
            cr.curve_to(-7.0, -8.0, -2.0, -15.0, 0.0, -18.0)
            cr.curve_to(2.0, -14.0, 5.0, -7.0, 8.0, 6.0)
            cr.close_path()
            cr.set_source_rgba(0.98, 0.62, 0.23, 1.0)
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(1.8)
            cr.stroke()
            cr.restore()

    def _animal_ears_front(self, cr, pose, spec):
        if spec["ears"] != "dog":
            return
        fur, outline = spec["fur"], spec["outline"]
        inner = (0.60, 0.41, 0.34)
        for ex, flip in ((10.0, -1.0), (78.0, 1.0)):
            cr.save()
            cr.translate(ex, -108.0)
            cr.rotate(flip * (0.62 + 0.06 * math.sin(pose.t * 2.2)))
            _fill_ellipse(cr, 0.0, -2.0, 11.0, 27.0, _shade(fur, 0.84),
                          stroke=outline, lw=2.0)
            _fill_ellipse(cr, 0.0, 2.0, 5.5, 15.0, inner, alpha=0.35)
            cr.restore()

    def _animal_body(self, cr, pose, spec):
        fur = spec["fur"]
        self._animal_path(cr)
        cr.set_source(_body_grad(-4.0, -70.0, 84.0, 70.0, fur, spec["light"]))
        cr.fill_preserve()
        cr.set_source_rgba(*_rgba(spec["outline"], 0.92))
        cr.set_line_width(2.6)
        cr.stroke()
        cr.save()
        self._animal_path(cr)
        cr.clip()
        _fill_ellipse(cr, -6.0, -38.0, 46.0, 22.0, spec["belly"], alpha=0.78)
        _fill_ellipse(cr, 62.0, -86.0, 27.0, 19.0, spec["muzzle"], alpha=0.94)
        # Soft cheek/neck shadow reads as a head without a hard seam.
        cr.set_source_rgba(*_rgba(_shade(fur, 0.72), 0.24))
        cr.set_line_width(7.0)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(35.0, -117.0)
        cr.curve_to(47.0, -108.0, 53.0, -95.0, 55.0, -80.0)
        cr.stroke()
        cr.set_source_rgba(*_rgba(_shade(fur, 0.74), 0.18))
        _ellipse(cr, 4.0, -82.0, 28.0, 25.0)
        cr.fill()
        # soft rim light on the back and a haunch/shoulder shade
        cr.set_source_rgba(1, 1, 1, 0.17)
        cr.set_line_width(7.0)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(-48.0, -99.0)
        cr.curve_to(-30.0, -111.0, -8.0, -111.0, 9.0, -105.0)
        cr.stroke()
        _fill_ellipse(cr, -38.0, -66.0, 22.0, 26.0,
                      _shade(fur, 0.70), alpha=0.12)
        _fill_ellipse(cr, 26.0, -80.0, 22.0, 26.0,
                      _shade(fur, 1.16), alpha=0.10)
        self._animal_pattern(cr, pose, spec)
        # subtle fur strokes along the back
        cr.set_source_rgba(*_rgba(_shade(fur, 0.82), 0.35))
        cr.set_line_width(1.3)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for idx in range(4):
            x = -46.0 + idx * 17.0
            cr.move_to(x, -104.0 - (idx % 2) * 4.0)
            cr.curve_to(x + 4.0, -99.0, x + 5.0, -94.0, x + 9.0, -90.0)
            cr.stroke()
        cr.restore()

    def _animal_pattern(self, cr, pose, spec):
        pattern = spec["pattern"]
        if pattern == "panda":
            for ex in (42.0, 70.0):
                _fill_ellipse(cr, ex, -105.0, 10.5, 14.0,
                              (0.10, 0.09, 0.10), rot=(0.38 if ex < 55 else -0.38))
            _fill_ellipse(cr, 84.0, -86.0, 10.0, 9.0, (0.10, 0.09, 0.10))
        elif pattern == "stripes":
            cr.set_source_rgba(*_rgba(_shade(spec["fur"], 0.70), 0.55))
            cr.set_line_width(2.4)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for x, y in ((30.0, -118.0), (41.0, -122.0), (52.0, -122.0)):
                cr.move_to(x, y)
                cr.line_to(x + 4.0, y + 9.0)
                cr.stroke()
            for x, y in ((-35.0, -95.0), (-22.0, -100.0)):
                cr.move_to(x, y)
                cr.curve_to(x + 6.0, y + 4.0, x + 10.0, y + 8.0, x + 13.0, y + 14.0)
                cr.stroke()
        elif pattern == "patch":
            _fill_ellipse(cr, -20.0, -92.0, 26.0, 29.0,
                          _shade(spec["fur"], 0.76), alpha=0.45)
            _fill_ellipse(cr, 70.0, -103.0, 19.0, 20.0,
                          _shade(spec["fur"], 0.74), alpha=0.30)

    def _animal_face(self, cr, pose, spec):
        eye_l, eye_r = 42.0, 70.0
        eye_size = spec.get("eye_size", 1.0)
        for ex in (eye_l, eye_r):
            _big_eye(cr, ex, -105.0, 6.4 * eye_size, 7.6 * eye_size, pose,
                     iris=spec["iris"], outline=spec["outline"],
                     lid_color=spec["light"])
        _fill_ellipse(cr, 85.0, -88.0, 5.0, 4.0, spec["nose"],
                      stroke=spec["outline"], lw=1.2)
        _smile(cr, 75.0, -77.0, 6.0, 3.0, color=spec["outline"], lw=1.9,
               open_mouth=pose.mouth_open * 0.7)
        if spec["tail"] in ("mouse", "cat"):
            cr.set_source_rgba(*_rgba(spec["outline"], 0.55))
            cr.set_line_width(1.2)
            for side in (-1, 1):
                for dy in (-2.2, 1.6):
                    cr.move_to(66.0 + side * 7.0, -79.0 + dy * 0.4)
                    cr.line_to(66.0 + side * 26.0, -78.0 + dy)
                    cr.stroke()
        _blush(cr, 28.0, -88.0, 8.0, 5.0,
               color=(1.0, 0.55, 0.62),
               alpha=(0.26 + 0.18 * (pose.happy or pose.petted)) * spec.get("blush", 1.0))
        if pose.happy or pose.petted:
            _fill_ellipse(cr, 73.0, -70.0, 4.4, 5.6, (0.96, 0.50, 0.55),
                          alpha=0.85, stroke=spec["outline"], lw=1.1)
        if pose.sleeping:
            _sleep_bubble(cr, 94.0, -101.0 + math.sin(pose.t * 1.4) * 2.0)

    def _animal_extras(self, cr, pose, spec):
        extra = spec["extras"]
        if extra == "yuzu":
            _fill_ellipse(cr, 38.0, -137.0, 9.0, 8.0, (1.0, 0.63, 0.20),
                          stroke=(0.62, 0.34, 0.10), lw=1.4)
            cr.set_source_rgba(0.35, 0.58, 0.28, 1.0)
            cr.save()
            cr.translate(39.0, -144.0)
            cr.rotate(-0.5)
            cr.scale(6.0, 2.8)
            cr.arc(0, 0, 1, 0, 2 * math.pi)
            cr.restore()
            cr.fill()
        elif extra == "bamboo":
            cr.save()
            cr.translate(58.0, -137.0)
            cr.rotate(-0.55 + math.sin(pose.t * 1.4) * 0.05)
            cr.set_source_rgba(0.34, 0.56, 0.28, 0.95)
            cr.set_line_width(2.2)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(0, 5)
            cr.curve_to(3, -6, 10, -12, 18, -13)
            cr.stroke()
            for lx, ly, ang in ((7, -7, -0.7), (12, -11, -0.25), (3, -3, -1.1)):
                cr.save()
                cr.translate(lx, ly)
                cr.rotate(ang)
                _fill_ellipse(cr, 5.5, 0, 7.0, 3.0, (0.42, 0.68, 0.32))
                cr.restore()
            cr.restore()
        elif extra == "scarf":
            cr.set_source_rgba(0.86, 0.21, 0.20, 0.95)
            cr.set_line_width(8.0)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(17.0, -102.0)
            cr.curve_to(28.0, -95.0, 38.0, -93.0, 48.0, -98.0)
            cr.stroke()
            _fill_ellipse(cr, 30.0, -99.0, 5.0, 4.0, (1.0, 0.82, 0.32),
                          stroke=(0.60, 0.34, 0.12), lw=1.1)
        elif extra == "collar":
            cr.set_source_rgba(0.80, 0.22, 0.20, 0.95)
            cr.set_line_width(6.0)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(18.0, -97.0)
            cr.curve_to(28.0, -91.0, 39.0, -91.0, 49.0, -95.0)
            cr.stroke()
            _fill_ellipse(cr, 35.0, -88.0, 4.0, 4.0, (1.0, 0.83, 0.31),
                          stroke=(0.55, 0.35, 0.10), lw=1.2)

    # ------------------------------------------------------------ modular
    # Custom characters: body / head / eyes / four legs / tail / wings are
    # independent parts.  The body owns the anchor points; the other parts are
    # drawn around them.  Four leg slots keep the 668-neuron gait unchanged.

    _BODY_GEOM = {
        "round": (0.0, -66.0, 58.0, 42.0, 42.0, -108.0),
        "orb": (0.0, -63.0, 50.0, 48.0, 40.0, -104.0),
        "long": (0.0, -62.0, 72.0, 34.0, 58.0, -100.0),
        "chubby": (0.0, -58.0, 64.0, 50.0, 40.0, -108.0),
        "angular": (0.0, -64.0, 58.0, 40.0, 38.0, -104.0),
        "cloud": (0.0, -66.0, 56.0, 40.0, 40.0, -106.0),
    }

    def _draw_parts(self, cr, pose) -> None:
        spec = self.skin.dna or {}
        cr.save()
        cr.scale(spec.get("scale", 1.0) * spec.get("body_width", 1.0),
                 spec.get("scale", 1.0) * spec.get("body_height", 1.0))
        self._part_wings(cr, pose, spec)
        self._part_tail(cr, pose, spec)
        self._part_legs(cr, pose, spec)
        head = self._part_body(cr, pose, spec)
        self._part_head(cr, pose, spec, head)
        self._part_accessory(cr, pose, spec, head)
        if pose.typing:
            _typing_marks(cr)
        cr.restore()

    def _part_body_path(self, cr, body: str, cx: float, cy: float,
                        rx: float, ry: float) -> None:
        if body == "angular":
            cr.new_path()
            cr.move_to(cx - rx, cy + ry * 0.1)
            cr.line_to(cx - rx * 0.55, cy - ry * 0.9)
            cr.line_to(cx + rx * 0.15, cy - ry)
            cr.line_to(cx + rx * 0.9, cy - ry * 0.45)
            cr.line_to(cx + rx * 0.8, cy + ry * 0.65)
            cr.line_to(cx - rx * 0.2, cy + ry * 0.95)
            cr.close_path()
        else:
            _ellipse(cr, cx, cy, rx, ry)

    def _part_body(self, cr, pose, spec):
        colors = spec["colors"]
        fur, outline = colors["fur"], colors["outline"]
        body = spec.get("body", "round")
        cx, cy, rx, ry, hx, hy = self._BODY_GEOM.get(body, self._BODY_GEOM["round"])
        if body == "cloud":
            for ox, oy, r, r2 in ((cx - 24, cy - 8, 28, 26), (cx + 20, cy - 10, 26, 24),
                                   (cx - 6, cy - 24, 24, 22), (cx + 2, cy + 14, 30, 24)):
                _fill_ellipse(cr, ox, oy, r, r2,
                              _body_grad(ox, oy, r, r2, fur, colors["light"]),
                              stroke=outline, lw=2.4)
        self._part_body_path(cr, body, cx, cy, rx, ry)
        cr.set_source(_body_grad(cx, cy, rx, ry, fur, colors["light"]))
        cr.fill_preserve()
        cr.set_source_rgba(*_rgba(outline, 0.92))
        cr.set_line_width(2.6)
        cr.stroke()
        cr.save()
        self._part_body_path(cr, body, cx, cy, rx, ry)
        cr.clip()
        _fill_ellipse(cr, cx - 2, cy + ry * 0.55, rx * 0.62, ry * 0.35,
                      colors["belly"], alpha=0.78)
        self._part_pattern(cr, pose, spec, cx, cy, rx, ry)
        cr.restore()
        return hx, hy

    def _part_pattern(self, cr, pose, spec, cx, cy, rx, ry) -> None:
        pattern = spec.get("pattern", "none")
        colors = spec["colors"]
        fur, outline = colors["fur"], colors["outline"]
        if pattern == "spots":
            for x, y, r in ((cx - 28, cy - 5, 9), (cx + 10, cy - 18, 7), (cx + 27, cy + 8, 8)):
                _fill_ellipse(cr, x, y, r, r * 0.8, _shade(fur, 0.55), alpha=0.55)
        elif pattern == "stripes":
            cr.set_source_rgba(*_rgba(_shade(fur, 0.65), 0.55))
            cr.set_line_width(2.4)
            for x in (cx - 38, cx - 18, cx + 4, cx + 24):
                cr.move_to(x, cy - ry * 0.85)
                cr.line_to(x + 6, cy - ry * 0.15)
                cr.stroke()
        elif pattern == "panda":
            for x, y, r in ((cx - 29, cy - 14, 14), (cx + 12, cy - 20, 12),
                            (cx + 30, cy + 8, 10)):
                _fill_ellipse(cr, x, y, r, r * 0.9, (0.10, 0.09, 0.10), alpha=0.85)
        elif pattern == "patch":
            _fill_ellipse(cr, cx - 22, cy - 6, 24, 22, _shade(fur, 0.74), alpha=0.42)
            _fill_ellipse(cr, cx + 24, cy + 2, 18, 17, _shade(fur, 0.72), alpha=0.30)
        elif pattern == "crack":
            cr.set_source_rgba(*_rgba(outline, 0.55))
            cr.set_line_width(1.8)
            cr.move_to(cx - 34, cy - 20)
            cr.line_to(cx - 6, cy - 2)
            cr.line_to(cx + 8, cy + 12)
            cr.line_to(cx + 30, cy + 20)
            cr.stroke()
        elif pattern == "stars":
            cr.set_source_rgba(*_rgba(colors["light"], 0.75))
            for x, y, r in ((cx - 26, cy - 10, 5), (cx + 18, cy + 5, 4), (cx - 4, cy + 15, 3)):
                cr.arc(x, y, r, 0, 2 * math.pi)
                cr.fill()
        elif pattern == "geo":
            cr.set_source_rgba(*_rgba(colors["light"], 0.35))
            for x in (cx - 38, cx - 8, cx + 22):
                cr.move_to(x, cy - ry * 0.7)
                cr.line_to(x + 16, cy)
                cr.line_to(x, cy + ry * 0.7)
                cr.stroke()

    def _part_head(self, cr, pose, spec, head) -> None:
        hx, hy = head
        colors = spec["colors"]
        fur, outline = colors["fur"], colors["outline"]
        shape = spec.get("head", "round")
        cr.save()
        self._part_head_decoration(cr, hx, hy, colors, fur, outline, shape)
        self._part_head_shape(cr, hx, hy, colors, fur, outline, shape)
        self._part_head_face(cr, hx, hy, pose, spec, colors, outline)
        cr.restore()

    def _part_head_decoration(self, cr, hx, hy, colors, fur, outline, shape) -> None:
        if shape == "cat":
            for ex, flip in ((hx - 18, -1.0), (hx + 18, 1.0)):
                cr.save()
                cr.translate(ex, hy - 18)
                cr.rotate(flip * 0.10)
                cr.move_to(-15, 10)
                cr.line_to(0, -20)
                cr.line_to(15, 10)
                cr.close_path()
                cr.set_source_rgba(*_rgba(fur, 1.0))
                cr.fill_preserve()
                cr.set_source_rgba(*_rgba(outline, 0.9))
                cr.set_line_width(2.0)
                cr.stroke()
                cr.restore()
        elif shape == "dragon":
            for ex, flip in ((hx - 16, -1.0), (hx + 18, 1.0)):
                cr.save()
                cr.translate(ex, hy - 18)
                cr.rotate(flip * 0.18)
                cr.move_to(-6, 8)
                cr.curve_to(-5, -6, -1, -16, 2, -22)
                cr.curve_to(5, -14, 8, -5, 8, 9)
                cr.close_path()
                cr.set_source_rgba(*_rgba(colors["light"], 0.95))
                cr.fill_preserve()
                cr.set_source_rgba(*_rgba(outline, 0.9))
                cr.set_line_width(1.8)
                cr.stroke()
                cr.restore()

    def _part_head_shape(self, cr, hx, hy, colors, fur, outline, shape) -> None:
        if shape == "square":
            _round_rect(cr, hx - 28, hy - 23, 56, 46, 15)
            cr.set_source(_body_grad(hx, hy, 28, 23, fur, colors["light"]))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.92))
            cr.set_line_width(2.4)
            cr.stroke()
        elif shape == "geo":
            cr.new_path()
            cr.move_to(hx - 28, hy)
            cr.line_to(hx - 2, hy - 27)
            cr.line_to(hx + 30, hy - 3)
            cr.line_to(hx + 4, hy + 28)
            cr.close_path()
            cr.set_source(_body_grad(hx, hy, 28, 24, fur, colors["light"]))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.92))
            cr.set_line_width(2.4)
            cr.stroke()
        elif shape == "skull":
            _fill_ellipse(cr, hx, hy - 3, 28, 26, colors["belly"],
                          stroke=outline, lw=2.4)
            _round_rect(cr, hx - 16, hy + 14, 32, 14, 5)
            cr.set_source_rgba(*_rgba(colors["belly"], 1.0))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(1.8)
            cr.stroke()
            for dx in (-9, 0, 9):
                _fill_ellipse(cr, hx + dx, hy + 17, 2.0, 4.5, outline, alpha=0.75)
        else:
            _fill_ellipse(cr, hx, hy, 28, 25,
                          _body_grad(hx, hy, 28, 25, fur, colors["light"]),
                          stroke=outline, lw=2.4)

    def _part_head_face(self, cr, hx, hy, pose, spec, colors, outline) -> None:
        _fill_ellipse(cr, hx + 28, hy + 12, 19, 14, colors["muzzle"], alpha=0.96)
        eye_y = hy - 2
        for ex in (hx - 7, hx + 20):
            self._part_eye(cr, ex, eye_y, pose, spec, colors["iris"], outline,
                           colors["light"])
        _fill_ellipse(cr, hx + 43, hy + 11, 4.8, 3.8, colors["nose"],
                      stroke=outline, lw=1.2)
        _smile(cr, hx + 31, hy + 21, 6.0, 3.0, color=outline, lw=1.9,
               open_mouth=pose.mouth_open * 0.7)
        _blush(cr, hx - 21, hy + 12, 8.0, 5.0, color=(1.0, 0.55, 0.62),
               alpha=0.26 + 0.18 * (pose.happy or pose.petted))
        if pose.sleeping:
            _sleep_bubble(cr, hx + 42, hy - 5 + math.sin(pose.t * 1.4) * 2.0)

    def _part_eye(self, cr, x, y, pose, spec, iris, outline, lid_color) -> None:
        style = spec.get("eyes", "big")
        scale = spec.get("eye_size", 1.0)
        rx, ry = 6.4 * scale, 7.6 * scale
        if pose.sleeping or pose.eye_mode == "closed" or pose.blink > 0.5:
            _closed_eye(cr, x, y, rx * 1.05, outline, 2.6)
            return
        if pose.eye_mode == "happy":
            _closed_eye(cr, x, y, rx * 1.05, outline, 2.9, happy=True)
            return
        if style == "dot":
            _fill_ellipse(cr, x, y, rx * 0.68, ry * 0.68, outline)
            return
        if style == "half":
            _fill_ellipse(cr, x, y, rx, ry, (1.0, 0.985, 0.95),
                          stroke=outline, lw=1.8)
            _fill_ellipse(cr, x, y, rx * 0.78, ry * 0.78, iris)
            _fill_ellipse(cr, x, y, rx * 0.34, ry * 0.34, (0.13, 0.09, 0.07))
            cr.set_source_rgba(*_rgba(lid_color, 0.95))
            cr.rectangle(x - rx * 1.3, y - ry * 1.3, rx * 2.6, ry * 1.25)
            cr.fill()
            return
        if style == "slit":
            _fill_ellipse(cr, x, y, rx, ry, (1.0, 0.985, 0.95),
                          stroke=outline, lw=1.8)
            _fill_ellipse(cr, x, y, rx * 0.28, ry * 0.82, iris)
            _fill_ellipse(cr, x, y, rx * 0.13, ry * 0.62, (0.10, 0.06, 0.05))
            return
        if style == "hollow":
            _fill_ellipse(cr, x, y, rx, ry, (0.98, 0.96, 0.92),
                          stroke=outline, lw=2.0)
            _fill_ellipse(cr, x, y, rx * 0.38, ry * 0.48, (0.08, 0.07, 0.08))
            return
        if style == "spiral":
            _fill_ellipse(cr, x, y, rx, ry, (0.98, 0.96, 0.92),
                          stroke=outline, lw=1.8)
            cr.set_source_rgba(*_rgba(iris, 0.95))
            cr.set_line_width(1.8)
            for k in range(2):
                cr.arc(x, y, rx * (0.22 + 0.22 * k), 0.4, 5.8)
                cr.stroke()
            return
        if style == "star":
            cr.new_path()
            for k in range(10):
                ang = -math.pi / 2 + k * math.pi / 5
                r = rx if k % 2 == 0 else rx * 0.45
                px, py = x + math.cos(ang) * r, y + math.sin(ang) * r
                if k == 0:
                    cr.move_to(px, py)
                else:
                    cr.line_to(px, py)
            cr.close_path()
            cr.set_source_rgba(*_rgba(iris, 1.0))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(1.3)
            cr.stroke()
            return
        if style == "geo":
            cr.new_path()
            cr.move_to(x, y - ry)
            cr.line_to(x + rx, y)
            cr.line_to(x, y + ry)
            cr.line_to(x - rx, y)
            cr.close_path()
            cr.set_source_rgba(*_rgba(iris, 1.0))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(1.4)
            cr.stroke()
            return
        _big_eye(cr, x, y, rx, ry, pose, iris=iris, outline=outline,
                 lid_color=lid_color)

    def _part_legs(self, cr, pose, spec) -> None:
        colors = spec["colors"]
        style = spec.get("legs", "short")
        legs = pose.legs if len(pose.legs) == 6 else []
        # far pair first, then near pair.  Indices are the same 668-gait slots
        # used by the original quadruped renderer.
        for idx, x, far in ((5, -34.0, True), (1, 14.0, True),
                            (4, -16.0, False), (0, 36.0, False)):
            if legs:
                angle, lift = legs[idx][0], legs[idx][1]
            else:
                angle = pose.step * 0.35 if pose.walking else 0.0
                lift = max(0.0, math.sin(pose.phase * 2 * math.pi
                                         + (0.0 if idx % 2 == 0 else math.pi))) * 0.35
            self._part_leg(cr, pose, spec, x, far, style, angle, lift,
                           colors, idx)

    def _part_leg(self, cr, pose, spec, x, far, style, angle, lift, colors, idx) -> None:
        fur = _shade(colors["leg_color"], 0.84 if far else 1.0)
        outline = colors["outline"]
        hip_y = -38.0
        foot_y = -3.0 - lift * 9.0
        if style == "long":
            hip_y = -34.0
        knee_y = (hip_y + foot_y) / 2.0
        knee_x = x + angle * (7.0 if style == "long" else 4.0)
        foot_x = x + angle * 12.0
        width = 8.0
        if style == "thick":
            width = 14.0
        if style == "claw":
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(12.0)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(x, hip_y)
            cr.line_to(knee_x, knee_y)
            cr.line_to(foot_x, foot_y)
            cr.stroke()
            cr.set_source_rgba(*_rgba(fur, 1.0))
            cr.set_line_width(8.0)
            cr.move_to(x, hip_y)
            cr.line_to(knee_x, knee_y)
            cr.line_to(foot_x, foot_y)
            cr.stroke()
            cr.new_path()
            cr.move_to(foot_x - 5, foot_y - 2)
            cr.line_to(foot_x + 9, foot_y + 5)
            cr.line_to(foot_x + 4, foot_y - 7)
            cr.close_path()
            cr.set_source_rgba(*_rgba(fur, 1.0))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(1.4)
            cr.stroke()
            return
        cr.set_source_rgba(*_rgba(outline, 0.88))
        cr.set_line_width(width + 4.0)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(x, hip_y)
        cr.line_to(knee_x, knee_y)
        cr.line_to(foot_x, foot_y)
        cr.stroke()
        cr.set_source_rgba(*_rgba(fur, 1.0))
        cr.set_line_width(width)
        cr.move_to(x, hip_y)
        cr.line_to(knee_x, knee_y)
        cr.line_to(foot_x, foot_y)
        cr.stroke()
        if style == "float":
            _fill_ellipse(cr, foot_x, foot_y - 2, 7, 5, fur,
                          stroke=outline, lw=1.2)
        elif style == "crystal":
            cr.new_path()
            cr.move_to(foot_x - 7, foot_y + 2)
            cr.line_to(foot_x, foot_y - 7)
            cr.line_to(foot_x + 7, foot_y + 2)
            cr.close_path()
            cr.set_source_rgba(*_rgba(fur, 1.0))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.9))
            cr.set_line_width(1.3)
            cr.stroke()
        else:
            _paw(cr, foot_x, foot_y + 2, 8.0, 5.4, fur, pad=colors["pad"])

    def _part_tail(self, cr, pose, spec) -> None:
        style = spec.get("tail", "short")
        colors = spec["colors"]
        fur, outline = colors["fur"], colors["outline"]
        wag = math.sin(pose.t * (7.0 if pose.happy else 2.2)) * 5.0
        if style == "none":
            return
        cr.save()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        if style == "short":
            _fill_ellipse(cr, -50, -64, 13, 10, fur, stroke=outline, lw=2.0)
        elif style == "cat":
            cr.set_source_rgba(*_rgba(outline, 0.88))
            cr.set_line_width(11)
            cr.move_to(-44, -62)
            cr.curve_to(-65, -55, -70, -80 + wag, -86, -75 + wag)
            cr.stroke()
            cr.set_source_rgba(*_rgba(fur, 1.0))
            cr.set_line_width(7)
            cr.move_to(-44, -62)
            cr.curve_to(-65, -55, -70, -80 + wag, -86, -75 + wag)
            cr.stroke()
        elif style in ("long", "dragon"):
            cr.set_source_rgba(*_rgba(outline, 0.88))
            cr.set_line_width(13)
            cr.move_to(-45, -62)
            cr.curve_to(-68, -50, -78, -78 + wag, -100, -74 + wag)
            cr.stroke()
            cr.set_source_rgba(*_rgba(fur, 1.0))
            cr.set_line_width(9)
            cr.move_to(-45, -62)
            cr.curve_to(-68, -50, -78, -78 + wag, -100, -74 + wag)
            cr.stroke()
            if style == "dragon":
                for i in range(3):
                    x = -64 - i * 12
                    y = -58 - i * 7 + wag * 0.2
                    cr.move_to(x, y)
                    cr.line_to(x - 5, y - 11)
                    cr.line_to(x + 5, y - 8)
                    cr.close_path()
                    cr.set_source_rgba(*_rgba(colors["light"], 0.95))
                    cr.fill_preserve()
                    cr.set_source_rgba(*_rgba(outline, 0.85))
                    cr.set_line_width(1.3)
                    cr.stroke()
        elif style == "spike":
            cr.new_path()
            cr.move_to(-44, -54)
            cr.line_to(-78, -70)
            cr.line_to(-58, -78)
            cr.line_to(-88, -88)
            cr.line_to(-52, -94)
            cr.line_to(-42, -76)
            cr.close_path()
            cr.set_source_rgba(*_rgba(fur, 0.95))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.88))
            cr.set_line_width(2.0)
            cr.stroke()
        elif style == "ribbon":
            cr.set_source_rgba(*_rgba(colors["light"], 0.72))
            cr.set_line_width(6)
            cr.move_to(-44, -64)
            cr.curve_to(-62, -74 + wag, -76, -52 - wag, -94, -68 + wag)
            cr.curve_to(-104, -78, -110, -62, -118, -72)
            cr.stroke()
            cr.set_source_rgba(*_rgba(outline, 0.35))
            cr.set_line_width(1.2)
            cr.move_to(-44, -64)
            cr.curve_to(-62, -74 + wag, -76, -52 - wag, -94, -68 + wag)
            cr.stroke()
        cr.restore()

    def _part_wings(self, cr, pose, spec) -> None:
        style = spec.get("wings", "fly")
        if style == "none":
            return
        colors = spec["colors"]
        flap = 0.0 if pose.sleeping else math.sin(
            pose.t * (36 if pose.flying else 12)
        ) * (0.24 if pose.flying else 0.10)
        if style == "bat":
            self._part_wings_bat(cr, colors, colors["outline"], flap)
        elif style == "angel":
            self._part_wings_angel(cr, flap)
        elif style == "crystal":
            self._part_wings_crystal(cr, colors, colors["outline"], flap)
        elif style == "shard":
            self._part_wings_shard(cr, colors, colors["outline"], flap)
        else:
            self._part_wings_fly(cr, flap)

    def _part_wings_bat(self, cr, colors, outline, flap) -> None:
        for side in (-1, 1):
            cr.save()
            cr.translate(-22, -102)
            cr.rotate(side * (0.18 + flap * 0.5))
            cr.move_to(0, 0)
            cr.curve_to(-18, -18, -34, -14, -46, -2)
            cr.line_to(-30, 4)
            cr.line_to(-38, 13)
            cr.line_to(-20, 9)
            cr.line_to(-22, 20)
            cr.curve_to(-10, 12, -2, 6, 0, 0)
            cr.close_path()
            cr.set_source_rgba(*_rgba(_shade(colors["fur"], 0.45), 0.88))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.85))
            cr.set_line_width(1.4)
            cr.stroke()
            cr.restore()

    def _part_wings_angel(self, cr, flap) -> None:
        for side in (-1, 1):
            cr.save()
            cr.translate(-25, -101)
            cr.rotate(side * (0.25 + flap * 0.4))
            for k in range(3):
                _fill_ellipse(cr, -18 - k * 10, -4 - k * 7, 18, 8,
                              (1.0, 0.98, 0.94), stroke=(0.72, 0.64, 0.58),
                              lw=1.0, alpha=0.78)
            cr.restore()

    def _part_wings_crystal(self, cr, colors, outline, flap) -> None:
        for side in (-1, 1):
            cr.save()
            cr.translate(-24, -103)
            cr.rotate(side * (0.30 + flap * 0.6))
            cr.move_to(0, 0)
            cr.line_to(-34, -14)
            cr.line_to(-28, 1)
            cr.line_to(-38, 13)
            cr.line_to(-8, 8)
            cr.close_path()
            cr.set_source_rgba(*_rgba(colors["light"], 0.34))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(outline, 0.65))
            cr.set_line_width(1.2)
            cr.stroke()
            cr.restore()

    def _part_wings_shard(self, cr, colors, outline, flap) -> None:
        for side in (-1, 1):
            cr.save()
            cr.translate(-22, -104)
            cr.rotate(side * (0.55 + flap * 0.8))
            for k in range(3):
                cr.move_to(0, 0)
                cr.line_to(-12 - k * 8, -10 - k * 3)
                cr.line_to(-5 - k * 4, 2 + k * 3)
                cr.close_path()
                cr.set_source_rgba(*_rgba(colors["light"], 0.32 - k * 0.06))
                cr.fill_preserve()
                cr.set_source_rgba(*_rgba(outline, 0.55))
                cr.set_line_width(1.0)
                cr.stroke()
            cr.restore()

    def _part_wings_fly(self, cr, flap) -> None:
        for ox, oy, rot, length, width in (
            (-29.0, -108.0, -2.32, 63.0, 20.0),
            (-9.0, -111.0, -0.88, 58.0, 19.0),
        ):
            cr.save()
            cr.translate(ox, oy)
            cr.rotate(rot + flap)
            cr.move_to(0.0, 0.0)
            cr.curve_to(length * 0.30, -width * 0.62, length * 0.80,
                        -width * 0.55, length, -width * 0.05)
            cr.curve_to(length * 0.80, width * 0.62, length * 0.25,
                        width * 0.55, 0.0, 0.0)
            cr.close_path()
            cr.set_source_rgba(*_rgba((0.88, 0.93, 1.0), 0.34))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba((0.42, 0.54, 0.66), 0.66))
            cr.set_line_width(1.2)
            cr.stroke()
            cr.restore()

    def _part_accessory(self, cr, pose, spec, head) -> None:
        extra = spec.get("accessory", "none")
        if extra == "none":
            return
        hx, hy = head
        colors = spec["colors"]
        if extra == "yuzu":
            _fill_ellipse(cr, hx, hy - 34, 9, 8, (1.0, 0.63, 0.20),
                          stroke=(0.62, 0.34, 0.10), lw=1.4)
            cr.set_source_rgba(0.35, 0.58, 0.28, 1.0)
            cr.save()
            cr.translate(hx + 1, hy - 41)
            cr.rotate(-0.5)
            cr.scale(6.0, 2.8)
            cr.arc(0, 0, 1, 0, 2 * math.pi)
            cr.restore()
            cr.fill()
        elif extra == "bamboo":
            cr.save()
            cr.translate(hx + 18, hy - 35)
            cr.rotate(-0.55 + math.sin(pose.t * 1.4) * 0.05)
            cr.set_source_rgba(0.34, 0.56, 0.28, 0.95)
            cr.set_line_width(2.2)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(0, 5)
            cr.curve_to(3, -6, 10, -12, 18, -13)
            cr.stroke()
            cr.restore()
        elif extra == "scarf":
            cr.set_source_rgba(0.86, 0.21, 0.20, 0.95)
            cr.set_line_width(8.0)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(hx - 30, hy + 24)
            cr.curve_to(hx - 15, hy + 33, hx + 10, hy + 32, hx + 27, hy + 24)
            cr.stroke()
        elif extra == "collar":
            cr.set_source_rgba(0.80, 0.22, 0.20, 0.95)
            cr.set_line_width(6.0)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.move_to(hx - 25, hy + 25)
            cr.curve_to(hx - 10, hy + 33, hx + 12, hy + 33, hx + 28, hy + 25)
            cr.stroke()
            _fill_ellipse(cr, hx + 2, hy + 34, 4, 4, (1.0, 0.83, 0.31),
                          stroke=(0.55, 0.35, 0.10), lw=1.2)
        elif extra == "halo":
            cr.set_source_rgba(1.0, 0.86, 0.42, 0.85)
            cr.set_line_width(3.0)
            cr.arc(hx, hy - 38, 16, 0, 2 * math.pi)
            cr.stroke()
        elif extra == "crown":
            cr.new_path()
            cr.move_to(hx - 18, hy - 28)
            cr.line_to(hx - 20, hy - 40)
            cr.line_to(hx - 8, hy - 34)
            cr.line_to(hx, hy - 45)
            cr.line_to(hx + 8, hy - 34)
            cr.line_to(hx + 20, hy - 40)
            cr.line_to(hx + 18, hy - 28)
            cr.close_path()
            cr.set_source_rgba(*_rgba(colors["light"], 0.95))
            cr.fill_preserve()
            cr.set_source_rgba(*_rgba(colors["outline"], 0.9))
            cr.set_line_width(1.6)
            cr.stroke()

# --------------------------------------------------------------------------
# tiny scene decorations
# --------------------------------------------------------------------------

def _sleep_bubble(cr, x, y):
    """A soft translucent snot bubble — universally recognisable as deep sleep."""
    _fill_ellipse(cr, x, y, 5.2, 4.6, (0.82, 0.90, 1.0), stroke=(0.55, 0.66, 0.85), lw=1.2, alpha=0.72)
    cr.set_source_rgba(1, 1, 1, 0.65)
    cr.arc(x - 1.6, y - 1.4, 1.4, 0, 2 * math.pi)
    cr.fill()


def _typing_marks(cr):
    """Faint little radar arcs when the user is typing nearby."""
    cr.set_source_rgba(0.48, 0.64, 0.92, 0.32)
    cr.set_line_width(2.0)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    for r in (24, 34, 44):
        cr.arc(56, -112, r, -0.55, 0.25)
        cr.stroke()


# --------------------------------------------------------------------------
# factory
# --------------------------------------------------------------------------

class FlyPetRenderer:
    """Compatibility wrapper used for the original fly skin.

    The fly artwork lives in :mod:`fly_renderer`; this wrapper gives it the
    same ``render(fly, soul)`` surface API as :class:`PetRenderer`, including
    bubbles and particles.
    """

    def __init__(self, size: int = TILE):
        self.size = size
        self.skin = get_skin("fly")
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        self.cr = cairo.Context(self.surface)
        self.cr.set_antialias(cairo.ANTIALIAS_GOOD)
        self._fly = FlyRenderer(size, zoom=2.1)
        self._delegate = PetRenderer("fly", size)

    def input_ellipse(self):
        return self._delegate.input_ellipse()

    def render(self, fly, soul=None, neural: dict | None = None):
        cr = self.cr
        cr.save()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.restore()
        cr.set_operator(cairo.OPERATOR_OVER)
        cr.save()
        cr.translate(ANCHOR_X, ANCHOR_Y)
        cr.scale(PET_SCALE, PET_SCALE)
        cr.translate(-ANCHOR_X, -ANCHOR_Y)
        pose = Pose(fly, soul, neural)
        self._delegate.surface = self.surface
        self._delegate.cr = cr
        if pose.startle > 0.05:
            self._delegate._draw_electric_ring(cr, pose)
        # draw the fly renderer's surface, then particles/bubble from the delegate
        surf = self._fly.render(fly)
        # FlyRenderer draws a shadow and the body around its own centre; shift it
        # to sit where the pets' bodies are relative to the foot anchor.
        cr.save()
        cr.translate(ANCHOR_X, ANCHOR_Y)
        if pose.flip:
            cr.scale(-1, 1)
        cr.translate(0, pose.bounce + pose.lift)
        scale = 1.0 + 0.12 * pose.alt
        cr.scale(scale, scale)
        cr.set_source_surface(surf, -ANCHOR_X, -ANCHOR_Y + 18)
        cr.paint()
        cr.restore()
        if soul is not None and soul.particles.items:
            cr.save()
            cr.translate(ANCHOR_X, ANCHOR_Y + pose.lift * 0.55)
            soul.particles.draw(cr)
            cr.restore()
        cr.restore()
        if soul is not None and soul.bubble_text and soul.bubble_t > 0:
            self._delegate._draw_bubble(cr, soul, pose)
        self.surface.flush()
        return self.surface


def make_pet_renderer(skin: str | Skin = DEFAULT_SKIN, size: int = TILE):
    resolved = skin if isinstance(skin, Skin) else get_skin(skin)
    if resolved.key == "fly":
        return FlyPetRenderer(size)
    return PetRenderer(resolved, size)
