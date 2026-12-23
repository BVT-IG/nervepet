"""Command-line entry point for NervePet."""

from __future__ import annotations

import argparse
import sys

USAGE = """nervepet — 神经小宠：一只由真实 FlyWire 连接组驱动的桌面宠物，
可以换装成水豚、熊猫、小龙、蜜蜂、老鼠、猫或狗。"""


def _snapshot_pose(pose: str, fly, soul) -> None:
    """Apply the requested offscreen pose/mood to a fresh pet."""
    from .body.fly import State

    fly.heading = 0.0
    fly.state = State.IDLE
    fly.speed = 0.0
    if pose == "walk":
        fly.state = State.WALKING
        fly.speed = 62.0
        fly.gait_phase = 0.18
    elif pose == "sleep":
        fly.state = State.SLEEPING
        soul._local_mood = 0.7
    elif pose == "happy":
        soul.happy = 1.0
        soul.petted = 1.0
        soul.bubble_text = "今天也在认真陪你哦。"
        soul.bubble_max = 3.0
        soul.bubble_t = 3.0
    elif pose == "play":
        soul.happy = 1.0
        soul.pounce = 0.6
        soul.bubble_text = "抓到泡泡啦！"
        soul.bubble_max = 3.0
        soul.bubble_t = 3.0
    elif pose == "feed":
        fly.state = State.FEEDING
        fly.satiety = 0.5
        soul.happy = 0.8
        soul.bubble_text = "咔嚓咔嚓～"
        soul.bubble_max = 3.0
        soul.bubble_t = 3.0


def _snapshot_canvas(skin: str, surface, path: str) -> None:
    """Put the rendered tile on the warm portrait background and label it."""
    import cairo

    from .pet.skins import get_skin
    from .render.pet_renderer import TILE
    from .render.text import text_image

    out_size = 640
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, out_size, out_size)
    cr = cairo.Context(out)
    bg = cairo.LinearGradient(0, 0, 0, out_size)
    bg.add_color_stop_rgb(0.0, 0.985, 0.955, 0.91)
    bg.add_color_stop_rgb(1.0, 0.94, 0.89, 0.82)
    cr.set_source(bg)
    cr.paint()
    cr.save()
    cr.translate(out_size / 2, out_size / 2)
    cr.scale(out_size / TILE, out_size / TILE)
    cr.translate(-TILE / 2, -TILE / 2)
    cr.set_source_surface(surface, 0, 0)
    cr.paint()
    cr.restore()

    info = get_skin(skin)
    label = text_image(info.name, size=26, color=(70, 50, 40))
    cr.set_source_surface(label.surface, (out_size - label.width) / 2,
                          out_size - label.height - 10)
    cr.paint()
    out.write_to_png(path)
    print(f"snapshot written to {path}")


def _snapshot(path: str, skin: str = "capybara", pose: str = "idle") -> int:
    """Render a large, offscreen portrait of one skin."""
    from .body.fly import Fly
    from .pet.soul import PetSoul
    from .render.pet_renderer import TILE, make_pet_renderer

    fly = Fly(0.0, 0.0)
    soul = PetSoul(profile=None, skin=skin)
    _snapshot_pose(pose, fly, soul)
    renderer = make_pet_renderer(skin, TILE)
    _snapshot_canvas(skin, renderer.render(fly, soul), path)
    return 0


def _brainshot(path: str) -> int:
    """Offscreen brain render — upstream's ``--brainshot``."""
    import numpy as np
    from PIL import Image

    from .render.brain_renderer import BrainRenderer
    from .simcore.data import load_brain_data
    from .simcore.lif import LIFSim, SpikeBus

    points, circuit = load_brain_data()
    bus = SpikeBus()
    sim = LIFSim(circuit, spike_bus=bus, seed=3)
    renderer = BrainRenderer(points, sim, 720, 560)
    renderer.paused = True
    renderer.angle = 0.5
    sim.step(800)
    sim.stimulate(sim.gf, 0.5, 40)
    sim.step(60)
    renderer.drain_spikes()
    rgba = renderer.render(1 / 30)
    Image.fromarray(np.ascontiguousarray(rgba[:, :, :3])).save(path)
    print(f"brainshot written to {path}")
    return 0


def _desktop_command(command: list[str]) -> str:
    return " ".join(_quote_arg(arg) for arg in command)


