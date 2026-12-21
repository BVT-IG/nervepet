"""The built-in wardrobe: only 咕咕 and the original fly remain.

Custom characters live in :mod:`nervepet.pet.characters` and are assembled from
the modular parts in :mod:`nervepet.pet.parts`.  Built-in 咕咕 keeps the
original continuous vector artwork; the fly keeps its analytic renderer.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Skin:
    key: str
    name: str
    short: str
    default_name: str
    tagline: str
    accent: tuple[float, float, float]
    glow: tuple[float, float, float]
    sound: str
    emoji: str
    dna: dict | None = None
    base: str = ""
    builtin: bool = True
    editable: bool = False
    locked: bool = False


ANIMAL_DNA = {
    "capybara": dict(
        fur=(0.77, 0.59, 0.39), light=(0.90, 0.78, 0.58),
        belly=(0.91, 0.80, 0.64), muzzle=(0.93, 0.82, 0.64),
        outline=(0.30, 0.20, 0.13), iris=(0.45, 0.30, 0.16),
        nose=(0.25, 0.16, 0.11), ears="round", tail="short",
        leg_color=(0.73, 0.55, 0.36), pad=(0.78, 0.58, 0.50),
        extras="yuzu", pattern="none", scale=1.0,
        wings=True, eye_size=1.0, blush=1.0,
        body_width=1.0, body_height=1.0,
    ),
}

SKINS: dict[str, Skin] = {
    "capybara": Skin(
        key="capybara",
        name="水豚咕咕",
        short="咕咕",
        default_name="咕咕",
        tagline="慢吞吞的泡汤大师，情绪稳定得像一块刚晒过太阳的毛巾。",
        accent=(0.77, 0.58, 0.38),
        glow=(1.00, 0.78, 0.46),
        sound="咕噜咕噜",
        emoji="🫧",
        dna=dict(ANIMAL_DNA["capybara"]),
        base="capybara",
    ),
    "fly": Skin(
        key="fly",
        name="初代小飞",
        short="小飞",
        default_name="小飞",
        tagline="一切开始的地方：一只由 668 个真实神经元驱动的 FlyWire 果蝇。",
        accent=(0.63, 0.49, 0.30),
        glow=(0.93, 0.88, 0.72),
        sound="嗡嗡",
        emoji="🪰",
        base="fly",
        locked=True,
    ),
}

SKIN_ORDER = ["capybara", "fly"]
MAIN_SKINS = ["capybara", "fly"]
DEFAULT_SKIN = "capybara"
BUILTIN_ORDER = list(SKIN_ORDER)


def get_skin(key: str | None) -> Skin:
    """Resolve a built-in or user-created character by key."""
    if key:
        try:
            from .characters import get_registry
            found = get_registry().get(key)
            if found is not None:
                return found
        except Exception:
            pass
    return SKINS.get(key or DEFAULT_SKIN, SKINS[DEFAULT_SKIN])
