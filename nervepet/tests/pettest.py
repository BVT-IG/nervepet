"""Headless checks for the companionship layer and procedural artwork.

The connectome's invariants live in ``simtest`` and ``behaviortest``; these
checks cover what was added on top: persistence, bond/achievements, reactions,
the treat-vs-toy distinction, and that every skin actually draws.

Run with ``./run.sh --pettest``.  No display, no GTK.
"""

from __future__ import annotations

import math
import os
import random
import shutil
import tempfile
from pathlib import Path

import cairo
import numpy as np

from ..body.fly import Fly, State
from ..pet.characters import (
    CharacterError,
    CharacterRegistry,
    get_registry,
    reset_character_registry,
)
from ..pet.particles import ParticleField
from ..pet.profile import ACHIEVEMENT_BY_ID, Profile, ProfileStore, level_info
from ..pet.life import LifeModel
from ..pet.parts import PART_KEYS, default_dna, normalize_dna
from ..pet.skins import MAIN_SKINS, SKIN_ORDER, SKINS, get_skin
from ..pet.soul import LINES, SKIN_LINES, PetSoul
from ..render.pet_renderer import ANCHOR_X, ANCHOR_Y, TILE, Pose, make_pet_renderer
from ..render.text import text_image
from ..world.sugar import SugarField, sense as sugar_sense


