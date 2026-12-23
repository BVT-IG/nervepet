"""Persistent little soul: name, bond, mood, statistics, memories and badges.

Everything here is plain JSON under the user's state directory.  It is written
atomically and tolerates missing or partial files so an interrupted upgrade
never loses a pet.  No global state is imported by the simulation: this is the
companionship layer that sits on top of the connectome.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime

from .characters import character_exists
from .life import default_snapshot
from .skins import DEFAULT_SKIN, MAIN_SKINS, get_skin

# (bond threshold, title).  Thresholds are deliberately gentle early and slower
# later: a first pet should feel like progress, a month of companionship should
# still mean something.
LEVELS = (
    (0.0, "初识"),
    (30.0, "熟悉"),
    (90.0, "朋友"),
    (200.0, "黏人"),
    (400.0, "家人"),
    (750.0, "灵魂伴侣"),
)

ACHIEVEMENTS: list[dict] = [
    {"id": "hello", "title": "初次见面", "desc": "它第一次睁开眼睛看见你。", "icon": "✨"},
    {"id": "first_pet", "title": "第一次摸摸", "desc": "被摸摸，是被记住的开始。", "icon": "❤"},
    {"id": "pets_100", "title": "摸摸大师", "desc": "累计被摸 100 次。", "icon": "🫶"},
    {"id": "treats_10", "title": "小吃货", "desc": "吃掉 10 块小饼干。", "icon": "🍪"},
    {"id": "plays_10", "title": "泡泡猎手", "desc": "追到 10 个泡泡。", "icon": "🫧"},
    {"id": "gf_1", "title": "神经火花", "desc": "亲眼见证巨纤维放电。", "icon": "⚡"},
    {"id": "gf_100", "title": "闪电小脑袋", "desc": "巨纤维累计放电 100 次。", "icon": "🌩"},
    {"id": "hour_1", "title": "一小时的陪伴", "desc": "一起度过了 1 小时。", "icon": "⏳"},
    {"id": "level_3", "title": "朋友", "desc": "亲密等级达到「朋友」。", "icon": "🌱"},
    {"id": "level_4", "title": "黏人精", "desc": "亲密等级达到「黏人」。", "icon": "🩷"},
    {"id": "all_skins", "title": "换装达人", "desc": "见过咕咕和初代小飞两种形态。", "icon": "👗"},
    {"id": "night_owl", "title": "熬夜搭子", "desc": "在深夜陪它玩过。", "icon": "🌙"},
    {"id": "day_2", "title": "明天见", "desc": "连续两天见到它。", "icon": "📅"},
]
ACHIEVEMENT_BY_ID = {a["id"]: a for a in ACHIEVEMENTS}


def level_info(bond: float) -> dict:
    """Level number, title and progress towards the next title."""
    idx = 0
    for i, (need, _title) in enumerate(LEVELS):
        if bond >= need:
            idx = i
    need, title = LEVELS[idx]
    next_need = LEVELS[idx + 1][0] if idx + 1 < len(LEVELS) else None
    progress = 1.0 if next_need is None else max(
        0.0, min(1.0, (bond - need) / max(1e-6, next_need - need))
    )
    return {
        "index": idx,
        "level": idx + 1,
        "title": title,
        "need": need,
        "next": next_need,
        "progress": progress,
    }


def default_path() -> str:
    explicit = os.environ.get("NERVEPET_PROFILE")
    if explicit:
        return explicit
    base = os.environ.get("NERVEPET_HOME")
    if base:
        return os.path.join(base, "profile.json")
    state = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(state, "nervepet", "profile.json")


@dataclass
class Profile:
    name: str = "咕咕"
    skin: str = DEFAULT_SKIN
    created: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    bond: float = 0.0
    mood: float = 0.65
    seconds: float = 0.0
    sessions: int = 1
    pettings: int = 0
    treats: int = 0
    plays: int = 0
    pounces: int = 0
    gf_spikes: int = 0
    night_owl: bool = False
    unlocked: list[str] = field(default_factory=list)
    memories: list[dict] = field(default_factory=list)
    seen_skins: list[str] = field(default_factory=list)
    days: dict[str, dict] = field(default_factory=dict)
    active_day: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))
    # Versioned interaction-layer needs, affect and personality state.
    life_state: dict = field(default_factory=default_snapshot)

    # ------------------------------------------------------------ lifecycle

    def clamp(self) -> None:
        self.bond = max(0.0, min(9999.0, float(self.bond)))
        self.mood = max(0.0, min(1.0, float(self.mood)))
        self.seconds = max(0.0, float(self.seconds))
        if not character_exists(self.skin):
            self.skin = DEFAULT_SKIN
        self.seen_skins = [s for s in self.seen_skins if character_exists(s)]
        if self.skin not in self.seen_skins:
            self.seen_skins.append(self.skin)
        self.unlocked = [a for a in self.unlocked if a in ACHIEVEMENT_BY_ID]
        self.memories = self.memories[-200:]

    @classmethod
    def create(cls, skin: str = DEFAULT_SKIN, name: str | None = None) -> "Profile":
        skin = skin if character_exists(skin) else DEFAULT_SKIN
        p = cls(
            skin=skin,
            name=(name or get_skin(skin).default_name),
            seen_skins=[skin],
        )
        p.add_memory("我们第一次见面。它的小脑袋里，668 个真实的神经元正在醒来。", "✨")
        return p

    def to_dict(self) -> dict:
        return {
            "version": 2,
            "name": self.name,
            "skin": self.skin,
            "created": self.created,
            "last_seen": self.last_seen,
            "bond": self.bond,
            "mood": self.mood,
            "seconds": self.seconds,
            "sessions": self.sessions,
            "pettings": self.pettings,
            "treats": self.treats,
            "plays": self.plays,
            "pounces": self.pounces,
            "gf_spikes": self.gf_spikes,
            "night_owl": self.night_owl,
            "unlocked": list(self.unlocked),
            "memories": list(self.memories),
            "seen_skins": list(self.seen_skins),
            "days": self.days,
            "active_day": self.active_day,
            "life_state": self.life_state,
        }

    @classmethod
    def from_dict(cls, raw: dict) -> "Profile":
        defaults = cls()
        p = cls(
            name=str(raw.get("name") or defaults.name)[:24],
            skin=raw.get("skin") if character_exists(raw.get("skin")) else DEFAULT_SKIN,
            created=float(raw.get("created", defaults.created)),
            last_seen=float(raw.get("last_seen", defaults.last_seen)),
            bond=float(raw.get("bond", 0.0)),
            mood=float(raw.get("mood", defaults.mood)),
            seconds=float(raw.get("seconds", 0.0)),
            sessions=int(raw.get("sessions", 1)),
            pettings=int(raw.get("pettings", 0)),
            treats=int(raw.get("treats", 0)),
            plays=int(raw.get("plays", 0)),
            pounces=int(raw.get("pounces", 0)),
            gf_spikes=int(raw.get("gf_spikes", 0)),
            night_owl=bool(raw.get("night_owl", False)),
            unlocked=list(raw.get("unlocked", [])),
            memories=list(raw.get("memories", [])),
            seen_skins=list(raw.get("seen_skins", [])),
            days=dict(raw.get("days", {})),
            active_day=str(raw.get("active_day") or defaults.active_day),
            life_state=raw.get("life_state") if isinstance(raw.get("life_state"), dict) else default_snapshot(),
        )
        p.clamp()
        return p

    # -------------------------------------------------------------- records

    def today(self) -> dict:
        d = self.days.setdefault(
            self.active_day, {"seconds": 0.0, "pet": 0, "treat": 0, "play": 0, "gf": 0}
        )
        for k in ("seconds", "pet", "treat", "play", "gf"):
            d.setdefault(k, 0.0 if k == "seconds" else 0)
        return d

    def add_time(self, dt: float) -> None:
        if dt <= 0:
            return
        self.seconds += dt
        self.today()["seconds"] += dt
        # keep only the last 30 days
        if len(self.days) > 30:
            for key in sorted(self.days)[:-30]:
                self.days.pop(key, None)

    def record_event(self, kind: str, n: int = 1) -> None:
        field_name = {"pet": "pettings", "treat": "treats", "play": "plays",
                      "pounce": "pounces", "gf": "gf_spikes"}.get(kind)
        if field_name is None:
            return
        setattr(self, field_name, getattr(self, field_name) + n)
        key = {"pet": "pet", "treat": "treat", "play": "play", "gf": "gf"}.get(kind)
        if key is not None:
            self.today()[key] += n

    def add_memory(self, text: str, icon: str = "·", *,
                   metadata: dict | None = None) -> None:
        """Append a journal entry, optionally with structured episodic context.

        The visible text remains backward-compatible; metadata is bounded and
        contains only local pet state, never keyboard contents or screenshots.
        """
        entry = {
            "time": time.time(),
            "text": str(text)[:500],
            "icon": str(icon)[:8],
        }
        if isinstance(metadata, dict):
            safe = {}
            for key in ("kind", "importance", "context", "outcome", "position",
                        "needs", "emotions", "personality", "learning_count"):
                value = metadata.get(key)
                if isinstance(value, (str, int, float, bool)):
                    safe[key] = value
                elif isinstance(value, dict):
                    safe[key] = {
                        str(k)[:32]: max(0.0, min(1.0, float(v)))
                        for k, v in list(value.items())[:16]
                        if isinstance(v, (int, float)) and math.isfinite(float(v))
                    }
            if safe:
                entry["metadata"] = safe
        self.memories.append(entry)
        if len(self.memories) > 200:
            self.memories = self.memories[-200:]

    def roll_day(self) -> str | None:
        """Summarise the previous active day when the calendar has turned."""
        today = datetime.now().strftime("%Y-%m-%d")
        if self.active_day == today:
            return None
        prev = self.active_day
        d = self.days.get(prev)
        summary = None
        if d:
            minutes = int(d.get("seconds", 0) / 60)
            bits = []
            if d.get("pet", 0):
                bits.append(f"被摸了摸 {d['pet']} 次")
            if d.get("treat", 0):
                bits.append(f"吃了 {d['treat']} 块小饼干")
            if d.get("play", 0):
                bits.append(f"追了 {d['play']} 个泡泡")
            if minutes:
                bits.append(f"一起待了 {minutes} 分钟")
            if bits:
                try:
                    label = datetime.strptime(prev, "%Y-%m-%d").strftime("%m月%d日")
                except ValueError:
                    label = prev
                summary = f"{label} · " + "，".join(bits) + "。"
                self.add_memory(summary, "📖")
        self.active_day = today
        return summary

    def add_bond(self, amount: float) -> str | None:
        """Add bond; returns the new title when a level is crossed."""
        before = level_info(self.bond)["index"]
        self.bond += amount
        after = level_info(self.bond)["index"]
        if after > before:
            title = level_info(self.bond)["title"]
            self.add_memory(f"亲密等级提升 · {title}", "💗")
            return title
        return None

    def add_mood(self, amount: float) -> None:
        self.mood = max(0.0, min(1.0, self.mood + amount))

    def mark_seen_skin(self, skin: str) -> None:
        if character_exists(skin) and skin not in self.seen_skins:
            self.seen_skins.append(skin)

    # --------------------------------------------------------- achievements

    def evaluate_achievements(self) -> list[dict]:
        """Unlock any newly-earned badges and return them."""
        new: list[dict] = []
        level = level_info(self.bond)["level"]
        main_seen = [s for s in self.seen_skins if s in MAIN_SKINS]
        active_days = sum(
            1 for d in self.days.values()
            if d.get("seconds", 0) >= 60 or d.get("pet", 0) or d.get("treat", 0) or d.get("play", 0)
        )
        checks = {
            "hello": True,
            "first_pet": self.pettings >= 1,
            "pets_100": self.pettings >= 100,
            "treats_10": self.treats >= 10,
            "plays_10": self.plays >= 10,
            "gf_1": self.gf_spikes >= 1,
            "gf_100": self.gf_spikes >= 100,
            "hour_1": self.seconds >= 3600,
            "level_3": level >= 3,
            "level_4": level >= 4,
            "all_skins": len(set(main_seen)) >= len(MAIN_SKINS),
            "night_owl": self.night_owl,
            "day_2": active_days >= 2,
        }
        for a in ACHIEVEMENTS:
            if a["id"] in self.unlocked:
                continue
            if checks.get(a["id"], False):
                self.unlocked.append(a["id"])
                self.add_memory(f"解锁成就 · {a['title']} — {a['desc']}", a["icon"])
                new.append(a)
        return new

    # --------------------------------------------------------------- diary

    def companion_time(self) -> str:
        total = int(self.seconds)
        h, rem = divmod(total, 3600)
        m = rem // 60
        if h:
            return f"{h} 小时 {m} 分钟"
        if m:
            return f"{m} 分钟"
        return f"{total} 秒"


class ProfileStore:
    """Atomic JSON persistence for one profile, with a safe reset."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or default_path()

    def load(self) -> Profile | None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                return None
            return Profile.from_dict(raw)
        except (OSError, ValueError, TypeError):
            return None

    def save(self, profile: Profile) -> None:
        profile.last_seen = time.time()
        directory = os.path.dirname(self.path) or "."
        os.makedirs(directory, exist_ok=True)
        payload = json.dumps(profile.to_dict(), ensure_ascii=False, indent=1)
        fd, tmp = tempfile.mkstemp(prefix=".profile-", suffix=".json", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        finally:
            try:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            except OSError:
                pass

    def reset(self) -> None:
        try:
            os.unlink(self.path)
        except OSError:
            pass
