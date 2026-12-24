"""Application wiring: the render loop, the senses, and the overlay windows.

The connectome simulation and the ``Fly`` state machine are still the engine
(and still covered by the upstream behaviour tests).  Everything around them is
now a pet: three procedural skins, a persistent soul with bond/mood/memories,
click-to-pet, drag-to-carry, treats, a cursor-following play bubble, a journal
window with live neural telemetry, and a tray menu that can switch wardrobes.

Upstream splits work across SceneKit's render thread and the AppKit main thread,
with a lock and a pending-action queue between them. Here everything runs on
the single GLib main loop; the 1 kHz simulation is still comfortably real-time.
"""

from __future__ import annotations

import math
import random
import time
from datetime import datetime

from .body.fly import Fly, State
from .pet.characters import character_exists, character_visible, get_registry
from .pet.profile import Profile, ProfileStore
from .pet.motivation import select_novel_location
from .pet.soul import PetSoul
from .platform.brain_window import BrainWindow
from .platform.character_studio import CharacterStudio
from .platform.environment import (
    IdleSense,
    TypingSense,
    WindowSense,
    circadian_activity,
    thermal_tempo,
)
from .platform.gtkcompat import Gdk, GLib, Gtk
from .platform.journal import JournalWindow
from .platform.overlay import Overlay, monitors, pointer_position
from .platform.taps import ButtonGrab, TapSense
from .platform.tray import Tray
from .render.brain_renderer import BrainRenderer
from .render.pet_renderer import ANCHOR_X, ANCHOR_Y, TILE, make_pet_renderer
from .render.sugar_renderer import (
    TILE as SUGAR_TILE,
    TOY_TILE,
    BubbleRenderer,
    SugarRenderer,
)
from .simcore.data import load_brain_data
from .simcore.lif import LIFSim, SpikeBus
from .simcore.signals import SignalBuilder, clampf
from .world.sugar import SugarField, sense as sugar_sense

FRAME_MS = 16
AMBIENT_EVERY = 2  # ambient senses at ~30 Hz
WINDOW_POLL_S = 0.7
SAVE_EVERY = 15.0
JOURNAL_EVERY = 0.22


class PetView:
    """One pet plus its overlay window and procedural renderer."""

    def __init__(self, app: "NervePet", fly: Fly, skin: str, soul: PetSoul):
        self.app = app
        self.fly = fly
        self.skin = skin
        self.soul = soul
        self.renderer = make_pet_renderer(skin, TILE)
        self.overlay = Overlay(
            TILE, TILE,
            on_press=lambda e: app.on_pet_press(self, e),
            on_motion=lambda e: app.on_pet_motion(self, e),
            on_release=lambda e: app.on_pet_release(self, e),
            on_right_click=lambda e: app.on_pet_right_click(self, e),
        )
        self.overlay.set_input_ellipse(*self.renderer.input_ellipse())
        self._pressed = False
        self._dragged = False
        self._press_root = (0, 0)
        self._drag_offset = (0.0, 0.0)
        self.anchor_screen = (0.0, 0.0)

    def set_skin(self, skin: str) -> None:
        self.skin = skin
        self.renderer = make_pet_renderer(skin, TILE)
        self.overlay.set_input_ellipse(*self.renderer.input_ellipse())

    def anchor_for(self, monitor: dict) -> tuple[float, float]:
        return (
            monitor["x"] + monitor["width"] / 2 + self.fly.pos_x,
            monitor["y"] + monitor["height"] / 2 - self.fly.pos_y,
        )

    def draw(self, monitor: dict, neural: dict | None = None) -> None:
        surface = self.renderer.render(self.fly, self.soul, neural=neural)
        self.overlay.blit(surface)
        cx, cy = self.anchor_for(monitor)
        self.anchor_screen = (cx, cy)
        self.overlay.move(cx - ANCHOR_X, cy - ANCHOR_Y)

    def destroy(self) -> None:
        self.overlay.destroy()


class SugarView:
    """One treat or play bubble and its overlay window."""

    def __init__(self, drop, monitor: dict, on_click=None):
        self.drop = drop
        self.monitor = monitor
        self._on_click = on_click
        self.is_toy = getattr(drop, "kind", "treat") == "toy"
        self.tile = TOY_TILE if self.is_toy else SUGAR_TILE
        self.overlay = Overlay(self.tile, self.tile,
                               on_click=self._clicked if on_click else None)
        self.renderer = BubbleRenderer(self.tile) if self.is_toy else SugarRenderer(self.tile)
        self._last_radius = -1.0
        self.draw()

    def _clicked(self, _event) -> None:
        if self._on_click:
            self._on_click(self.drop)

    def _position(self) -> None:
        m = self.monitor
        cx = m["x"] + m["width"] / 2 + self.drop.x
        cy = m["y"] + m["height"] / 2 - self.drop.y
        self.overlay.move(cx - self.tile / 2, cy - self.tile / 2)

    def draw(self) -> None:
        r = self.drop.draw_radius
        if self.is_toy:
            self._position()
            self.overlay.blit(self.renderer.render(self.drop))
            self.overlay.set_input_circle(r * 2.2 + 3.0)
            self._last_radius = r
            return
        if abs(r - self._last_radius) < 0.35:
            return
        self._last_radius = r
        self._position()
        self.overlay.blit(self.renderer.render(self.drop))
        self.overlay.set_input_circle(r + 1.5)

    def destroy(self) -> None:
        self.overlay.destroy()


