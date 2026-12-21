#!/usr/bin/env python3
"""Reproducible microbenchmarks for the pet render path.

Run from the repository root:

    python3 tools/bench_runtime.py --frames 200

The connectome layer is parity-frozen; the sim measurement is included to
show that its cost is unchanged, not to optimise it.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nervepet.body.fly import Fly
from nervepet.pet.soul import PetSoul
from nervepet.platform.overlay import surface_to_pixbuf
from nervepet.render.pet_renderer import PetRenderer, TILE
from nervepet.simcore.data import load_brain_data
from nervepet.simcore.lif import LIFSim, SpikeBus


def _ms_per_iteration(fn, frames: int) -> float:
    for _ in range(5):
        fn()
    start = time.perf_counter()
    for _ in range(frames):
        fn()
    return (time.perf_counter() - start) / frames * 1000.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=200)
    parser.add_argument("--skin", default="cat")
    args = parser.parse_args()
    fly = Fly(0.0, 0.0)
    soul = PetSoul(profile=None, skin=args.skin)
    renderer = PetRenderer(args.skin, TILE)
    renderer.render(fly, soul)
    surface = renderer.surface

    render_ms = _ms_per_iteration(lambda: renderer.render(fly, soul), args.frames)
    pixbuf_ms = _ms_per_iteration(
        lambda: surface_to_pixbuf(surface, TILE, TILE), args.frames
    )
    combined_ms = _ms_per_iteration(
        lambda: surface_to_pixbuf(renderer.render(fly, soul), TILE, TILE),
        args.frames,
    )
    points, circuit = load_brain_data()
    sim = LIFSim(circuit, spike_bus=SpikeBus(), seed=0)
    for _ in range(100):
        sim.step(16)
    sim_ms = _ms_per_iteration(lambda: sim.step(16), args.frames)

    print(json.dumps({
        "frames": args.frames,
        "skin": args.skin,
        "render_ms": round(render_ms, 2),
        "pixbuf_ms": round(pixbuf_ms, 2),
        "render_plus_pixbuf_ms": round(combined_ms, 2),
        "sim_step_16ms_ms": round(sim_ms, 2),
        "somas": len(points),
        "neurons": circuit.n,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