def _quote_arg(arg: str) -> str:
    if arg and not any(ch in arg for ch in ' \t\n"\'\\'):
        return arg
    return '"' + arg.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nervepet", description=USAGE,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--simtest", action="store_true",
                        help="circuit invariants (GF silence, loom latency, siesta)")
    parser.add_argument("--behaviortest", action="store_true",
                        help="21 sim-to-body checks (17 upstream + 4 treats)")
    parser.add_argument("--pettest", action="store_true",
                        help="headless pet checks: soul, persistence, skins, rendering")
    parser.add_argument("--snapshot", metavar="PNG", help="offscreen pet portrait")
    parser.add_argument("--snapshot-pose", default="idle",
                        choices=["idle", "walk", "sleep", "happy", "feed", "play"],
                        help="pose for --snapshot")
    parser.add_argument("--brainshot", metavar="PNG", help="offscreen brain render")
    parser.add_argument("--monitor", type=int, default=None,
                        help="index of the monitor to live on (see --list-monitors)")
    parser.add_argument("--list-monitors", action="store_true")
    parser.add_argument("--brain", action="store_true",
                        help="open the brain window at startup (hidden by default)")
    parser.add_argument("--no-brain", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--autostart", choices=["on", "off", "status"],
                        help="turn start-at-login on/off, or print its status")
    parser.add_argument("--llm-server", metavar="PATH",
                        help="llama-server executable for the tiny LLM")
    parser.add_argument("--no-llm", action="store_true",
                        help="use only the built-in dialogue bank")
    parser.add_argument("--sugar-modifier", default="ctrl",
                        choices=["ctrl", "shift", "alt", "super", "none"],
                        help="modifier held with right-click to leave a treat (default: ctrl)")
    parser.add_argument("--seed", type=int, default=None,
                        help="seed the simulation for reproducibility")
    parser.add_argument("--no-seed", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--skin", metavar="KEY",
                        default=None,
                        help="wardrobe choice, built-in or custom (default: remembered)")
    parser.add_argument("--name", default=None, help="name for the pet")
    parser.add_argument("--profile", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--reset-profile", action="store_true",
                        help="forget the saved pet before starting (fresh first meeting)")
    parser.add_argument("--version", action="version", version="nervepet 1.3.0")
    return parser


def _handle_autostart(args) -> int | None:
    if not args.autostart:
        return None
    from .platform.autostart import set_enabled, status
    if args.autostart == "status":
        state = status()
        label = "on" if state["enabled"] else "off"
        print(f"autostart: {label}")
        print("entry: " + state["entry"])
        print("command: " + _desktop_command(state["command"]))
        return 0
    want = args.autostart == "on"
    set_enabled(want)
    state = status()
    print(f"autostart: {'on' if state['enabled'] else 'off'}")
    print("entry: " + state["entry"])
    return 0


def _handle_tests(args) -> int | None:
    if args.simtest:
        from .tests.simtest import run
        return run(args.seed if args.seed is not None
                   else (None if args.no_seed else _default_seed("simtest")))
    if args.behaviortest:
        from .tests.behaviortest import run
        return run(args.seed if args.seed is not None
                   else (None if args.no_seed else _default_seed("behaviortest")))
    if args.pettest:
        from .tests.pettest import run
        return run()
    return None


def _handle_offscreen(args) -> int | None:
    if args.snapshot:
        return _snapshot(args.snapshot, skin=args.skin or "capybara",
                         pose=args.snapshot_pose)
    if args.brainshot:
        return _brainshot(args.brainshot)
    return None


def _handle_monitors(args) -> int | None:
    if not args.list_monitors:
        return None
    from .platform.overlay import monitors
    for m in monitors():
        star = " (primary)" if m["primary"] else ""
        print(f"[{m['index']}] {m['name']} {m['width']}x{m['height']} "
              f"at {m['x']},{m['y']}{star}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    args = _build_parser().parse_args(argv)
    for handler in (_handle_autostart, _handle_tests, _handle_offscreen,
                    _handle_monitors):
        result = handler(args)
        if result is not None:
            return result
    return _run_app(args)


def _run_app(args) -> int:
    from .app import NervePet
    from .pet.skins import get_skin

    app = NervePet(monitor_index=args.monitor,
                   show_brain=args.brain and not args.no_brain,
                   seed=args.seed, sugar_modifier=args.sugar_modifier,
                   skin=args.skin, name=args.name, profile_path=args.profile,
                   reset_profile=args.reset_profile,
                   llm_enabled=not args.no_llm,
                   llm_server=args.llm_server)
    print(f"nervepet: {app.data_info}", flush=True)
    print(f"小宠「{app.profile.name}」({get_skin(app.skin_key).name}) "
          f"生活在 [{app.monitor_index}] {app.monitor['name']}", flush=True)
    print("左键摸摸 / 按住拖动 = 抱起它；右键 = 小菜单；托盘 = 换装、手账、喂食、玩泡泡",
          flush=True)
    mod = args.sugar_modifier
    combo = "右键" if mod == "none" else f"{mod}+右键"
    if getattr(app.sugar_grab, "error", None):
        print(f"warning: {app.sugar_grab.error}", flush=True)
    print(f"小饼干：{combo}在光标处放一块（也可以在托盘菜单里放）", flush=True)
    if not app.tray.available:
        print("note: 没有可用的 AppIndicator 托盘 —— 用 Ctrl-C 退出", flush=True)
    try:
        app.run()
    except KeyboardInterrupt:
        print()
    return 0


def _default_seed(which: str) -> int:
    from .tests import behaviortest, simtest
    return simtest.DEFAULT_SEED if which == "simtest" else behaviortest.DEFAULT_SEED


if __name__ == "__main__":
    sys.exit(main())