class NervePet:
    def __init__(self, monitor_index: int | None = None, show_brain: bool = False,
                 seed: int | None = None, sugar_modifier: str = "ctrl",
                 skin: str | None = None, name: str | None = None,
                 profile_path: str | None = None, reset_profile: bool = False,
                 llm_enabled: bool = True, llm_server: str | None = None):
        self.monitors = monitors()
        if not self.monitors:
            raise RuntimeError("no monitors reported by GDK")
        idx = monitor_index if monitor_index is not None else self._default_monitor()
        self.monitor_index = max(0, min(idx, len(self.monitors) - 1))
        self._init_profile(profile_path, reset_profile, skin, name)
        points = self._init_sim(seed)
        self._init_view()
        self._init_llm(llm_enabled, llm_server)
        self._init_brain_window(points, show_brain)
        self._init_senses(sugar_modifier)
        self._init_interaction_state()
        self._init_ui()

    def _init_profile(self, profile_path, reset_profile, skin, name) -> None:
        """Load (or create) the persistent pet and normalise its fields."""
        self.character_registry = get_registry()
        self.profile_store = ProfileStore(profile_path)
        if reset_profile:
            self.profile_store.reset()
        profile = self.profile_store.load()
        self._summary = None
        if profile is None:
            start = skin if character_exists(skin) and character_visible(skin) else None
            profile = Profile.create(start or self.character_registry.default_visible_key(), name)
        else:
            profile.sessions += 1
            if skin and character_exists(skin) and character_visible(skin):
                profile.skin = skin
                profile.mark_seen_skin(skin)
            if name:
                profile.name = name.strip()[:16] or profile.name
            self._summary = profile.roll_day()
        if not character_exists(profile.skin):
            profile.skin = self.character_registry.default_visible_key()
        elif not character_visible(profile.skin):
            profile.skin = self.character_registry.default_visible_key()
        if profile.skin not in profile.seen_skins:
            profile.seen_skins.append(profile.skin)
        profile.clamp()
        self.profile = profile
        self.skin_key = profile.skin
        self.profile_store.save(profile)
        self.profile.evaluate_achievements()

    def _init_sim(self, seed):
        points, circuit = load_brain_data()
        self.spike_bus = SpikeBus()
        self.sim = LIFSim(circuit, spike_bus=self.spike_bus, seed=seed)
        self.data_info = (
            f"FlyWire v783 · {len(points)} somas · "
            f"circuit {circuit.n}n/{len(circuit.edges)}e"
        )
        self.signal_builder = SignalBuilder()
        return points

    def _init_view(self) -> None:
        self.soul = PetSoul(self.profile)
        self.views: list[PetView] = [
            PetView(self, Fly(*self._random_start()), self.skin_key, self.soul)
        ]
        self.paused = False

    def _init_llm(self, enabled: bool, server_path: str | None) -> None:
        self.llm = None
        self._llm_key = "loaf"
        self._llm_server = server_path
        self._llm_error = ""
        if enabled:
            self._start_llm()

    def _start_llm(self) -> bool:
        if self.llm is not None:
            return True
        try:
            from .pet.llm import LLMClient, find_model_named
            path = find_model_named(self._llm_key)
            if path is None:
                self._llm_error = "未找到内置模型：" + self._llm_key
                return False
            client = LLMClient(model_path=str(path), server_path=self._llm_server)
            if not client.available:
                self._llm_error = "未找到模型文件或 llama-server"
                return False
            client.start()
            self.llm = client
            self.soul.set_llm(client)
            self._llm_error = ""
            return True
        except Exception as exc:
            self._llm_error = str(exc)
            self.llm = None
            try:
                self.soul.set_llm(None)
            except Exception:
                pass
            return False

    def _stop_llm(self) -> None:
        client, self.llm = self.llm, None
        try:
            self.soul.set_llm(None)
        except Exception:
            pass
        if client is not None:
            try:
                client.close()
            except Exception:
                pass

    def _init_brain_window(self, points, show_brain: bool) -> None:
        self.brain_renderer = BrainRenderer(points, self.sim)
        self.brain = BrainWindow(self.brain_renderer, self.sim, on_close=None)
        self.brain.place_bottom_right(self.monitor)
        if show_brain:
            self.brain.show()

    def _init_senses(self, sugar_modifier: str) -> None:
        self.window_sense = WindowSense()
        self.idle_sense = IdleSense()
        self.typing_sense = TypingSense(self.idle_sense)
        self.tap_sense = TapSense()
        self.sugar_grab = ButtonGrab(3, sugar_modifier)
        self.sugar = SugarField()
        self.sugar_views: list[SugarView] = []
        self.sugar_modifier = sugar_modifier
        self.terrain = []
        self.typing_level = 0.0
        self.idle_seconds = 0.0
        self._sleepy_raw = False
        self.sleepy = False
        self.tempo = 1.0
        self.activity = 1.0
        self._window_loom_l = 0.0
        self._window_loom_r = 0.0
        self._loom_override = 0.0
        self._prev_mouse = None
        self._mouse_vel = [0.0, 0.0]
        self._ms_accumulator = 0.0
        self._last_t = None
        self._frame = 0
        self._last_window_poll = 0.0
        self._smelled = None

    def _init_interaction_state(self) -> None:
        self.elapsed = 0.0
        self.playing = False
        self.toy_drop = None
        self.toy_cd = 0.0
        self._autonomous_toy_cd = 0.0
        self._toy_autonomous = False
        self._autonomous_toy_action = "play"
        self._autonomous_toy_age = 0.0
        self._autonomous_toy_duration = 24.0
        self._drag_view: PetView | None = None
        self._suppress_tap_until = 0.0
        self._wake_timer = 0.0
        self._greet_timer = 1.6
        self._journal_acc = 0.0
        self._save_acc = 0.0
        self._greeted = False
        if self._summary:
            self.soul.talk(self._summary, seconds=5.0, force=True)
            self._greeted = True
        self._skin_menu_keys = {}

    def _init_ui(self) -> None:
        self.studio = CharacterStudio(
            self.character_registry, on_apply=self.set_skin,
            on_changed=self._characters_changed,
        )
        self.journal = JournalWindow(on_skin=self.set_skin, on_rename=self.rename_pet)
        self.pet_menu = self._build_pet_menu()
        self.tray = self._build_tray()
        self._refresh_character_menus()
        self.tray.set_icon(self.skin_key)
        self._sync_autostart_label()
        self._sync_llm_label()

    # --------------------------------------------------------- geometry

    @property
    def monitor(self) -> dict:
        return self.monitors[self.monitor_index]

    @property
    def bounds(self) -> tuple[float, float]:
        m = self.monitor
        return (float(m["width"]), float(m["height"]))

    def _default_monitor(self) -> int:
        for i, m in enumerate(self.monitors):
            if m["primary"]:
                return i
        return 0

    def _random_start(self) -> tuple[float, float]:
        w, h = self.bounds if hasattr(self, "monitor_index") else (800, 600)
        return (random.uniform(-w / 2 + 100, w / 2 - 100),
                random.uniform(-h / 2 + 100, h / 2 - 100))

    def _scene_from_screen(self, px: float, py: float,
                           monitor: dict | None = None) -> tuple[float, float]:
        m = monitor or self.monitor
        return (px - (m["x"] + m["width"] / 2),
                (m["y"] + m["height"] / 2) - py)

    def _wake(self, seconds: float = 25.0) -> None:
        self._wake_timer = max(self._wake_timer, seconds)

    # ------------------------------------------------------------- menu

    def _skin_entries(self):
        return [
            (f"skin_{skin.key}", skin.name,
             lambda _i, key=skin.key: self.set_skin(key), True)
            for skin in self.character_registry.entries()
        ]

    def _refresh_character_menus(self) -> None:
        if not hasattr(self, "tray") or self.tray is None:
            return
        entries = self._skin_entries()
        self._skin_menu_keys = {entry[0]: entry[0][5:] for entry in entries}
        self.tray.set_submenu("skins", entries)
        self.pet_menu = self._build_pet_menu()
        self.tray.set_skin_marks(self.skin_key, self._skin_menu_keys)

    def _characters_changed(self) -> None:
        skin = self.character_registry.get(self.skin_key)
        if self.views and (skin is None or not self.character_registry.is_visible(skin)):
            self.set_skin(self.character_registry.default_visible_key())
        self._refresh_character_menus()
        try:
            self.profile_store.save(self.profile)
        except Exception:
            pass
        if getattr(self, "journal", None) is not None and self.journal.visible:
            self._refresh_journal()

    def _build_tray(self) -> Tray:
        actions = {
            "pet": ("摸摸它", lambda _i: self.pet_main()),
            "sugar": ("在光标处放一块小饼干", lambda _i: self.drop_sugar_at_cursor()),
            "play": ("和它玩泡泡", lambda _i: self.toggle_play()),
            "brain": ("它的小脑袋（实时连接组）", lambda _i: self.brain.toggle()),
            "journal": ("小宠手账", lambda _i: self.journal.toggle()),
            "studio": ("角色工坊 / 恢复站", lambda _i: self.studio.toggle()),
            "autostart": ("   开机自动启动", lambda _i: self.toggle_autostart()),
            "llm": ("    AI 台词", lambda _i: self.toggle_llm()),
            "escape": ("逗它一跳（真实巨纤维）", lambda _i: self.escape_test()),
            "sep1": (None, None),
            "pause": ("暂停", lambda _i: self.toggle_pause()),
            "add": ("再领一只", lambda _i: self.add_pet()),
            "remove": ("送走一只", lambda _i: self.remove_pet()),
            "display": ("移到下一块屏幕", lambda _i: self.next_display()),
            "sep2": (None, None),
            "quit": ("退出", lambda _i: self.quit()),
        }
        submenus = {
            "skins": ("换装", self._skin_entries()),
            "llm_models": ("AI 模型", [
                ("llm_loaf", "LoafLM-10M",
                 lambda _i: self.set_llm_model("loaf"), False),
                ("llm_bee", "BeeLLM-13M",
                 lambda _i: self.set_llm_model("bee"), False),
                ("llm_distilgpt2", "DistilGPT2-82M",
                 lambda _i: self.set_llm_model("distilgpt2"), False),
                ("llm_pythia", "Pythia-70M",
                 lambda _i: self.set_llm_model("pythia"), False),
            ]),
        }
        tray = Tray(f"神经小宠 · {self.profile.name}", self.data_info, actions,
                    submenus=submenus)
        tray.set_visible("display", len(self.monitors) > 1)
        tray.set_visible("remove", len(self.views) > 1)
        return tray

    def _build_pet_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()

        def add(label, callback):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda *_a: callback())
            menu.append(item)
            return item

        add("摸摸它", self.pet_main)
        add("喂一块小饼干", self.drop_treat_at_pet)
        self._play_item = add("和它玩泡泡", self.toggle_play)
        add("打开小宠手账", self.journal.toggle)
        add("角色工坊 / 恢复站", self.studio.toggle)
        skin_item = Gtk.MenuItem(label="换装")
        sub = Gtk.Menu()
        for skin in self.character_registry.entries():
            item = Gtk.MenuItem(label=skin.name)
            item.connect("activate", lambda _i, k=skin.key: self.set_skin(k))
            sub.append(item)
        sub.show_all()
        skin_item.set_submenu(sub)
        menu.append(skin_item)
        menu.append(Gtk.SeparatorMenuItem())
        add("逗它一跳", self.escape_test)
        add("暂停 / 继续", self.toggle_pause)
        add("退出", self.quit)
        menu.show_all()
        return menu

    def toggle_autostart(self) -> None:
        """Turn start-at-login on/off and reflect it in the tray menu."""
        from .platform.autostart import is_enabled, set_enabled
        try:
            want = not is_enabled()
            set_enabled(want)
        except Exception as exc:
            self.soul.talk(f"开机自动启动设置失败：{exc}", force=True)
            return
        self._sync_autostart_label()
        self.soul.talk("开机自动启动：" + ("已开启" if want else "已关闭"),
                       force=True)

    def set_llm_model(self, key: str) -> None:
        """Switch between the fixed bundled character models."""
        from .pet.llm import MODEL_LABELS, find_model_named
        path = find_model_named(key)
        if path is None:
            self.soul.talk("未找到内置模型：" + MODEL_LABELS.get(key, key), force=True)
            return
        self._llm_key = key
        self._stop_llm()
        if self._start_llm():
            self._sync_llm_label()
            self.soul.talk("AI 模型：" + self.llm.short_name, force=True)
        else:
            self._sync_llm_label()
            self.soul.talk("AI 模型没启动起来：" + (self._llm_error or "未知原因"),
                           force=True)

    def toggle_llm(self) -> None:
        """Turn the local tiny-LLM dialogue on/off at runtime."""
        if self.llm is not None:
            self._stop_llm()
            self._sync_llm_label()
            self.soul.talk("AI 台词：已关闭。", force=True)
            return
        if self._start_llm():
            self._sync_llm_label()
            self.soul.talk("AI 台词：已开启。", force=True)
        else:
            self._sync_llm_label()
            self.soul.talk("AI 台词没启动起来：" + (self._llm_error or "未知原因"),
                           force=True)

    def _sync_llm_label(self) -> None:
        try:
            label = ("✓ " if self.llm is not None else "   ") + "AI 台词"
            if self.llm is not None and getattr(self.llm, "short_name", ""):
                label += "（" + self.llm.short_name + "）"
            self.tray.set_label("llm", label)
            self._sync_llm_model_marks()
        except Exception:
            pass

    def _sync_llm_model_marks(self) -> None:
        try:
            for key, label in (
                ("loaf", "LoafLM-10M"), ("bee", "BeeLLM-13M"),
                ("distilgpt2", "DistilGPT2-82M"), ("pythia", "Pythia-70M"),
            ):
                mark = "✓ " if self._llm_key == key else "   "
                self.tray.set_label("llm_" + key, mark + label)
        except Exception:
            pass

    def _sync_autostart_label(self) -> None:
        try:
            from .platform.autostart import is_enabled
            on = is_enabled()
        except Exception:
            on = False
        try:
            self.tray.set_label("autostart",
                                ("✓ " if on else "   ") + "开机自动启动")
        except Exception:
            pass

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        self._last_t = None
        self.tray.set_label("pause", "继续" if self.paused else "暂停")

    def escape_test(self) -> None:
        # A real loom stimulus into the real circuit: the giant fibre must fire.
        self._loom_override = 0.6
        self._wake()

    def drop_sugar(self, scene_x: float, scene_y: float):
        """Leave a star cookie at a point in scene coordinates."""
        drop = self.sugar.add(scene_x, scene_y, kind="treat")
        self.sugar_views.append(SugarView(drop, self.monitor, on_click=self.remove_drop))
        for view in self.views:
            view.overlay.raise_()
        return drop

    def drop_sugar_at_cursor(self) -> None:
        px, py = pointer_position()
        self.drop_sugar(*self._scene_from_screen(px, py))
        self._wake()

    def drop_treat_at_pet(self) -> None:
        if not self.views:
            return
        fly = self.views[0].fly
        self.drop_sugar(fly.pos_x + 34, fly.pos_y + 10)
        self._wake()
        self.soul.show("cookie", force=True)

    def remove_drop(self, drop) -> None:
        """Click a treat to wipe it up, or pop a bubble."""
        if getattr(drop, "kind", "treat") == "toy":
            self._pop_toy(by_pet=False)
            return
        if drop in self.sugar.drops:
            self.sugar.drops.remove(drop)
        self._sync_sugar_views()

    def clear_sugar(self) -> None:
        self.sugar.clear()
        self.toy_drop = None
        self._toy_autonomous = False
        self._autonomous_toy_action = "play"
        self._autonomous_toy_age = 0.0
        self._sync_sugar_views()

    def _sync_sugar_views(self) -> None:
        live = {id(d) for d in self.sugar.drops}
        if self.toy_drop is not None and id(self.toy_drop) not in live:
            self.toy_drop = None
            self.toy_cd = max(self.toy_cd, 1.8)
        keep = []
        for view in self.sugar_views:
            if id(view.drop) in live:
                view.draw()
                keep.append(view)
            else:
                view.destroy()
        self.sugar_views = keep

    # --------------------------------------------------------- companions

    def add_pet(self) -> None:
        choices = [s.key for s in self.character_registry.entries() if s.key != "fly"]
        skin = random.choice(choices or [self.character_registry.default_visible_key()])
        fly = Fly(*self._random_start())
        soul = PetSoul(profile=None, skin=skin)
        soul.show("friend", seconds=2.2, force=True)
        view = PetView(self, fly, skin, soul)
        self.views.append(view)
        view.overlay.raise_()
        self.tray.set_visible("remove", True)

    def remove_pet(self) -> None:
        if len(self.views) > 1:  # pet #1 carries the brain
            self.views.pop().destroy()
        self.tray.set_visible("remove", len(self.views) > 1)

    def pet_main(self) -> None:
        if not self.views:
            return
        self._wake()
        self.views[0].soul.pet()

    def rename_pet(self, name: str) -> None:
        name = (name or "").strip()[:16]
        if not name or name == self.profile.name:
            return
        self.profile.name = name
        self.soul.talk(f"我叫{name}啦！", force=True)
        self.profile.add_memory(f"有了新名字 · {name}", "✏")
        self.tray.set_header(f"神经小宠 · {name}")
        self._save_acc = SAVE_EVERY
        if self.journal.visible:
            self._refresh_journal()

    def set_skin(self, key: str) -> None:
        skin = self.character_registry.get(key)
        if skin is None or not self.character_registry.is_visible(skin) or not self.views:
            return
        if key == self.skin_key:
            return
        self._wake()
        self.skin_key = key
        self.views[0].set_skin(key)
        self.soul.set_skin(key)
        self.tray.set_icon(key)
        self.tray.set_skin_marks(key, self._skin_menu_keys)
        self.profile_store.save(self.profile)
        if self.journal.visible:
            self._refresh_journal()

    def next_display(self) -> None:
        if len(self.monitors) < 2:
            return
        self.monitor_index = (self.monitor_index + 1) % len(self.monitors)
        self._stop_play()
        w, h = self.bounds
        self.terrain = []
        self.clear_sugar()  # drops are placed in the old monitor's scene frame
        for view in self.views:
            view.fly.ledge = None
            view.fly.pos_x = clampf(view.fly.pos_x, -w / 2 + 40, w / 2 - 40)
            view.fly.pos_y = clampf(view.fly.pos_y, -h / 2 + 40, h / 2 - 40)
        self.brain.place_bottom_right(self.monitor)

    def quit(self) -> None:
        self._stop_llm()
        try:
            self.studio.hide()
        except Exception:
            pass
        try:
            self.sugar_grab.close()
        except Exception:
            pass
        try:
            self.profile_store.save(self.profile)
        except Exception:
            pass
        Gtk.main_quit()

    # ----------------------------------------------------- pet interaction

    def on_pet_press(self, view: PetView, event) -> None:
        view._pressed = True
        view._dragged = False
        view._press_root = (event.x_root, event.y_root)
        ax, ay = view.anchor_for(self.monitor)
        view._drag_offset = (event.x_root - ax, event.y_root - ay)
        self._suppress_tap_until = time.monotonic() + 0.6
        self._wake()

    def on_pet_motion(self, view: PetView, event) -> None:
        if not view._pressed or self._drag_view not in (None, view):
            return
        dx = event.x_root - view._press_root[0]
        dy = event.y_root - view._press_root[1]
        if not view._dragged:
            if math.hypot(dx, dy) < 7.0:
                return
            view._dragged = True
            self._drag_view = view
            if view.soul is not None:
                view.soul.picked_up()
            view.fly.ledge = None
            if view.fly.state is State.FLYING:
                view.fly._land()
            view.fly.speed = 0.0
            view.fly.backward_timer = 0.0
            view.fly.dart_timer = 0.0
        ax = event.x_root - view._drag_offset[0]
        ay = event.y_root - view._drag_offset[1]
        scx, scy = self._scene_from_screen(ax, ay)
        w, h = self.bounds
        view.fly.pos_x = clampf(scx, -w / 2 + 30, w / 2 - 30)
        view.fly.pos_y = clampf(scy, -h / 2 + 30, h / 2 - 30)
        view.fly.alt = 0.0
        view.fly.z = 0.0
        view.draw(self.monitor)
        self._suppress_tap_until = time.monotonic() + 0.6

    def on_pet_release(self, view: PetView, event) -> None:
        was_dragged = view._dragged
        view._pressed = False
        view._dragged = False
        if self._drag_view is view:
            self._drag_view = None
        self._suppress_tap_until = time.monotonic() + 0.6
        if was_dragged:
            if view.soul is not None:
                view.soul.put_down()
            view.fly.state = State.IDLE
            view.fly.speed = 0.0
            view.fly.state_timer = 0.8
            view.fly.ledge = None
        else:
            if view.soul is not None:
                view.soul.pet()
        self._wake()

    def on_pet_right_click(self, view: PetView, event) -> None:
        try:
            if event.state & Gdk.ModifierType.CONTROL_MASK:
                return
        except Exception:
            pass
        self._suppress_tap_until = time.monotonic() + 0.6
        try:
            self.pet_menu.popup_at_pointer(event)
        except Exception:
            self.pet_menu.popup_at_widget(view.overlay.win, Gdk.Gravity.SOUTH_WEST,
                                            Gdk.Gravity.NORTH_WEST, None)

    def _inject_tap(self, mouse, fly, scale: float = 1.0) -> None:
        d = math.hypot(mouse[0] - fly.pos_x, mouse[1] - fly.pos_y)
        strength = clampf(1 - d / 520, 0, 1) * scale
        if strength > 0.05:
            self.sim.stimulate(self.sim.sens, 0.15 + strength * 0.35, 130)

    def _near_any_pet(self, point, radius: float = 82.0) -> bool:
        return any(
            math.hypot(point[0] - v.fly.pos_x, point[1] - v.fly.pos_y) < radius
            for v in self.views
        )

    # -------------------------------------------------------------- play

    def toggle_play(self) -> None:
        if self.playing:
            self._stop_play()
            return
        # An autonomous bubble is not a user-controlled toy.  Do not silently
        # turn it into the cursor-following one when the user starts playing.
        if self._toy_autonomous:
            self._remove_autonomous_toy()
        self.playing = True
        self.toy_cd = 0.0
        self._wake()
        self.tray.set_label("play", "收起泡泡")
        self._play_item.set_label("收起泡泡")
        self.soul.show("chase", force=True)
        self._spawn_toy()

    def _stop_play(self) -> None:
        if not self.playing and self.toy_drop is None:
            return
        self.playing = False
        self.toy_drop = None
        self._toy_autonomous = False
        self.sugar.drops = [d for d in self.sugar.drops if getattr(d, "kind", "treat") != "toy"]
        self._sync_sugar_views()
        try:
            self.tray.set_label("play", "和它玩泡泡")
            self._play_item.set_label("和它玩泡泡")
        except Exception:
            pass
        if self.soul is not None:
            self.soul.show("bye", force=False)

    def _spawn_toy(self, mouse=None, *, autonomous: bool = False, action: str = "play") -> None:
        if (not self.playing and not autonomous) or self.toy_drop is not None or not self.views:
            return
        main = self.views[0].fly
        if autonomous and action == "explore":
            visited = []
            for memory in self.profile.memories[-100:]:
                metadata = memory.get("metadata") or {}
                raw = metadata.get("position") if metadata.get("kind") == "explore" else None
                if isinstance(raw, str):
                    try:
                        visited.append(tuple(float(v) for v in raw.split(",", 1)))
                    except (TypeError, ValueError):
                        pass
            x, y = select_novel_location(
                (main.pos_x, main.pos_y), self.bounds, visited,
            )
        elif autonomous:
            # Play stays close and familiar; explore chooses a least-visited
            # edge waypoint using the pet's own spatial episodic memories.
            angle = main.heading + math.pi / 2.0
            x = main.pos_x + math.cos(angle) * 180.0
            y = main.pos_y + math.sin(angle) * 180.0
        else:
            if mouse is None:
                px, py = pointer_position()
                mouse = self._scene_from_screen(px, py)
            x, y = mouse
            d = math.hypot(x - main.pos_x, y - main.pos_y)
            if d < 70:
                ang = math.atan2(main.pos_y - y, main.pos_x - x)
                if ang == 0:
                    ang = random.uniform(0, 2 * math.pi)
                x += math.cos(ang) * 85
                y += math.sin(ang) * 85
        w, h = self.bounds
        x = clampf(x, -w / 2 + 32, w / 2 - 32)
        y = clampf(y, -h / 2 + 32, h / 2 - 32)
        drop = self.sugar.add_toy(x, y)
        self.sugar_views.append(SugarView(drop, self.monitor, on_click=self.remove_drop))
        self.toy_drop = drop
        self._toy_autonomous = autonomous
        self._autonomous_toy_action = action if autonomous else "play"
        self._autonomous_toy_age = 0.0
        for view in self.views:
            view.overlay.raise_()

    def _pop_toy(self, by_pet: bool) -> None:
        drop = self.toy_drop
        if drop is None:
            return
        self.toy_drop = None
        was_autonomous = self._toy_autonomous
        autonomous_action = self._autonomous_toy_action
        self._toy_autonomous = False
        self._autonomous_toy_action = "play"
        self._autonomous_toy_age = 0.0
        self.toy_cd = 2.0
        if drop in self.sugar.drops:
            self.sugar.drops.remove(drop)
        self._sync_sugar_views()
        if self.views:
            soul = self.views[0].soul
            if soul is not None:
                if was_autonomous and by_pet and autonomous_action == "explore":
                    soul.explored(drop.x, drop.y)
                elif not (was_autonomous and not by_pet):
                    soul.pounced()
                if not by_pet:
                    soul.show("pop", seconds=1.8, force=True)
        if not by_pet:
            self.soul.particles.ring()

    def _remove_autonomous_toy(self) -> None:
        """Clear a self-directed bubble without counting it as a pet play."""
        if not self._toy_autonomous:
            return
        drop = self.toy_drop
        self.toy_drop = None
        self._toy_autonomous = False
        self._autonomous_toy_action = "play"
        self._autonomous_toy_age = 0.0
        if drop is not None and drop in self.sugar.drops:
            self.sugar.drops.remove(drop)
        self._sync_sugar_views()

    def _play_tick(self, dt: float, mouse) -> None:
        if not self.views:
            return
        main = self.views[0].fly
        if not self.playing:
            # Self-directed play is gated by sustained user inactivity and the
            # pet's own needs. It creates an affordance, never a forced action.
            soul = self.views[0].soul
            if self._toy_autonomous:
                # If the user came back (or a carry began), the autonomous
                # bubble is no longer appropriate.  Do not leave a stale bubble
                # that later hijacks the user-controlled play mode.
                if (self.idle_seconds < 45.0 or self._drag_view is not None
                        or soul is None):
                    self._remove_autonomous_toy()
                    return
                self._autonomous_toy_age += max(0.0, min(float(dt), 1.0))
                if self._autonomous_toy_age >= self._autonomous_toy_duration:
                    self._remove_autonomous_toy()
                    soul.autonomous_play_missed()
                    self._autonomous_toy_cd = 20.0
                    return
                if self.toy_drop is not None and math.hypot(
                        main.pos_x - self.toy_drop.x,
                        main.pos_y - self.toy_drop.y) < 27.0:
                    self._pop_toy(by_pet=True)
                return
            if (self.idle_seconds < 45.0 or self._drag_view is not None
                    or soul is None):
                return
            if self.toy_drop is None:
                self._autonomous_toy_cd = max(0.0, self._autonomous_toy_cd - dt)
                plan = soul.life.autonomous_plan(
                    idle_seconds=self.idle_seconds,
                    body_state=main.state,
                    carried=self._drag_view is not None,
                    target_available=self.toy_drop is None,
                )
                if plan is not None and plan.action in ("play", "explore") and self._autonomous_toy_cd <= 0.0:
                    self._spawn_toy(autonomous=True, action=plan.action)
                    self._autonomous_toy_duration = max(8.0, min(60.0, plan.duration_s))
                    self._autonomous_toy_cd = 30.0 if plan.action == "play" else 45.0
                return
            return
        if self.toy_drop is None:
            self.toy_cd -= dt
            if self.toy_cd <= 0:
                self._spawn_toy(mouse)
            return
        if mouse is None:
            return
        drop = self.toy_drop
        main = self.views[0].fly
        tx = mouse[0] + math.sin(self.elapsed * 2.4) * 16.0
        ty = mouse[1] + math.cos(self.elapsed * 3.1) * 12.0
        dx = drop.x - main.pos_x
        dy = drop.y - main.pos_y
        dist = math.hypot(dx, dy)
        if 1.0 < dist < 120.0:  # a gentle evasion, so the chase is not trivial
            tx += dx / dist * 50.0
            ty += dy / dist * 50.0
        w, h = self.bounds
        tx = clampf(tx, -w / 2 + 32, w / 2 - 32)
        ty = clampf(ty, -h / 2 + 32, h / 2 - 32)
        k = min(1.0, dt * 5.5)
        drop.x += (tx - drop.x) * k
        drop.y += (ty - drop.y) * k
        if math.hypot(main.pos_x - drop.x, main.pos_y - drop.y) < 27.0:
            self._pop_toy(by_pet=True)

    # ------------------------------------------------------------ senses

    def _poll_ambient(self, dt: float) -> None:
        pointer = pointer_position()
        self.typing_level += (self.typing_sense.poll(pointer, dt) - self.typing_level) * 0.15
        idle = self.idle_sense.seconds()
        self.idle_seconds = idle
        now = datetime.now()
        hour = now.hour + now.minute / 60.0
        self._sleepy_raw = (idle > 600 and (hour >= 22 or hour < 6)) or idle > 1800
        self.sleepy = self._sleepy_raw and self._wake_timer <= 0
        self.tempo = thermal_tempo()
        self.activity = circadian_activity(hour)

    def _poll_windows(self) -> None:
        m = self.monitor
        snap = self.window_sense.poll((m["x"], m["y"], m["width"], m["height"]))
        self.terrain = snap.ledges
        if not self.views:
            return
        fly = self.views[0].fly
        for centre, _size in snap.new_windows:
            d = math.hypot(centre[0] - fly.pos_x, centre[1] - fly.pos_y)
            strength = clampf(1 - d / 480, 0, 1) * 0.75
            if strength > 0.08:
                self._inject_window_loom(strength, centre, fly)

    def _inject_window_loom(self, strength: float, centre, fly) -> None:
        rel = (centre[0] - fly.pos_x, centre[1] - fly.pos_y)
        dist = max(1.0, math.hypot(*rel))
        f = (math.cos(fly.heading), math.sin(fly.heading))
        cross_z = (f[0] * rel[1] - f[1] * rel[0]) / dist
        self._window_loom_l = max(self._window_loom_l,
                                  strength * clampf(0.5 + 0.5 * cross_z, 0.12, 1))
        self._window_loom_r = max(self._window_loom_r,
                                  strength * clampf(0.5 - 0.5 * cross_z, 0.12, 1))

    def _compute_loom(self, fly, mouse, dt):
        """Cursor kinematics -> per-eye looming drive + air puff.

        This is the sensory transduction step; everything downstream of the
        LC4/LPLC2 population is the real connectome.
        """
        if mouse is None:
            return 0.0, 0.0, 0.0
        if self._prev_mouse is not None and dt > 0:
            vx = (mouse[0] - self._prev_mouse[0]) / dt
            vy = (mouse[1] - self._prev_mouse[1]) / dt
            self._mouse_vel[0] += (vx - self._mouse_vel[0]) * 0.4
            self._mouse_vel[1] += (vy - self._mouse_vel[1]) * 0.4
        self._prev_mouse = mouse
        rel = (mouse[0] - fly.pos_x, mouse[1] - fly.pos_y)
        dist = max(20.0, math.hypot(*rel))
        approach = -(rel[0] * self._mouse_vel[0] + rel[1] * self._mouse_vel[1]) / dist
        loom = clampf(approach / dist * 6, 0, 1) * clampf(1 - dist / 800, 0, 1)
        loom += clampf((130 - dist) / 130, 0, 1) * 0.5  # hovering close = big object
        loom = clampf(loom + self._loom_override, 0, 1)
        f = (math.cos(fly.heading), math.sin(fly.heading))
        rd = (rel[0] / dist, rel[1] / dist)
        cross_z = f[0] * rd[1] - f[1] * rd[0]
        lw = clampf(0.5 + 0.5 * cross_z, 0.12, 1)
        rw = clampf(0.5 - 0.5 * cross_z, 0.12, 1)
        puff = clampf(math.hypot(*self._mouse_vel) / 1500, 0, 1) * clampf(1 - dist / 500, 0, 1)
        return loom * lw, loom * rw, puff

    # ------------------------------------------------------------- journal

    def _neural_dict(self) -> dict:
        sim = self.sim
        return {
            "loom": sim.rate_loom,
            "dna_l": sim.rate_dna_l,
            "dna_r": sim.rate_dna_r,
            "fwd": sim.rate_fwd,
            "groom": sim.rate_groom,
            "gf": sim.rate_escw,
            "escw": sim.rate_escw,
            "mdn": sim.rate_mdn,
            "pop": sim.rate_pop,
            "tempo": self.tempo,
        }

    def _refresh_journal(self) -> None:
        neural = self._neural_dict()
        portrait = None
        state_text = None
        if self.views:
            fly = self.views[0].fly
            portrait = self.views[0].renderer.render(fly, self.soul, neural=neural)
            state_text = self._state_explanation(fly, neural)
        self.journal.refresh(self.profile, neural, portrait, self.skin_key,
                             state_text=state_text)

    def _state_explanation(self, fly, neural: dict) -> str:
        state = fly.state
        if state is State.WALKING:
            why = f"DNp09 前进指令 {neural.get('fwd', 0.0):.1f} Hz"
            label = "散步中"
        elif state is State.GROOMING:
            why = f"DNg11 理毛指令 {neural.get('groom', 0.0):.1f} Hz"
            label = "正在理毛"
        elif state is State.SLEEPING:
            why = "昼夜节律 + 空闲，神经元活动被调低"
            label = "睡着了"
        elif state is State.FLYING:
            why = f"DNp02/04/11 逃逸指令 {neural.get('gf', 0.0):.1f} Hz"
            label = "飞行中"
        elif state is State.FEEDING:
            why = "闻到小饼干，正在开饭"
            label = "吃东西"
        else:
            why = f"DNp09 前进指令 {neural.get('fwd', 0.0):.1f} Hz，还没到出发的阈值"
            label = "发呆"
        life_summary = self.soul.life.summary() if self.soul is not None else ""
        return f"此刻：{label} · {why}\n{life_summary}"

    # ------------------------------------------------------------- loop

    def tick(self) -> bool:
        now = time.monotonic()
        if self.paused:
            self._last_t = now
            return True
        if self._last_t is None:
            self._last_t = now
            return True
        dt = min(0.05, max(0.0, now - self._last_t))
        self._last_t = now
        self._frame += 1
        self.elapsed += dt
        self._wake_timer = max(0.0, self._wake_timer - dt)
        self.profile.add_time(dt)
        self._save_acc += dt

        if self._frame % AMBIENT_EVERY == 0:
            self._poll_ambient(dt * AMBIENT_EVERY)
        if now - self._last_window_poll > WINDOW_POLL_S:
            self._last_window_poll = now
            self._poll_windows()

        px, py = pointer_position()
        mouse = self._scene_from_screen(px, py)
        self._handle_clicks()
        signals = self._step_sim(mouse, dt) if self.views else None
        neural = self._neural_dict() if self.views else None
        self._play_tick(dt, mouse)
        self._update_views(mouse, signals, neural, dt)
        self._consume_food(dt)
        self._after_views(dt)
        return True

    def _handle_clicks(self) -> None:
        """Global sugar-modifier clicks and substrate taps."""
        for click in self.sugar_grab.poll():
            self.drop_sugar(*self._scene_from_screen(click.x, click.y))
        now_mono = time.monotonic()
        for click in self.tap_sense.poll():
            self._handle_tap(click, now_mono)

    def _handle_tap(self, click, now_mono: float) -> None:
        if click.button == 1 and self.views:
            self._left_tap(click, now_mono)
        elif (click.button == 3 and not self.sugar_grab.available
              and click.has_modifier(self.sugar_modifier)):
            self.drop_sugar(*self._scene_from_screen(click.x, click.y))

    def _left_tap(self, click, now_mono: float) -> None:
        if now_mono < self._suppress_tap_until:
            return
        scene = self._scene_from_screen(click.x, click.y)
        if self._near_any_pet(scene):
            return
        if self.playing and self.toy_drop is not None and math.hypot(
                scene[0] - self.toy_drop.x, scene[1] - self.toy_drop.y) < 44:
            return
        self._inject_tap(scene, self.views[0].fly, 0.35 if self.playing else 1.0)

    def _step_sim(self, mouse, dt: float):
        """Transduce cursor/treats into current and step the connectome."""
        first = self.views[0].fly
        loom_l, loom_r, puff = self._compute_loom(first, mouse, dt)
        # Being petted, carried, or playing with the bubble is a trustworthy
        # context: the same cursor is less of a threat.  This only scales the
        # sensory transduction; the connectome still decides what to do.
        loom_gain = 1.0
        if self.playing:
            loom_gain *= 0.25
        if self._drag_view is self.views[0]:
            loom_gain = 0.0
        if self.profile is not None:
            loom_gain *= 1.0 - 0.35 * min(1.0, self.profile.bond / 200.0)
        loom_l *= loom_gain
        loom_r *= loom_gain
        decay = math.exp(-4 * dt)
        self._window_loom_l *= decay
        self._window_loom_r *= decay
        self.sim.loom_l = max(loom_l, self._window_loom_l)
        self.sim.loom_r = max(loom_r, self._window_loom_r)
        self.sim.air_puff = max(puff, self.typing_level * 0.12)
        self.sim.gait_drive = 0.0 if self._drag_view is self.views[0] else first.walking_intensity
        self.sim.gait_phase = first.gait_phase
        smelled = sugar_sense(self.sugar, first.pos_x, first.pos_y,
                              first.heading, first.satiety)
        self.sim.sugar_l = smelled.steer_left
        self.sim.sugar_r = smelled.steer_right
        self.sim.sugar_appetite = smelled.appetite
        self._smelled = smelled
        self.sim.activity_scale = (1 - (1 - self.activity) * 0.35) * (
            0.75 if self.sleepy else 1.0
        )
        self.sim.sensory_gate = 0.55 if self.sleepy else 1.0
        self._loom_override = max(0.0, self._loom_override - dt * 1.2)

        self._ms_accumulator += dt * 1000
        steps = min(50, int(self._ms_accumulator))
        self._ms_accumulator -= steps
        self.sim.step(steps)

        signals = self.signal_builder.make(self.sim, dt)
        signals.tempo = self.tempo
        signals.sleep = self.sleepy
        signals.sugar_smell = smelled.smell
        signals.sugar_contact = smelled.contact is not None
        signals.satiety = first.satiety
        return signals

    def _update_views(self, mouse, signals, neural, dt: float) -> None:
        mon = self.monitor
        for i, view in enumerate(self.views):
            view.fly.terrain = self.terrain
            dragging = view is self._drag_view and view._dragged
            if not dragging:
                view.fly.update(dt, self.bounds, mouse, signals if i == 0 else None)
            if view.soul is not None:
                view.soul.tick(dt, view.fly, signals if i == 0 else None,
                               self.typing_level, self.idle_seconds,
                               neural=neural if i == 0 else None)
            view.draw(mon, neural if i == 0 else None)

    def _consume_food(self, dt: float) -> None:
        # feeding actually consumes the treat it is standing on
        if self.views and self.views[0].fly.state is State.FEEDING:
            drop = self._smelled.contact if self._smelled else None
            if drop is not None and getattr(drop, "edible", True):
                self.sugar.consume(drop, dt)
        self.sugar.tick(dt)
        self._sync_sugar_views()

    def _after_views(self, dt: float) -> None:
        if self._greet_timer > 0:
            self._greet_timer -= dt
            if self._greet_timer <= 0 and not self._greeted:
                self._greeted = True
                if self.soul.bubble_t <= 0.15:
                    self.soul.greet()

        if self._frame % 2 == 0:
            self.brain.draw(dt * 2)

        if self.journal.visible:
            self._journal_acc += dt
            if self._journal_acc >= JOURNAL_EVERY:
                self._journal_acc = 0.0
                self._refresh_journal()

        if self._save_acc >= SAVE_EVERY:
            self._save_acc = 0.0
            try:
                self.profile_store.save(self.profile)
            except Exception:
                pass

    def run(self) -> None:
        GLib.timeout_add(FRAME_MS, self.tick)
        # A plain SIGTERM (kill, logout, CI timeout) should still stop the
        # local LLM server and save the journey.
        try:
            import signal
            for sig in (signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, lambda *_a: GLib.idle_add(self.quit))
        except Exception:
            pass
        try:
            Gtk.main()
        finally:
            self._stop_llm()
            try:
                self.profile_store.save(self.profile)
            except Exception:
                pass