def _rgba(surface: cairo.ImageSurface) -> np.ndarray:
    surface.flush()
    h, w = surface.get_height(), surface.get_width()
    buf = np.frombuffer(surface.get_data(), dtype=np.uint8)
    return buf.reshape(h, surface.get_stride() // 4, 4)[:, :w].copy()


def run() -> int:
    failures = 0

    def check(name, fn):
        nonlocal failures
        try:
            ok, detail = fn()
        except Exception as exc:  # a crash is a failed check, not an abort
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        if not ok:
            failures += 1
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    # ---------------------------------------------------------- persistence

    def check_persistence():
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "profile.json")
            store = ProfileStore(path)
            p = Profile.create("capybara", "咕咕")
            p.pettings = 7
            p.add_bond(42.0)
            p.add_memory("一起看了一次日落。", "🌅")
            store.save(p)
            q = store.load()
            if q is None:
                return False, "load returned None"
            ok = (q.name == "咕咕" and q.skin == "capybara" and q.pettings == 7
                  and abs(q.bond - 42.0) < 1e-6
                  and any("日落" in m["text"] for m in q.memories))
            return ok, f"bond={q.bond:.0f} pettings={q.pettings} memories={len(q.memories)}"

    check("profile round-trips through disk", check_persistence)

    def check_roll_day():
        p = Profile.create("capybara")
        p.active_day = "2026-01-02"
        p.days = {"2026-01-02": {"seconds": 125.0, "pet": 2, "treat": 1,
                                 "play": 3, "gf": 0}}
        before = len(p.memories)
        summary = p.roll_day()
        ok = (summary is not None and "被摸了摸 2 次" in summary
              and "追了 3 个泡泡" in summary
              and len(p.memories) == before + 1
              and p.active_day != "2026-01-02")
        return ok, f"summary={summary!r}"

    check("day rollover writes a diary summary", check_roll_day)

    def check_achievements():
        p = Profile.create("capybara")
        p.pettings = 100
        p.treats = 10
        p.plays = 10
        p.gf_spikes = 100
        p.seconds = 3600
        p.bond = 200
        p.night_owl = True
        p.add_time(61.0)
        p.active_day = "2026-01-01"
        p.days["2026-01-01"] = {"seconds": 61.0, "pet": 1, "treat": 0, "play": 0, "gf": 0}
        p.seen_skins = list(MAIN_SKINS)
        new = p.evaluate_achievements()
        ids = {a["id"] for a in new}
        required = {"hello", "pets_100", "treats_10", "plays_10", "gf_1", "gf_100",
                    "hour_1", "level_3", "level_4", "all_skins", "night_owl", "day_2"}
        again = p.evaluate_achievements()
        ok = required <= ids and not again and len(p.unlocked) == len(set(p.unlocked))
        return ok, f"new={len(new)} unlocked={len(p.unlocked)} repeat={len(again)}"

    check("achievements unlock once and cover the milestones", check_achievements)

    def check_levels():
        a = level_info(0.0)
        b = level_info(31.0)
        c = level_info(1000.0)
        ok = (a["level"] == 1 and b["title"] == "熟悉" and c["title"] == "灵魂伴侣"
              and c["progress"] == 1.0 and 0.0 <= b["progress"] <= 1.0)
        return ok, f"{a['title']} -> {b['title']} -> {c['title']}"

    check("bond levels and progress", check_levels)

    # ---------------------------------------------------------- digital life

    def check_life_model():
        life = LifeModel()
        before_social = life.needs["social"]
        before_boredom = life.needs["boredom"]
        before_curiosity = life.needs["curiosity"]
        life.on_pet()
        petted = life.needs["social"] < before_social
        life.update(60.0, State.IDLE, idle_seconds=900.0, typing_level=0.0)
        boredom_grows = life.needs["boredom"] > before_boredom
        curiosity_grows = life.needs["curiosity"] > before_curiosity
        life.on_startle()
        stress_grows = life.emotions["stress"] > 0.06
        before_playfulness = life.personality["playfulness"]
        life.observe_event("play")
        learned_playfulness = life.personality["playfulness"] > before_playfulness
        before_caution = life.personality["caution"]
        life.observe_event("startle", "negative")
        learned_caution = life.personality["caution"] > before_caution
        snapshot = life.snapshot()
        restored = LifeModel(snapshot)
        roundtrip = restored.snapshot() == snapshot
        bounded = all(0.0 <= v <= 1.0 for group in
                      (restored.needs, restored.emotions, restored.personality)
                      for v in group.values())
        malformed = LifeModel({"learning_counts": {"pet": "bad", "play": -4}})
        safe_counts = all(v >= 0 for v in malformed.learning_counts.values())
        return (petted and boredom_grows and curiosity_grows and stress_grows and learned_playfulness
                and learned_caution and roundtrip and bounded and safe_counts), (
            f"social={life.needs['social']:.2f} boredom={life.needs['boredom']:.2f} "
            f"stress={life.emotions['stress']:.2f} learned={learned_playfulness}/{learned_caution} "
            f"roundtrip={roundtrip} safe_counts={safe_counts}"
        )

    def check_autonomous_intent():
        life = LifeModel()
        life.needs["boredom"] = 0.9
        life.needs["curiosity"] = 0.9
        intent = life.autonomous_intent()
        life.needs["safety"] = 0.9
        blocked = life.autonomous_intent()
        return intent in ("play", "explore") and blocked is None, f"intent={intent} safety_gate={blocked is None}"

    check("autonomous intent follows needs and respects safety", check_autonomous_intent)

    def check_missed_autonomous_play():
        soul = PetSoul(profile=None, skin="capybara")
        before = dict(soul.life.personality)
        boredom = soul.life.needs["boredom"]
        frustration = soul.life.emotions["frustration"]
        soul.autonomous_play_missed()
        ok = (soul.life.needs["boredom"] > boredom
              and soul.life.emotions["frustration"] > frustration
              and soul.life.personality["playfulness"] < before["playfulness"]
              and soul._recent_events[-1] == "could not catch a self-started bubble")
        return ok, f"boredom={boredom:.3f}->{soul.life.needs['boredom']:.3f} frustration={frustration:.3f}->{soul.life.emotions['frustration']:.3f}"

    check("missed autonomous play feeds back into needs, affect and personality",
          check_missed_autonomous_play)

    def check_exploration_memory():
        profile = Profile.create("capybara")
        soul = PetSoul(profile=profile, skin="capybara")
        before = soul.life.needs["curiosity"]
        soul.explored(123.0, -45.0)
        entry = profile.memories[-1]
        meta = entry.get("metadata", {})
        ok = (soul.life.learning_counts.get("explore") == 1
              and soul.life.needs["curiosity"] < before
              and meta.get("kind") == "explore"
              and meta.get("position") == "123,-45"
              and soul.bubble_text in LINES["curious"]
              and "discovered a new desktop spot" in soul._recent_events)
        return ok, f"explore_count={soul.life.learning_counts.get('explore')} position={meta.get('position')} curiosity={before:.2f}->{soul.life.needs['curiosity']:.2f}"

    check("exploration success creates a spatial episodic memory",
          check_exploration_memory)

    def check_motivation_planner():
        from ..pet.motivation import Intention, MotivationPlanner
        life = LifeModel()
        life.needs["boredom"] = 0.92
        life.needs["curiosity"] = 0.88
        planner = MotivationPlanner()
        plan = planner.choose(life, idle_seconds=90.0, body_state=State.IDLE)
        short_idle = planner.choose(life, idle_seconds=10.0)
        sleeping = planner.choose(life, idle_seconds=90.0, body_state=State.SLEEPING)
        carried = planner.choose(life, idle_seconds=90.0, carried=True)
        no_target = planner.choose(life, idle_seconds=90.0, target_available=False)
        life.needs["safety"] = 0.9
        unsafe = planner.choose(life, idle_seconds=90.0)
        valid = (isinstance(plan, Intention) and plan.action == "play"
                 and plan.target == "stationary_bubble"
                 and 0.0 <= plan.score <= 1.0
                 and 0.0 <= plan.confidence <= 0.99
                 and plan.duration_s > 0.0)
        gated = all(x is None for x in
                    (short_idle, sleeping, carried, no_target, unsafe))
        # The legacy string API remains stable for the app's current caller.
        life.needs["safety"] = 0.0
        legacy = life.autonomous_intent() == "play"
        return valid and gated and legacy, (
            f"plan={getattr(plan, 'action', None)} score={getattr(plan, 'score', 0):.2f} "
            f"confidence={getattr(plan, 'confidence', 0):.2f} gates={gated} legacy={legacy}"
        )

    check("motivation planner returns bounded intentions and enforces safety gates",
          check_motivation_planner)

    def check_spatially_novel_exploration():
        from ..pet.motivation import MotivationPlanner, select_novel_location
        planner = MotivationPlanner()
        life = LifeModel()
        life.needs.update(curiosity=0.9, boredom=0.55)
        plan = planner.choose(life, idle_seconds=90.0, body_state=State.IDLE)
        first = select_novel_location((0.0, 0.0), (1000.0, 600.0))
        next_point = select_novel_location(
            (0.0, 0.0), (1000.0, 600.0),
            [(-452.0, 0.0), (0.0, -252.0), (0.0, 252.0)],
        )
        ok = (plan is not None and plan.action == "explore"
              and plan.target == "novel_location" and plan.duration_s == 32.0
              and math.hypot(*first) >= 400.0
              and next_point == (452.0, 0.0))
        return ok, f"plan={getattr(plan, 'target', None)} first={first} next={next_point}"

    check("exploration selects a least-visited spatial waypoint",
          check_spatially_novel_exploration)

    check("needs, affect and personality state evolve and round-trip", check_life_model)

    def check_long_run_life_stability():
        def simulate():
            life = LifeModel()
            states = (State.IDLE, State.WALKING, State.SLEEPING, State.FEEDING)
            for second in range(6 * 60 * 60):
                state = states[(second // 900) % len(states)]
                if second % 1800 == 0:
                    life.on_pet()
                if second % 3600 == 0:
                    life.on_feed()
                if second % 2400 == 0:
                    life.observe_event("play")
                if second % 5400 == 0:
                    life.on_startle()
                typing = 0.8 if second % 600 < 45 else 0.0
                carried = second % 3600 < 90
                life.update(
                    1.0, state,
                    idle_seconds=1200.0 if state == State.IDLE else 0.0,
                    typing_level=typing,
                    satiety=0.85 if state == State.FEEDING else 0.0,
                    carried=carried,
                )
            return life

        first, replay = simulate(), simulate()
        groups = (first.needs, first.emotions, first.personality)
        bounded = all(math.isfinite(v) and 0.0 <= v <= 1.0
                      for group in groups for v in group.values())
        deterministic = first.snapshot() == replay.snapshot()
        restored = LifeModel(first.snapshot()).snapshot() == first.snapshot()

        curious, reserved = LifeModel(), LifeModel()
        curious.personality.update(curiosity=0.9, playfulness=0.2)
        reserved.personality.update(curiosity=0.2, playfulness=0.9)
        for life in (curious, reserved):
            life.needs.update(curiosity=0.85, boredom=0.8)
            life._score_motivations()
        distinct = (curious.motivations["explore"] > reserved.motivations["explore"]
                    and reserved.motivations["play"] > curious.motivations["play"])
        ok = bounded and deterministic and restored and distinct
        return ok, (
            f"6h bounded={bounded} replay={deterministic} restore={restored} "
            f"personality_separation={distinct}"
        )

    check("six-hour life simulation stays bounded, reproducible and personality-distinct",
          check_long_run_life_stability)

    def check_life_persistence():
        with tempfile.TemporaryDirectory() as d:
            store = ProfileStore(os.path.join(d, "profile.json"))
            profile = Profile.create("capybara")
            life = LifeModel(profile.life_state)
            life.on_feed()
            life.update(2.0, State.FEEDING, satiety=0.8)
            profile.life_state = life.snapshot()
            profile.add_memory("第一次成功进食。", "🍪", metadata={
                "kind": "feed", "importance": 0.7, "context": "feeding",
                "outcome": "positive", "needs": life.needs,
                "emotions": life.emotions, "personality": life.personality,
                "learning_count": 1,
            })
            store.save(profile)
            loaded = store.load()
            ok = (loaded is not None and loaded.life_state == profile.life_state
                  and loaded.memories[-1].get("metadata", {}).get("kind") == "feed"
                  and loaded.memories[-1].get("metadata", {}).get("learning_count") == 1)
            return ok, f"life_state and episodic metadata persisted={ok}"

    check("digital life state persists in the existing profile", check_life_persistence)

    # --------------------------------------------------------------- soul

    def check_soul_reactions():
        p = Profile.create("capybara")
        soul = PetSoul(p)
        fly = Fly(0.0, 0.0)
        fly.state = State.IDLE
        soul.pet()
        soul.fed()
        soul.pounced()
        soul.on_startle()
        initial = (p.pettings, p.treats, p.plays, p.pounces)
        # feeding is detected from the body state too
        fly.state = State.FEEDING
        soul.tick(1.0 / 60.0, fly)
        later = (p.pettings, p.treats, p.plays, p.pounces)
        episode_kinds = {m.get("metadata", {}).get("kind") for m in p.memories}
        learned = (soul.life.learning_counts["pet"] == 1
                   and soul.life.learning_counts["feed"] == 2
                   and soul.life.learning_counts["play"] == 1
                   and soul.life.learning_counts["startle"] == 1)
        ok = (initial == (1, 1, 1, 1) and later == (1, 2, 1, 1)
              and p.bond > 0 and p.mood != 0.65 and soul.bubble_text != ""
              and {"pet", "feed", "play", "startle"} <= episode_kinds and learned)
        return ok, f"counts={later} episodes={sorted(str(x) for x in episode_kinds)} learned={learned}"

    check("pet / feed / play reactions update the soul", check_soul_reactions)

    def check_pet_throttle_life():
        p = Profile.create("capybara")
        soul = PetSoul(p)
        before = (p.pettings, soul.life.needs["social"],
                  soul.life.emotions["valence"], soul.life.learning_counts["pet"])
        for _ in range(30):
            soul.pet()
        after = (p.pettings, soul.life.needs["social"],
                 soul.life.emotions["valence"], soul.life.learning_counts["pet"])
        ok = (after[0] == 1 and abs(after[1] - (before[1] - 0.22)) < 1e-9
              and abs(after[2] - (before[2] + 0.13)) < 1e-9
              and after[3] == 1)
        return ok, (f"pettings={after[0]}, social={after[1]:.2f}, "
                    f"valence={after[2]:.2f}, learned={after[3]}")

    check("rapid petting cannot bypass the life-state throttle",
          check_pet_throttle_life)

    def check_companion_soul():
        soul = PetSoul(profile=None, skin="capybara")
        fly = Fly(0.0, 0.0)
        soul.pet()
        soul.fed()
        soul.pounced()
        ok = soul.mood > 0.65 and soul.bond > 0 and soul.name == "咕咕"
        return ok, f"local mood={soul.mood:.2f} bond={soul.bond:.1f}"

    check("soul works without a persistent profile", check_companion_soul)

    def check_skin_switch_achieves():
        p = Profile.create("capybara")
        soul = PetSoul(p)
        for key in list(MAIN_SKINS) + ["capybara"]:
            soul.set_skin(key)
        ok = ("all_skins" in p.unlocked and p.skin == "capybara"
              and len(p.seen_skins) >= len(MAIN_SKINS)
              and soul.skin.key == "capybara")
        return ok, f"skin={p.skin} seen={p.seen_skins} unlocked={len(p.unlocked)}"

    check("wardrobe switch remembers seen skins and unlocks the badge", check_skin_switch_achieves)

    def check_particles():
        pf = ParticleField()
        pf.hearts(count=4)
        pf.notes(count=2)
        pf.zzz()
        n0 = len(pf.items)
        particle_list = pf.items
        pf.update(0.1)
        n1 = len(pf.items)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 200)
        cr = cairo.Context(surf)
        pf.draw(cr)
        alive = n1 > 0 and n1 <= n0
        ok = alive and n0 >= 7 and pf.items is particle_list
        return ok, f"particles {n0} -> {n1}; list_reused={pf.items is particle_list}"

    check("particle field spawns, ages and draws", check_particles)

    # --------------------------------------------------------------- world

    def check_treat_vs_toy():
        field = SugarField()
        toy = field.add_toy(100.0, 0.0)
        drop_list = field.drops
        sensed_toy = sugar_sense(field, 0.0, 0.0, 0.0, 0.0)
        toy_contact = field.contact(100.0, 0.0)
        treat = field.add(0.0, 0.0, kind="treat")
        sensed_both = sugar_sense(field, 0.0, 0.0, 0.0, 0.0)
        field2 = SugarField()
        t2 = field2.add(100.0, 0.0)
        treat_contact = field2.contact(100.0, 0.0)
        field_treat = field2.contact(100.0, 0.0)
        # Tick compacts in place, preserving external references to the field.
        field.tick(0.1)
        reused = field.drops is drop_list
        # The fused sensing pass must match the public component queries.
        smell = field.concentration_at(0.0, 0.0)
        contact = field.contact(0.0, 0.0)
        vx, vy, mag = field.attractant_vector(0.0, 0.0)
        sensed = sugar_sense(field, 0.0, 0.0, 0.0, 0.0)
        bearing = math.atan2(vy, vx)
        shaped = math.copysign(abs(bearing / math.pi) ** 0.6, bearing / math.pi) if mag > 0 else 0.0
        expected_left = min(1.0, mag * max(0.0, shaped))
        expected_right = min(1.0, mag * max(0.0, -shaped))
        expected_appetite = min(1.0, mag * (0.4 + 0.6 * max(0.0, math.cos(bearing))))
        equivalent = (abs(sensed.smell - smell) < 1e-12
                      and sensed.contact is contact
                      and abs(sensed.steer_left - expected_left) < 1e-12
                      and abs(sensed.steer_right - expected_right) < 1e-12
                      and abs(sensed.appetite - expected_appetite) < 1e-12)
        ok = (not toy.edible and toy_contact is None
              and sensed_toy.smell > 0 and sensed_toy.contact is None
              and sensed_both.smell > 0 and field_treat is t2
              and reused and equivalent)
        return ok, (f"toy smell={sensed_toy.smell:.3f}, fused_equivalent={equivalent}, "
                    f"list_reused={reused}")

    check("toys attract via the odour field but are not edible", check_treat_vs_toy)

    def check_text():
        t = text_image("你好呀，今天也要开心。", size=14, max_width=120)
        arr = _rgba(t.surface)
        opaque = int((arr[..., 3] > 0).sum())
        ok = t.width > 20 and t.height > 10 and opaque > 40
        return ok, f"{t.width}x{t.height}, {opaque} text pixels"

    check("CJK speech-bubble text renders through Pillow", check_text)

    # ------------------------------------------------------------- artwork

    def render_skin(skin, state=State.IDLE, pose=None, bubble=False):
        fly = Fly(0.0, 0.0)
        fly.state = state
        fly.heading = 0.0
        soul = PetSoul(profile=None, skin=skin)
        if pose:
            for k, v in pose.items():
                setattr(soul, k, v)
        if bubble:
            soul.talk("你好呀，我是新朋友。", seconds=3.0, force=True)
        renderer = make_pet_renderer(skin, TILE)
        surf = renderer.render(fly, soul)
        return _rgba(surf), renderer

    def check_skins_render():
        hashes = {}
        details = []
        for skin in SKIN_ORDER:
            arr, renderer = render_skin(skin)
            opaque = int((arr[..., 3] > 0).sum())
            hashes[skin] = hash(arr.tobytes())
            cx, cy, rx, ry = renderer.input_ellipse()
            inside = (0 <= cx - rx and cx + rx <= TILE and 0 <= cy - ry and cy + ry <= TILE)
            details.append(f"{skin}:{opaque}px")
            if opaque < 1200 or not inside:
                return False, f"{skin} opaque={opaque} hit_inside={inside}"
        distinct = len(set(hashes.values()))
        return distinct == len(SKIN_ORDER), " ".join(details) + f" distinct={distinct}"

    check("both built-in skins draw distinct artwork with a hit ellipse", check_skins_render)

    def check_states_render():
        results = []
        for skin in SKIN_ORDER:
            fly = Fly(0.0, 0.0)
            soul = PetSoul(profile=None, skin=skin)
            renderer = make_pet_renderer(skin, TILE)
            hashes = set()
            for state in (State.IDLE, State.WALKING, State.SLEEPING,
                          State.FEEDING, State.FLYING):
                fly.state = state
                fly.speed = 60.0 if state is State.WALKING else 0.0
                fly.alt = 0.5 if state is State.FLYING else 0.0
                fly.gait_phase = 0.2
                arr = _rgba(renderer.render(fly, soul))
                hashes.add(hash(arr.tobytes()))
            need = 3 if skin == "fly" else 4
            results.append(f"{skin}:{len(hashes)}")
            if len(hashes) < need:
                return False, f"{skin} produced only {len(hashes)} distinct state frames"
        return True, "distinct states " + " ".join(results)

    check("state changes visibly animate every skin", check_states_render)

    def check_personality_microanimation():
        fly = Fly(0.0, 0.0)
        fly.state = State.IDLE
        fly.speed = 0.0
        fly.time = 2.4
        soul = PetSoul(profile=None, skin="capybara")
        calm = Pose(fly, soul)
        soul.life.personality["curiosity"] = 0.95
        soul.life.personality["playfulness"] = 0.95
        lively = Pose(fly, soul)
        return (abs(lively.tilt - calm.tilt) > 0.005
                and lively.bounce < calm.bounce
                and abs(lively.breath) <= 1.0), (
                    f"tilt={calm.tilt:.4f}->{lively.tilt:.4f} "
                    f"bounce={calm.bounce:.3f}->{lively.bounce:.3f}"
                )

    check("idle micro-animation reflects the pet's learned personality",
          check_personality_microanimation)

    def check_bubble_above():
        arr0, _ = render_skin("capybara", bubble=False)
        arr1, _ = render_skin("capybara", bubble=True)
        top0 = int((arr0[:70, :, 3] > 0).sum())
        top1 = int((arr1[:70, :, 3] > 0).sum())
        return top1 > top0 + 100, f"top pixels {top0} -> {top1}"

    check("speech bubble is drawn above the pet", check_bubble_above)

    def check_happy_face():
        idle, _ = render_skin("capybara", pose={"happy": 0.0, "petted": 0.0})
        happy, _ = render_skin("capybara", pose={"happy": 1.0, "petted": 1.0})
        diff = int((np.abs(idle.astype(int) - happy.astype(int)).sum(axis=2) > 30).sum())
        return diff > 150, f"{diff} changed pixels"

    check("petting changes the face/pose", check_happy_face)

    def check_renderer_factory():
        ok = True
        for skin in SKIN_ORDER:
            r = make_pet_renderer(skin, TILE)
            if r.skin.key != skin:
                ok = False
        return ok, "factory returns the requested skin"

    check("renderer factory covers the wardrobe", check_renderer_factory)

    # ------------------------------------------------------ dialogue / soul

    def check_dialogue_bank():
        total = sum(len(v) for v in LINES.values())
        missing = [g for g in (
            "rest", "miss", "longing", "friend", "chase", "bye", "pop",
            "cookie", "sleeping", "pounce",
        ) if g not in LINES]
        soul = PetSoul(profile=None, skin="capybara")
        neural = soul._neural_line({"loom": 90.0, "pop": 10.0, "tempo": 1.0})
        low = soul._neural_line({"pop": 1.0, "tempo": 1.0})
        hot = soul._neural_line({"pop": 5.0, "tempo": 1.4})
        ok = (len(LINES) >= 25 and total >= 180 and not missing
              and all(len(v) >= 2 for v in LINES.values())
              and all(len(v) >= 4 for v in SKIN_LINES.values())
              and set(SKIN_LINES) == set(SKINS)
              and "LC4" in neural and "省电" in low
              and any(w in hot for w in ("CPU", "温度", "热", "体温")))
        return ok, f"{len(LINES)} groups / {total} lines; neural={neural!r}"

    check("dialogue bank has memes, missing-you tiers and neural lines", check_dialogue_bank)

    def check_sleep_talk():
        soul = PetSoul(profile=None, skin="capybara")
        fly = Fly(0.0, 0.0)
        fly.state = State.SLEEPING
        soul._sleep_chatter = 0.0
        soul.tick(0.01, fly)
        return soul.bubble_text in LINES["sleeping"], f"line={soul.bubble_text!r}"

    check("sleeping pets occasionally dream-talk", check_sleep_talk)

    def check_neural_visuals():
        neural = {
            "pop": 18.0, "loom": 60.0, "dna_l": 24.0, "dna_r": 2.0,
            "fwd": 12.0, "groom": 3.0, "escw": 4.0, "tempo": 1.0,
        }
        diffs = []
        ring_diffs = []
        for skin in SKIN_ORDER:
            fly = Fly(0.0, 0.0)
            fly.heading = 0.0
            fly.state = State.WALKING
            fly.speed = 60.0
            fly.gait_phase = 0.2
            soul = PetSoul(profile=None, skin=skin)
            renderer = make_pet_renderer(skin, TILE)
            base = _rgba(renderer.render(fly, soul))
            # Continuous neural telemetry must not alter the picture at all.
            active = _rgba(renderer.render(fly, soul, neural=neural))
            d = int((np.abs(base.astype(int) - active.astype(int)).sum(axis=2) > 24).sum())
            diffs.append(f"{skin}:{d}")
            if d != 0:
                return False, "continuous neural visuals leaked: " + " ".join(diffs)
            # A giant-fibre startle may draw the transient electric ring.
            soul.startled = 0.45
            ring = _rgba(renderer.render(fly, soul))
            rd = int((np.abs(base.astype(int) - ring.astype(int)).sum(axis=2) > 24).sum())
            ring_diffs.append(f"{skin}:{rd}")
            if rd < 80:
                return False, "GF ring missing: " + " ".join(ring_diffs)
        fly = Fly(0.0, 0.0)
        soul = PetSoul(profile=None, skin="capybara")
        pose = Pose(fly, soul, neural)
        ok = (pose.startle == 0.0 and not hasattr(pose, "neural_tilt")
              and not hasattr(pose, "stride") and not hasattr(pose, "pupil_norm"))
        return ok, "continuous=" + " ".join(diffs) + " ring=" + " ".join(ring_diffs)

    check("no continuous neural aura/shake; GF draw transient electric ring",
          check_neural_visuals)

    def check_llm_reply_filter():
        from ..pet.llm import clean_free_reply
        cases = [
            ("“[happy:low] hello”", "hello"),
            ("<think>想一想</think>I am a bee.", "I am a bee."),
            ("事件：主人摸了摸你。说一句撒娇的话。", ""),
            ("我是AI助手，不能摸。", ""),
            ("I am an AI assistant.", ""),
            ("Say one short thing.", ""),
            ("I am a tiny bee. I am a tiny bee.", ""),
            ("<|mood:happy|> woof!", "woof!"),
            ("</intl> hello", "hello"),
            ("", ""),
        ]
        for raw, want in cases:
            got = clean_free_reply(raw)
            if got != want:
                return False, f"{raw!r} -> {got!r}, want {want!r}"
        if clean_free_reply("hello", ("hello",)) != "":
            return False, "recent-line avoidance was not applied"
        return True, "mood tags, prompt echoes, AI self-reference and repeated sentences filtered"

    check("LLM reply filter allows free speech but rejects artifacts",
          check_llm_reply_filter)

    def check_tiny_pet_text_sampling():
        from ..pet.llm import LLMClient, LLMRequest
        with tempfile.NamedTemporaryFile(suffix="LoafLM-10M-F32.gguf") as f:
            client = LLMClient(model_path=f.name)
            req = LLMRequest(system="ignored by free models", user="say something odd",
                             fallback="嗯？")
            payload = client._payload(req)
        ok = (payload["max_tokens"] <= 40
              and payload["temperature"] >= 1.0
              and payload["top_p"] >= 0.97
              and payload["repeat_penalty"] < 1.15
              and payload["stop"] == ["\n"]
              and len(payload["messages"]) == 1
              and payload["messages"][0]["content"] == "say something odd")
        return ok, f"tokens={payload['max_tokens']} temp={payload['temperature']} top_p={payload['top_p']} stop={payload['stop']}"

    check("tiny pet text favors playful expressive sampling within a small token budget",
          check_tiny_pet_text_sampling)

    def check_compact_personality_grounding():
        soul = PetSoul(profile=None, skin="capybara")

        class TinyModel:
            is_bee = False
            is_loaf = True

        soul.llm = TinyModel()
        soul.life.personality.update(curiosity=0.9, playfulness=0.8)
        soul.life.emotions.update(stress=0.8, frustration=0.1, valence=0.2)
        old_choice = random.choice
        try:
            random.choice = lambda seq: seq[0]
            uneasy = soul._llm_user_prompt("idle", "fallback")
            soul.life.personality.update(curiosity=0.1, persistence=0.95)
            soul.life.emotions.update(stress=0.1, valence=0.8)
            happy = soul._llm_user_prompt("idle", "fallback")
        finally:
            random.choice = old_choice
        ok = ("temperament: curious; mood: uneasy." in uneasy
              and "temperament: stubborn; mood: happy." in happy)
        return ok, f"uneasy={uneasy[:72]!r} happy={happy[:72]!r}"

    check("tiny-model prompts carry a compact, current personality and mood cue",
          check_compact_personality_grounding)

    def check_body_note():
        soul = PetSoul(profile=None, skin="capybara")
        soul.pet()
        soul.fed()
        soul.on_startle()
        events = soul._recent_events
        if not (any("petted" in e for e in events)
                and any("cookie" in e for e in events)
                and any("giant-fibre" in e for e in events)):
            return False, f"events={events}"
        soul._neural = {}
        soul._state = "idle"
        class Dummy:
            is_bee = True
        soul.llm = Dummy()
        old_random, old_choice = random.random, random.choice
        try:
            random.random = lambda: 0.0
            random.choice = lambda seq: seq[-1]
            prompt = soul._llm_user_prompt("idle", "fallback")
        finally:
            random.random, random.choice = old_random, old_choice
        ok = "body note" in prompt and "petted" in prompt
        return ok, f"prompt={prompt!r}"

    check("AI body note mentions recent body events", check_body_note)

    def check_loaf_model():
        from ..pet.llm import LLMClient, clean_free_reply
        with tempfile.NamedTemporaryFile(suffix="LoafLM-10M-F32.gguf") as f:
            client = LLMClient(model_path=f.name)
            if not (client.is_loaf and client.is_free
                    and client.short_name == "LoafLM-10M"):
                return False, f"loaf detection failed: {client.short_name}"
            if clean_free_reply("loaf: hello") != "hello":
                return False, "loaf role prefix was not stripped"
        soul = PetSoul(profile=None, skin="capybara")
        class DummyLoaf:
            is_bee = False
            is_loaf = True
        soul.llm = DummyLoaf()
        old_random, old_choice = random.random, random.choice
        try:
            random.random = lambda: 0.9
            random.choice = lambda seq: seq[-1]
            prompt = soul._llm_user_prompt("idle", "fallback")
        finally:
            random.random, random.choice = old_random, old_choice
        if not any(x in prompt for x in ("throne", "complain about something imaginary")):
            return False, f"loaf prompt={prompt!r}"
        return True, f"short_name={client.short_name}; prompt={prompt!r}"

    check("LoafLM model name, role prefix and cat prompt are wired",
          check_loaf_model)

    def check_databricks_model():
        from ..pet.llm import LLMClient
        from ..pet import llm as llm_mod
        with tempfile.NamedTemporaryFile(
                suffix="distilgpt2-finetuned-databricks.Q4_K_M.gguf") as f:
            client = LLMClient(model_path=f.name)
            old_candidates = llm_mod._MODEL_CANDIDATES
            llm_mod._MODEL_CANDIDATES = (f.name,)
            try:
                for key in ("databricks", "distilgpt2"):
                    resolved = llm_mod.find_model_named(key)
                    if resolved is None or resolved.name != Path(f.name).name:
                        return False, f"{key} did not resolve to the Databricks file"
            finally:
                llm_mod._MODEL_CANDIDATES = old_candidates
            ok = (client.is_databricks and client.is_free
                  and not client.is_loaf and not client.is_bee
                  and client.short_name == "DistilGPT2-82M"
                  and client.context == 1024)
            if not ok:
                return False, (f"databricks detection failed: profile={client.prompt_profile} "
                               f"short={client.short_name} context={client.context}")
        soul = PetSoul(profile=None, skin="capybara")
        class DummyDatabricks:
            is_bee = False
            is_loaf = False
            is_databricks = True
        soul.llm = DummyDatabricks()
        old_random, old_choice = random.random, random.choice
        try:
            random.random = lambda: 0.9
            random.choice = lambda seq: seq[-1]
            prompt = soul._llm_user_prompt("idle", "fallback")
        finally:
            random.random, random.choice = old_random, old_choice
        if not prompt.startswith("temperament:"):
            return False, f"databricks prompt missing cue: {prompt!r}"
        return True, f"short_name={client.short_name}; context={client.context}; prompt={prompt[:70]!r}"

    check("DistilGPT2-82M is selectable and gets the compact pet prompt",
          check_databricks_model)

    def check_pythia_model():
        from ..pet.llm import LLMClient
        with tempfile.NamedTemporaryFile(suffix="pythia-70m-Q8_0.gguf") as f:
            client = LLMClient(model_path=f.name)
            ok = (client.is_pythia and client.is_free
                  and not client.is_loaf and not client.is_bee
                  and not client.is_databricks
                  and client.short_name == "Pythia-70M"
                  and client.context == 2048)
            if not ok:
                return False, (f"pythia detection failed: profile={client.prompt_profile} "
                               f"short={client.short_name} context={client.context}")
        soul = PetSoul(profile=None, skin="capybara")
        class DummyPythia:
            is_bee = False
            is_loaf = False
            is_databricks = False
            is_pythia = True
        soul.llm = DummyPythia()
        old_random, old_choice = random.random, random.choice
        try:
            random.random = lambda: 0.9
            random.choice = lambda seq: seq[-1]
            prompt = soul._llm_user_prompt("idle", "fallback")
        finally:
            random.random, random.choice = old_random, old_choice
        if not prompt.startswith("temperament:"):
            return False, f"pythia prompt missing cue: {prompt!r}"
        return True, f"short_name={client.short_name}; context={client.context}; prompt={prompt[:70]!r}"

    check("Pythia-70M is selectable and gets the compact pet prompt",
          check_pythia_model)

    # ------------------------------------------------- character studio data

    def check_character_registry():
        with tempfile.TemporaryDirectory() as d:
            registry = CharacterRegistry(d, recovery_max_items=3)
            dna = default_dna()
            dna.update(body="angular", wings="bat", eyes="spiral", tail="spike",
                       accessory="crown", body_width=1.15, eye_size=1.3)
            dna["colors"]["fur"] = (0.2, 0.3, 0.9)
            skin = registry.create_custom("蓝猫", dna, "一只有点蓝的怪猫。")
            if not (skin.key.startswith("custom-") and registry.get(skin.key).name == "蓝猫"
                    and skin.dna["wings"] == "bat" and skin.dna["body"] == "angular"
                    and abs(skin.dna["eye_size"] - 1.3) < 1e-6):
                return False, f"create failed: {skin}"
            fly = Fly(0.0, 0.0)
            custom = _rgba(make_pet_renderer(skin, TILE).render(fly, PetSoul(profile=None, skin="capybara")))
            normal = _rgba(make_pet_renderer("capybara", TILE).render(fly, PetSoul(profile=None, skin="capybara")))
            if (np.abs(custom.astype(int) - normal.astype(int)).sum(axis=2) > 20).sum() < 100:
                return False, "custom parts did not change the drawing"
            try:
                registry.hide_builtin("fly")
                return False, "fly was hideable"
            except CharacterError:
                pass
            registry.hide_builtin("capybara")
            if not registry.is_hidden("capybara") or "capybara" in registry.visible_order():
                return False, "hidden built-in still visible"
            registry.restore_builtin("capybara")
            item = registry.delete_custom(skin.key)
            if item is None or (registry.user_dir / skin.key).exists() or len(registry.recovery_items()) != 1:
                return False, f"delete did not move to recovery: {item}"
            restored = registry.restore_recovery(item.rid)
            if restored.name != "蓝猫" or registry.recovery_items():
                return False, "restore failed"
            for i in range(5):
                extra = registry.create_custom(f"角色{i}", default_dna())
                registry.delete_custom(extra.key)
            if len(registry.recovery_items()) != 3:
                return False, f"recovery cap not enforced: {len(registry.recovery_items())}"
            registry.clear_recovery()
            return len(registry.recovery_items()) == 0, "parts DNA, hide/restore, move/restore and capped recovery work"

    check("characters support editable parts, hidden built-ins and a bounded recovery station",
          check_character_registry)

    def check_parts_render():
        from ..pet.characters import build_custom_skin
        fly = Fly(0.0, 0.0)
        total = 0
        for field, mapping in PART_KEYS.items():
            for value in mapping:
                dna = default_dna()
                dna[field] = value
                skin = build_custom_skin(key="custom-part", name="零件", dna=dna)
                arr = _rgba(make_pet_renderer(skin, TILE).render(
                    fly, PetSoul(profile=None, skin="capybara")))
                if int((arr[..., 3] > 0).sum()) < 300:
                    return False, f"{field}={value} rendered almost nothing"
                total += 1
        return True, f"{total} part variants render"

    check("every modular part variant renders", check_parts_render)

    def check_character_migration():
        with tempfile.TemporaryDirectory() as d:
            user = os.path.join(d, "user", "custom-old")
            os.makedirs(user)
            old = {
                "version": 1, "key": "custom-old", "name": "旧猫",
                "base": "cat", "tagline": "旧的猫。",
                "dna": {
                    "fur": [0.2, 0.3, 0.9], "light": [0.4, 0.5, 0.95],
                    "belly": [0.9, 0.9, 0.9], "muzzle": [0.9, 0.9, 0.9],
                    "outline": [0.1, 0.1, 0.1], "iris": [0.3, 0.2, 0.1],
                    "nose": [0.1, 0.1, 0.1], "leg_color": [0.2, 0.2, 0.2],
                    "pad": [0.9, 0.6, 0.6], "ears": "cat", "tail": "cat",
                    "extras": "scarf", "pattern": "stripes", "scale": 0.9,
                    "wings": False, "eye_size": 1.2, "blush": 1.0,
                    "body_width": 1.0, "body_height": 1.0,
                },
            }
            with open(os.path.join(user, "character.json"), "w", encoding="utf-8") as handle:
                import json
                json.dump(old, handle, ensure_ascii=False)
            registry = CharacterRegistry(d)
            skin = registry.get("custom-old")
            if skin is None or skin.dna.get("version") != 2:
                return False, f"old character did not migrate: {skin}"
            if (skin.dna["head"] != "cat" or skin.dna["tail"] != "cat"
                    or skin.dna["accessory"] != "scarf" or skin.dna["wings"] != "none"):
                return False, f"migration lost parts: {skin.dna}"
            make_pet_renderer(skin, TILE).render(
                Fly(0.0, 0.0), PetSoul(profile=None, skin="capybara"))
            return True, "v1 species character -> v2 part character"

    check("old species-based custom characters migrate automatically",
          check_character_migration)

    def check_custom_lines():
        old = os.environ.get("NERVEPET_CHARACTERS")
        with tempfile.TemporaryDirectory() as d:
            os.environ["NERVEPET_CHARACTERS"] = d
            reset_character_registry()
            try:
                registry = get_registry()
                dna = default_dna()
                dna["lines"] = ["专属一", "专属二"]
                skin = registry.create_custom("台词宠", dna)
                soul = PetSoul(profile=None, skin=skin.key)
                random.seed(20261221)
                picks = {soul._pick("treat") for _ in range(800)}
                if not {"专属一", "专属二"} <= picks:
                    return False, f"custom lines missing from combined pool: {picks}"
                if not (set(LINES["treat"]) & picks):
                    return False, f"global fixed lines became unreachable: {picks}"
                dna2 = dict(skin.dna)
                dna2["lines"] = ["新专属"]
                registry.update_custom(skin.key, "台词宠", dna2)
                picks = {soul._pick("treat") for _ in range(800)}
                if "新专属" not in picks:
                    return False, "saved lines did not take effect immediately"
                if not (set(LINES["treat"]) & picks):
                    return False, "updated custom pool replaced global lines"
                dna3 = dict(dna2)
                dna3["lines"] = []
                registry.update_custom(skin.key, "台词宠", dna3)
                if soul._pick("treat") not in LINES["treat"]:
                    return False, "empty custom pool did not fall back to LINES"
                builtin = PetSoul(profile=None, skin="capybara")
                if builtin._pick("idle") == "新专属":
                    return False, "custom lines leaked into a built-in character"
                clean = normalize_dna({"lines": ["a", "a", "", "x" * 200]})
                if clean["lines"] != ["a", "x" * 90]:
                    return False, f"line normalization wrong: {clean['lines']}"
                return True, "flat pool adds to global lines, stays reachable and bounded"
            finally:
                reset_character_registry()
                if old is None:
                    os.environ.pop("NERVEPET_CHARACTERS", None)
                else:
                    os.environ["NERVEPET_CHARACTERS"] = old

    check("custom characters get one flat dialogue pool in the same fixed slot",
          check_custom_lines)

    def check_character_profile():
        old = os.environ.get("NERVEPET_CHARACTERS")
        with tempfile.TemporaryDirectory() as d:
            os.environ["NERVEPET_CHARACTERS"] = d
            reset_character_registry()
            try:
                registry = get_registry()
                skin = registry.create_custom("蓝猫", default_dna())
                profile = Profile.create(skin.key, "蓝猫")
                if profile.skin != skin.key or get_skin(profile.skin).name != "蓝猫":
                    return False, f"profile did not adopt custom skin: {profile.skin}"
                registry.delete_custom(skin.key)
                again = Profile.from_dict(profile.to_dict())
                if again.skin != "capybara":
                    return False, f"deleted custom skin did not fall back: {again.skin}"
                return True, f"custom profile -> {profile.skin}; after delete -> {again.skin}"
            finally:
                reset_character_registry()
                if old is None:
                    os.environ.pop("NERVEPET_CHARACTERS", None)
                else:
                    os.environ["NERVEPET_CHARACTERS"] = old

    check("profiles validate custom characters and fall back after deletion",
          check_character_profile)

    print("ALL PET TESTS PASS" if failures == 0 else f"{failures} FAILURES")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(run())
