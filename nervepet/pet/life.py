"""A small, explainable affect-and-needs layer for the companion.

This is an interaction-layer model, not a claim that the FlyWire circuit
contains mammalian-style emotions or that this module is a biological brain.
It observes the real body state and desktop signals; it never overrides the
connectome's locomotion, feeding, sleep, or escape decisions.
"""
from __future__ import annotations

from copy import deepcopy

NEED_DEFAULTS = {
    "hunger": 0.22,
    "energy": 0.18,
    "curiosity": 0.48,
    "comfort": 0.22,
    "social": 0.24,
    "boredom": 0.12,
    "safety": 0.08,
}
EMOTION_DEFAULTS = {
    "valence": 0.18,
    "arousal": 0.22,
    "stress": 0.06,
    "curiosity": 0.48,
    "attachment": 0.12,
    "confidence": 0.5,
    "frustration": 0.04,
}
PERSONALITY_DEFAULTS = {
    "curiosity": 0.55,
    "sociability": 0.5,
    "caution": 0.45,
    "activity": 0.5,
    "persistence": 0.5,
    "playfulness": 0.5,
}


def _bounded_map(values: dict | None, defaults: dict) -> dict:
    raw = values if isinstance(values, dict) else {}
    result = {}
    for key, default in defaults.items():
        try:
            value = float(raw.get(key, default))
        except (TypeError, ValueError):
            value = default
        if value != value:  # NaN
            value = default
        result[key] = max(0.0, min(1.0, value))
    return result


def default_snapshot() -> dict:
    return {
        "version": 1,
        "needs": deepcopy(NEED_DEFAULTS),
        "emotions": deepcopy(EMOTION_DEFAULTS),
        "personality": deepcopy(PERSONALITY_DEFAULTS),
        "last_motivation": "observe",
        "last_reason": "刚刚醒来，先观察一下周围。",
    }


