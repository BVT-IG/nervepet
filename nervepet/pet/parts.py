"""Modular 2D character parts.

A character is assembled from body / head / eyes / legs / tail / wings and a
small set of pattern/accessory parts.  Dark, cute and abstract are *attributes
of individual parts* (used for grouping in the studio), not whole-character
presets: a player may freely combine a cute head with bat wings and a dark
tail.  Built-in 咕咕 uses the original continuous renderer; custom characters
use these parts.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Part:
    key: str
    label: str
    style: str  # cute / dark / abstract / classic


STYLE_LABELS = {
    "classic": "经典",
    "cute": "可爱",
    "dark": "黑暗",
    "abstract": "抽象",
}

BODY_PARTS = {
    "round": Part("round", "圆润身体", "cute"),
    "orb": Part("orb", "圆球身体", "cute"),
    "long": Part("long", "长筒身体", "cute"),
    "chubby": Part("chubby", "矮胖身体", "cute"),
    "angular": Part("angular", "棱角身体", "dark"),
    "cloud": Part("cloud", "云块身体", "abstract"),
}

HEAD_PARTS = {
    "round": Part("round", "圆头", "cute"),
    "square": Part("square", "方圆头", "cute"),
    "cat": Part("cat", "猫狐头", "cute"),
    "dragon": Part("dragon", "龙角头", "dark"),
    "skull": Part("skull", "骷髅头", "dark"),
    "geo": Part("geo", "几何头", "abstract"),
}

EYE_PARTS = {
    "dot": Part("dot", "豆豆眼", "cute"),
    "big": Part("big", "大圆眼", "cute"),
    "half": Part("half", "半眯眼", "cute"),
    "slit": Part("slit", "竖瞳", "dark"),
    "hollow": Part("hollow", "空洞眼", "dark"),
    "spiral": Part("spiral", "螺旋眼", "abstract"),
    "star": Part("star", "星形眼", "abstract"),
    "geo": Part("geo", "几何眼", "abstract"),
}

LEG_PARTS = {
    "short": Part("short", "短腿", "cute"),
    "long": Part("long", "长腿", "cute"),
    "thick": Part("thick", "粗腿", "cute"),
    "claw": Part("claw", "尖爪", "dark"),
    "crystal": Part("crystal", "晶体足", "abstract"),
    "float": Part("float", "浮空足", "abstract"),
}

TAIL_PARTS = {
    "none": Part("none", "无尾", "cute"),
    "short": Part("short", "短尾", "cute"),
    "long": Part("long", "长尾", "cute"),
    "cat": Part("cat", "猫尾", "cute"),
    "dragon": Part("dragon", "龙尾", "dark"),
    "spike": Part("spike", "尖刺尾", "dark"),
    "ribbon": Part("ribbon", "流带尾", "abstract"),
}

WING_PARTS = {
    "none": Part("none", "无翅", "cute"),
    "fly": Part("fly", "苍蝇翅", "cute"),
    "angel": Part("angel", "天使翅", "cute"),
    "bat": Part("bat", "蝙蝠翅", "dark"),
    "crystal": Part("crystal", "晶体翅", "abstract"),
    "shard": Part("shard", "碎片翅", "abstract"),
}

PATTERN_PARTS = {
    "none": Part("none", "无花纹", "classic"),
    "spots": Part("spots", "斑点", "cute"),
    "stripes": Part("stripes", "条纹", "cute"),
    "panda": Part("panda", "熊猫", "cute"),
    "patch": Part("patch", "补丁", "cute"),
    "crack": Part("crack", "裂痕", "dark"),
    "stars": Part("stars", "星纹", "abstract"),
    "geo": Part("geo", "几何纹", "abstract"),
}

ACCESSORY_PARTS = {
    "none": Part("none", "无配饰", "classic"),
    "yuzu": Part("yuzu", "柚子", "cute"),
    "bamboo": Part("bamboo", "竹子", "cute"),
    "scarf": Part("scarf", "围巾", "cute"),
    "collar": Part("collar", "项圈", "cute"),
    "halo": Part("halo", "光环", "abstract"),
    "crown": Part("crown", "尖冠", "dark"),
}

PART_GROUPS = (
    ("body", "身体", BODY_PARTS),
    ("head", "头", HEAD_PARTS),
    ("eyes", "眼睛", EYE_PARTS),
    ("legs", "腿 / 脚", LEG_PARTS),
    ("tail", "尾巴", TAIL_PARTS),
    ("wings", "翅膀", WING_PARTS),
    ("pattern", "花纹", PATTERN_PARTS),
    ("accessory", "配饰", ACCESSORY_PARTS),
)
PART_KEYS = {name: mapping for name, _label, mapping in PART_GROUPS}

DEFAULT_COLORS = {
    "fur": (0.77, 0.59, 0.39),
    "light": (0.90, 0.78, 0.58),
    "belly": (0.91, 0.80, 0.64),
    "muzzle": (0.93, 0.82, 0.64),
    "outline": (0.30, 0.20, 0.13),
    "iris": (0.45, 0.30, 0.16),
    "nose": (0.25, 0.16, 0.11),
    "leg_color": (0.73, 0.55, 0.36),
    "pad": (0.78, 0.58, 0.50),
}
COLOR_KEYS = tuple(DEFAULT_COLORS)


def _clamp(value, lo, hi, default):
    try:
        return max(lo, min(hi, float(value)))
    except (TypeError, ValueError):
        return default


def _color(value, fallback):
    try:
        return tuple(_clamp(value[i], 0.0, 1.0, fallback[i]) for i in range(3))
    except (TypeError, ValueError, IndexError):
        return tuple(fallback)


def default_dna() -> dict:
    """A classic chubby gügü-like starting point for a new custom character."""
    return {
        "version": 2,
        "body": "round",
        "head": "round",
        "eyes": "big",
        "legs": "short",
        "tail": "short",
        "wings": "fly",
        "pattern": "none",
        "accessory": "yuzu",
        "colors": dict(DEFAULT_COLORS),
        "scale": 1.0,
        "body_width": 1.0,
        "body_height": 1.0,
        "eye_size": 1.0,
        "blush": 1.0,
        "lines": [],
    }


def _clean_lines(value) -> list[str]:
    """One line per bubble; optional, flat, and bounded."""
    if isinstance(value, str):
        value = value.splitlines()
    if not isinstance(value, (list, tuple)):
        return []
    result: list[str] = []
    for item in value:
        if not isinstance(item, str):
            continue
        for part in item.splitlines():
            text = part.strip()
            if not text or text in result:
                continue
            result.append(text[:90])
            if len(result) >= 60:
                return result
    return result


def normalize_dna(raw: dict | None = None) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    dna = default_dna()
    for field in ("body", "head", "eyes", "legs", "tail", "wings", "pattern", "accessory"):
        if raw.get(field) in PART_KEYS[field]:
            dna[field] = raw[field]
    colors = raw.get("colors") if isinstance(raw.get("colors"), dict) else {}
    for key in COLOR_KEYS:
        dna["colors"][key] = _color(colors.get(key, DEFAULT_COLORS[key]), DEFAULT_COLORS[key])
    dna["scale"] = _clamp(raw.get("scale", 1.0), 0.60, 1.30, 1.0)
    dna["body_width"] = _clamp(raw.get("body_width", 1.0), 0.80, 1.20, 1.0)
    dna["body_height"] = _clamp(raw.get("body_height", 1.0), 0.85, 1.15, 1.0)
    dna["eye_size"] = _clamp(raw.get("eye_size", 1.0), 0.55, 1.60, 1.0)
    dna["blush"] = _clamp(raw.get("blush", 1.0), 0.0, 1.80, 1.0)
    dna["lines"] = _clean_lines(raw.get("lines"))
    return dna


def migrate_v1(base: str, old: dict | None = None) -> dict:
    """Preserve an old species-based custom character as part DNA."""
    old = old if isinstance(old, dict) else {}
    dna = default_dna()
    dna["body"] = "round"
    dna["head"] = {
        "capybara": "round", "yier": "round", "nailong": "dragon",
        "mouse": "round", "cat": "cat", "dog": "round",
    }.get(base, "round")
    if old.get("ears") == "cat":
        dna["head"] = "cat"
    elif old.get("ears") == "horns":
        dna["head"] = "dragon"
    dna["tail"] = {
        "short": "short", "small": "short", "dragon": "dragon",
        "mouse": "long", "cat": "cat", "dog": "long",
    }.get(str(old.get("tail") or ""), "short")
    if old.get("pattern") in PART_KEYS["pattern"]:
        dna["pattern"] = old["pattern"]
    old_extra = str(old.get("extras") or "")
    dna["accessory"] = "none" if not old_extra else (
        old_extra if old_extra in PART_KEYS["accessory"] else "none"
    )
    if old.get("wings") is False:
        dna["wings"] = "none"
    for key in COLOR_KEYS:
        if key in old:
            dna["colors"][key] = _color(old[key], DEFAULT_COLORS[key])
    for key in ("scale", "body_width", "body_height", "eye_size", "blush"):
        if key in old:
            dna[key] = old[key]
    return normalize_dna(dna)
