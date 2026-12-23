"""Deterministic, explainable intention selection above the FlyWire body loop.

The planner may request an environmental affordance, never a motor command.
The connectome and Fly state machine remain authoritative for movement.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def select_novel_location(origin, bounds, visited=(), margin: float = 48.0):
    """Choose the least-visited of four safe edge waypoints deterministically."""
    width, height = max(96.0, float(bounds[0])), max(96.0, float(bounds[1]))
    margin = max(24.0, min(float(margin), min(width, height) * 0.25))
    ox, oy = float(origin[0]), float(origin[1])
    candidates = (
        (-width / 2 + margin, 0.0),
        (width / 2 - margin, 0.0),
        (0.0, -height / 2 + margin),
        (0.0, height / 2 - margin),
    )
    prior = []
    for point in visited:
        try:
            x, y = float(point[0]), float(point[1])
            if math.isfinite(x) and math.isfinite(y):
                prior.append((x, y))
        except (TypeError, ValueError, IndexError, OverflowError):
            continue

    def score(point):
        distance = (min(math.hypot(point[0] - x, point[1] - y)
                        for x, y in prior) if prior else
                    math.hypot(point[0] - ox, point[1] - oy))
        return distance, math.hypot(point[0] - ox, point[1] - oy)

    return max(candidates, key=score)


@dataclass(frozen=True)
class Intention:
    """A bounded proposal that the runtime may translate into an affordance."""

    action: str
    target: str
    reason: str
    score: float
    confidence: float
    duration_s: float


class MotivationPlanner:
    """Turn competing needs into one safe, inspectable low-risk intention."""

    MIN_IDLE_SECONDS = 45.0
    MAX_SAFETY = 0.72
    MAX_ENERGY_PRESSURE = 0.88

    def choose(self, life, *, idle_seconds: float,
               body_state: object = "idle", carried: bool = False,
               target_available: bool = True) -> Intention | None:
        try:
            idle = max(0.0, float(idle_seconds))
        except (TypeError, ValueError, OverflowError):
            idle = 0.0
        state = getattr(body_state, "name", str(body_state)).lower()
        if (idle < self.MIN_IDLE_SECONDS or carried or not target_available
                or state in {"sleeping", "flying", "feeding"}):
            return None

        needs = life.needs
        if (needs.get("safety", 1.0) >= self.MAX_SAFETY
                or needs.get("energy", 1.0) >= self.MAX_ENERGY_PRESSURE):
            return None

        life._score_motivations()
        scores = life.motivations
        boredom = needs["boredom"]
        curiosity = needs["curiosity"]

        # A stronger play drive wins over exploration, matching the existing
        # autonomous bubble policy while making the decision inspectable.
        if boredom >= 0.62 and scores.get("play", 0.0) >= 0.34:
            action = "play"
            score = scores["play"]
            reason = "无聊感与玩耍动机同时较高，想追逐一个泡泡。"
            duration = 18.0
        elif curiosity >= 0.78 and boredom >= 0.48:
            action = "explore"
            score = scores["explore"]
            reason = "好奇心较高，想去一个很少探索过的位置看看。"
            duration = 32.0
        else:
            return None

        score = max(0.0, min(1.0, float(score)))
        confidence = max(0.0, min(0.99, 0.55 + score * 0.4))
        return Intention(
            action=action,
            target="novel_location" if action == "explore" else "stationary_bubble",
            reason=reason,
            score=score,
            confidence=confidence,
            duration_s=duration,
        )