class LifeModel:
    """Slow internal state with explicit causes and bounded, deterministic updates."""

    def __init__(self, snapshot: dict | None = None):
        raw = snapshot if isinstance(snapshot, dict) else {}
        defaults = default_snapshot()
        self.needs = _bounded_map(raw.get("needs"), NEED_DEFAULTS)
        self.emotions = _bounded_map(raw.get("emotions"), EMOTION_DEFAULTS)
        self.personality = _bounded_map(raw.get("personality"), PERSONALITY_DEFAULTS)
        self.last_motivation = str(raw.get("last_motivation") or defaults["last_motivation"])
        self.last_reason = str(raw.get("last_reason") or defaults["last_reason"])[:180]
        counts = raw.get("learning_counts", {})
        self.learning_counts = {}
        for key in ("pet", "feed", "play", "explore", "startle", "sleep", "wake"):
            try:
                count = int(counts.get(key, 0)) if isinstance(counts, dict) else 0
            except (TypeError, ValueError, OverflowError):
                count = 0
            self.learning_counts[key] = max(0, min(1000000, count))
        self.motivations: dict[str, float] = {}

    @staticmethod
    def _approach(value: float, target: float, rate: float) -> float:
        return max(0.0, min(1.0, value + (target - value) * min(1.0, rate)))

    def snapshot(self) -> dict:
        return {
            "version": 1,
            "needs": dict(self.needs),
            "emotions": dict(self.emotions),
            "personality": dict(self.personality),
            "last_motivation": self.last_motivation,
            "last_reason": self.last_reason,
            "learning_counts": dict(self.learning_counts),
        }

    def observe_event(self, event: str, outcome: str = "positive") -> dict:
        """Apply a tiny, bounded personality update from a real interaction."""
        event = event if event in self.learning_counts else "pet"
        self.learning_counts[event] = min(1000000, self.learning_counts[event] + 1)
        # Learning is deliberately slow: one event changes a trait by at most 0.002.
        deltas = {
            "pet": {"sociability": 0.0020},
            "feed": {"persistence": 0.0008},
            "play": {"playfulness": 0.0018, "curiosity": 0.0008},
            "explore": {"curiosity": 0.0012, "persistence": 0.0005},
            "startle": {"caution": -0.0015},
        }.get(event, {})
        sign = -1.0 if outcome == "negative" else 1.0
        for trait, amount in deltas.items():
            self.personality[trait] = max(0.05, min(0.95, self.personality[trait] + sign * amount))
        self._score_motivations()
        return {
            "event": event,
            "outcome": outcome,
            "count": self.learning_counts[event],
            "personality": dict(self.personality),
        }

    def _event(self, *, valence=0.0, arousal=0.0, stress=0.0,
               attachment=0.0, confidence=0.0, frustration=0.0) -> None:
        changes = {
            "valence": valence, "arousal": arousal, "stress": stress,
            "attachment": attachment, "confidence": confidence,
            "frustration": frustration,
        }
        for key, amount in changes.items():
            self.emotions[key] = max(0.0, min(1.0, self.emotions[key] + amount))

    def on_pet(self) -> None:
        self.needs["social"] = max(0.0, self.needs["social"] - 0.22)
        self.needs["comfort"] = max(0.0, self.needs["comfort"] - 0.12)
        self._event(valence=0.13, attachment=0.035, stress=-0.10, confidence=0.025)

    def on_feed(self) -> None:
        self.needs["hunger"] = max(0.0, self.needs["hunger"] - 0.38)
        self.needs["comfort"] = max(0.0, self.needs["comfort"] - 0.04)
        self._event(valence=0.16, arousal=0.06, frustration=-0.08)

    def on_play(self) -> None:
        self.needs["boredom"] = max(0.0, self.needs["boredom"] - 0.42)
        self.needs["curiosity"] = min(1.0, self.needs["curiosity"] + 0.08)
        self._event(valence=0.17, arousal=0.13, confidence=0.04)

    def on_explore(self) -> None:
        """A new location was reached and added to the pet's local experience."""
        self.needs["curiosity"] = max(0.0, self.needs["curiosity"] - 0.16)
        self.needs["boredom"] = max(0.0, self.needs["boredom"] - 0.10)
        self._event(valence=0.07, arousal=0.05, confidence=0.03)

    def on_play_missed(self) -> None:
        """A self-started play attempt that ended without reaching its target."""
        self.needs["boredom"] = min(1.0, self.needs["boredom"] + 0.035)
        self._event(valence=-0.025, frustration=0.035, confidence=-0.01)

    def on_startle(self) -> None:
        self.needs["safety"] = min(1.0, self.needs["safety"] + 0.28)
        self._event(valence=-0.12, arousal=0.35, stress=0.32, confidence=-0.08)

    def update(self, dt: float, body_state, *, idle_seconds: float = 0.0,
               typing_level: float = 0.0, satiety: float = 0.0,
               carried: bool = False) -> None:
        """Advance needs and emotions using elapsed seconds and observed inputs."""
        dt = max(0.0, min(float(dt), 1.0))
        if dt <= 0.0:
            return
        state = getattr(body_state, "name", str(body_state)).lower()
        needs = self.needs
        emotions = self.emotions
        traits = self.personality
        typing = max(0.0, min(1.0, float(typing_level)))
        satiety = max(0.0, min(1.0, float(satiety)))
        idle = max(0.0, float(idle_seconds))

        # Homeostatic drives evolve slowly; body transitions remain owned by Fly.
        needs["hunger"] = min(1.0, needs["hunger"] + dt * 0.0018)
        if state == "feeding":
            needs["hunger"] = max(0.0, needs["hunger"] - dt * 0.035)
        needs["hunger"] = min(needs["hunger"], max(0.0, 1.0 - satiety) * 0.92 + 0.08)

        active = state in ("walking", "flying", "grooming")
        if idle > 45.0 and not active and state != "sleeping":
            needs["curiosity"] = min(
                1.0, needs["curiosity"] + dt * 0.0007 * (0.5 + traits["curiosity"])
            )
        elif active:
            needs["curiosity"] = max(0.0, needs["curiosity"] - dt * 0.001)
        if state == "sleeping":
            needs["energy"] = max(0.0, needs["energy"] - dt * 0.025)
        else:
            needs["energy"] = min(1.0, needs["energy"] + dt * (0.00035 + (0.0011 if active else 0.0)))

        if idle > 45.0 and not active and state != "sleeping":
            needs["boredom"] = min(1.0, needs["boredom"] + dt * (0.0012 + 0.0005 * traits["playfulness"]))
        elif active or state in ("feeding", "flying"):
            needs["boredom"] = max(0.0, needs["boredom"] - dt * 0.004)

        if typing > 0.25:
            needs["social"] = max(0.0, needs["social"] - dt * 0.0015)
        elif idle > 90.0:
            needs["social"] = min(1.0, needs["social"] + dt * 0.0009 * (0.5 + traits["sociability"]))

        if carried:
            needs["comfort"] = min(1.0, needs["comfort"] + dt * 0.001)
        else:
            needs["comfort"] = max(0.0, needs["comfort"] - dt * 0.00035)
        needs["safety"] = max(0.0, needs["safety"] - dt * 0.0015)

        # Emotion has inertia: events matter, but one frame cannot rewrite mood.
        target_valence = (
            0.48 + 0.22 * (1.0 - needs["hunger"])
            + 0.14 * (1.0 - needs["social"])
            - 0.18 * needs["comfort"] - 0.20 * needs["safety"]
            - 0.12 * needs["boredom"]
        )
        target_stress = min(1.0, needs["safety"] * 0.65 + needs["comfort"] * 0.35)
        target_arousal = 0.12 + 0.45 * float(active) + 0.25 * needs["curiosity"]
        emotions["valence"] = self._approach(emotions["valence"], target_valence, dt * 0.035)
        emotions["stress"] = self._approach(emotions["stress"], target_stress, dt * 0.045)
        emotions["arousal"] = self._approach(emotions["arousal"], target_arousal, dt * 0.04)
        emotions["curiosity"] = self._approach(
            emotions["curiosity"], 0.25 + needs["boredom"] * 0.55 + traits["curiosity"] * 0.2,
            dt * 0.025,
        )
        emotions["attachment"] = self._approach(
            emotions["attachment"], min(1.0, 0.12 + needs["social"] * 0.25 + traits["sociability"] * 0.15),
            dt * 0.008,
        )
        emotions["confidence"] = self._approach(
            emotions["confidence"], max(0.1, 0.75 - needs["safety"] * 0.5),
            dt * 0.012,
        )
        emotions["frustration"] = self._approach(
            emotions["frustration"], min(1.0, needs["hunger"] * 0.25 + needs["boredom"] * 0.35 + needs["comfort"] * 0.25),
            dt * 0.03,
        )

        self._score_motivations()

    def _score_motivations(self) -> None:
        n = self.needs
        p = self.personality
        self.motivations = {
            "eat": n["hunger"] * (0.75 + 0.25 * p["persistence"]),
            "rest": n["energy"] * (0.8 + 0.2 * p["caution"]),
            "explore": n["curiosity"] * (0.55 + 0.45 * p["curiosity"]),
            "social": n["social"] * (0.55 + 0.45 * p["sociability"]),
            "play": n["boredom"] * (0.55 + 0.45 * p["playfulness"]),
            "seek_comfort": n["comfort"] * (0.6 + 0.4 * p["caution"]),
            "observe": 0.15 + 0.2 * (1.0 - n["safety"]),
        }
        self.last_motivation = max(self.motivations, key=self.motivations.get)
        labels = {
            "eat": "饥饿感正在累积",
            "rest": "精力正在下降",
            "explore": "好奇心想寻找新刺激",
            "social": "想获得一些陪伴",
            "play": "有些无聊，想玩一会儿",
            "seek_comfort": "正在寻找更舒适的状态",
            "observe": "暂时没有强烈需求，先观察环境",
        }
        self.last_reason = labels[self.last_motivation]

    def autonomous_plan(self, *, idle_seconds: float = 45.0,
                        body_state: object = "idle", carried: bool = False,
                        target_available: bool = True):
        """Return an explainable, gated intention; never a motor command."""
        planner = getattr(self, "_motivation_planner", None)
        if planner is None:
            from .motivation import MotivationPlanner
            planner = MotivationPlanner()
            self._motivation_planner = planner
        return planner.choose(
            self, idle_seconds=idle_seconds, body_state=body_state,
            carried=carried, target_available=target_available,
        )

    def autonomous_intent(self) -> str | None:
        """Compatibility wrapper for the runtime's existing affordance API."""
        plan = self.autonomous_plan(idle_seconds=45.0)
        return plan.action if plan is not None else None

    def summary(self) -> str:
        n = self.needs
        e = self.emotions
        return (
            f"内在状态：饥饿 {n['hunger']:.0%} · 精力需求 {n['energy']:.0%} · "
            f"社交需求 {n['social']:.0%} · 无聊 {n['boredom']:.0%}；"
            f"情绪效价 {e['valence']:.0%} · 压力 {e['stress']:.0%}。"
            f"当前倾向：{self.last_reason}。"
        )
