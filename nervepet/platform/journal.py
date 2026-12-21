"""A small, warm "pet journal" window.

This is the one normal application window: a portrait, the live neural
telemetry that explains the pet's behaviour, accumulated statistics, skin
switcher, rename box, achievement shelf and the diary of remembered moments.
It is opened from the tray and hidden rather than destroyed on close.
"""

from __future__ import annotations

import time
from datetime import datetime

import cairo

from ..pet.profile import ACHIEVEMENTS, ACHIEVEMENT_BY_ID, level_info
from ..pet.characters import get_registry
from ..pet.skins import MAIN_SKINS, get_skin
from .gtkcompat import Gtk
from .overlay import surface_to_pixbuf

_CSS = b"""
#journal { background-color: #fff8ee; }
#journal label { color: #47332a; }
#journal .card {
  background-color: #ffffff;
  border-radius: 18px;
  border: 1px solid #f2e3cf;
  padding: 12px;
}
#journal .title { font-size: 22px; font-weight: 700; color: #47332a; }
#journal .subtitle { font-size: 12px; color: #997b65; }
#journal .big { font-size: 16px; font-weight: 600; color: #47332a; }
#journal .value { font-size: 14px; color: #5c4033; }
#journal .muted { font-size: 11px; color: #ac917c; }
#journal .badge { font-size: 12px; color: #5c4033; }
#journal .head { font-size: 14px; font-weight: 700; color: #47332a; }
#journal .now { font-size: 13px; font-weight: 600; color: #b06a2c; }
#journal .entry {
  background-image: none;
  background-color: #fffdf8;
  color: #47332a;
  border: 1px solid #e7d5bf;
  border-radius: 10px;
  padding: 4px 8px;
  caret-color: #b7793f;
}
#journal button {
  background-image: none;
  background-color: #ffe9cc;
  color: #5c4033;
  border: 1px solid #f0d5b0;
  border-radius: 14px;
  padding: 5px 12px;
}
#journal button:hover { background-color: #ffdfb4; }
#journal .current { background-color: #ffc978; color: #5a3518; font-weight: 700; }
#journal progressbar trough { background-color: #f3e6d4; border-radius: 5px; }
#journal progressbar progress { background-color: #f0a95c; border-radius: 5px; }
"""


class JournalWindow:
    WIDTH = 600
    HEIGHT = 900

    def __init__(self, on_skin=None, on_rename=None):
        self.on_skin = on_skin
        self.on_rename = on_rename
        self._visible = False
        self._init_window()
        self.win.add(self._build_root())
        self._last_skin = None
        self._last_name = None
        self._last_memory_key = None

    def _init_window(self) -> None:
        self.win = Gtk.Window(title="小宠手账 · NervePet")
        self.win.set_name("journal")
        self.win.set_default_size(self.WIDTH, self.HEIGHT)
        self.win.set_resizable(True)
        self.win.connect("delete-event", self._on_delete)
        # The stylesheet is scoped with #journal so it cannot paint the pet
        # overlays or the brain window (both rely on the global transparent
        # window rule that the overlay module installs).
        provider = Gtk.CssProvider()
        provider.load_from_data(_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            self.win.get_screen(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def _build_root(self):
        root = Gtk.ScrolledWindow()
        root.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        outer.set_margin_start(16)
        outer.set_margin_end(16)
        outer.set_margin_top(16)
        outer.set_margin_bottom(16)
        self._build_identity(outer)
        self._build_skins(outer)
        self._build_stats(outer)
        self._build_neural(outer)
        self._build_achievements(outer)
        self._build_memories(outer)
        root.add(outer)
        return root

    def _build_identity(self, outer) -> None:
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.portrait = Gtk.Image()
        self.portrait.set_size_request(150, 150)
        top.pack_start(self.portrait, False, False, 0)

        ident = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.name_label = Gtk.Label()
        self.name_label.set_xalign(0)
        self.name_label.get_style_context().add_class("title")
        ident.pack_start(self.name_label, False, False, 0)

        self.level_label = Gtk.Label()
        self.level_label.set_xalign(0)
        self.level_label.get_style_context().add_class("big")
        ident.pack_start(self.level_label, False, False, 0)

        self.tagline = Gtk.Label()
        self.tagline.set_xalign(0)
        self.tagline.set_line_wrap(True)
        self.tagline.set_max_width_chars(34)
        self.tagline.get_style_context().add_class("subtitle")
        ident.pack_start(self.tagline, False, False, 0)

        self.bond_bar = Gtk.ProgressBar()
        self.bond_bar.set_size_request(220, -1)
        ident.pack_start(self.bond_bar, False, False, 4)

        rename_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.name_entry = Gtk.Entry()
        self.name_entry.set_placeholder_text("给它起个名字…")
        self.name_entry.set_width_chars(12)
        self.name_entry.get_style_context().add_class("entry")
        self.name_entry.connect("activate", self._rename)
        rename_row.pack_start(self.name_entry, False, False, 0)
        rename_btn = Gtk.Button(label="改名")
        rename_btn.connect("clicked", self._rename)
        rename_row.pack_start(rename_btn, False, False, 0)
        ident.pack_start(rename_row, False, False, 4)
        top.pack_start(ident, True, True, 0)
        outer.pack_start(top, False, False, 0)

    def _build_skins(self, outer) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.get_style_context().add_class("card")
        title = Gtk.Label()
        title.set_xalign(0)
        title.set_markup("<b>换装间</b>")
        title.get_style_context().add_class("head")
        card.pack_start(title, False, False, 0)
        self.skin_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.skin_buttons: dict[str, Gtk.Button] = {}
        self._skin_buttons_ready = False
        card.pack_start(self.skin_row, False, False, 0)
        outer.pack_start(card, False, False, 0)
        self._rebuild_skin_buttons()

    def _rebuild_skin_buttons(self) -> None:
        for child in list(self.skin_row.get_children()):
            self.skin_row.remove(child)
        self.skin_buttons = {}
        skins = get_registry().entries(include_hidden=False)
        for skin in skins:
            button = Gtk.Button(label=skin.name)
            button.connect("clicked", lambda _b, k=skin.key: self._pick_skin(k))
            self.skin_row.pack_start(button, True, True, 0)
            self.skin_buttons[skin.key] = button
        self.skin_row.show_all()
        self._skin_buttons_ready = True

    def _build_stats(self, outer) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card.get_style_context().add_class("card")
        head = Gtk.Label()
        head.set_xalign(0)
        head.set_markup("<b>一起的日子</b>")
        head.get_style_context().add_class("head")
        card.pack_start(head, False, False, 0)
        self._stat_labels: dict[str, Gtk.Label] = {}
        rows = (
            ("time", "陪伴时长"), ("pettings", "被摸摸"),
            ("treats", "吃掉小饼干"), ("plays", "追到的泡泡"),
            ("gf", "巨纤维放电"), ("skins", "见过的形态"),
        )
        for key, label in rows:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            k = Gtk.Label(label=label)
            k.set_xalign(0)
            k.get_style_context().add_class("muted")
            k.set_size_request(110, -1)
            v = Gtk.Label()
            v.set_xalign(0)
            v.get_style_context().add_class("value")
            row.pack_start(k, False, False, 0)
            row.pack_start(v, True, True, 0)
            card.pack_start(row, False, False, 0)
            self._stat_labels[key] = v
        outer.pack_start(card, False, False, 0)

    def _build_neural(self, outer) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        card.get_style_context().add_class("card")
        head = Gtk.Label()
        head.set_xalign(0)
        head.set_markup("<b>此刻的它 · 实时神经脉冲</b>")
        head.get_style_context().add_class("head")
        card.pack_start(head, False, False, 0)
        self.neural_source = Gtk.Label()
        self.neural_source.set_xalign(0)
        self.neural_source.set_line_wrap(True)
        self.neural_source.get_style_context().add_class("muted")
        self.neural_source.set_text(
            "668 个真实神经元 · 18,968 条真实突触 · 1 kHz · FlyWire v783"
        )
        card.pack_start(self.neural_source, False, False, 0)
        self.now_label = Gtk.Label()
        self.now_label.set_xalign(0)
        self.now_label.set_line_wrap(True)
        self.now_label.get_style_context().add_class("now")
        card.pack_start(self.now_label, False, False, 0)
        self._neural_labels: dict[str, Gtk.Label] = {}
        rows = (
            ("loom", "LC4 / LPLC2 逼近检测"), ("dna", "DNa01/02 左右转向"),
            ("fwd", "DNp09 前进指令"), ("groom", "DNg11 理毛指令"),
            ("gf", "DNp02/04/11 逃逸指令"), ("pop", "全回路平均放电"),
        )
        for key, label in rows:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            k = Gtk.Label(label=label)
            k.set_xalign(0)
            k.get_style_context().add_class("muted")
            k.set_size_request(150, -1)
            v = Gtk.Label()
            v.set_xalign(0)
            v.get_style_context().add_class("value")
            row.pack_start(k, False, False, 0)
            row.pack_start(v, True, True, 0)
            card.pack_start(row, False, False, 0)
            self._neural_labels[key] = v
        outer.pack_start(card, False, False, 0)

    def _build_achievements(self, outer) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.get_style_context().add_class("card")
        self.ach_head = Gtk.Label()
        self.ach_head.set_xalign(0)
        self.ach_head.set_markup("<b>成就</b>")
        self.ach_head.get_style_context().add_class("head")
        card.pack_start(self.ach_head, False, False, 0)
        self.ach_label = Gtk.Label()
        self.ach_label.set_xalign(0)
        self.ach_label.set_line_wrap(True)
        self.ach_label.set_max_width_chars(56)
        self.ach_label.get_style_context().add_class("badge")
        card.pack_start(self.ach_label, False, False, 0)
        outer.pack_start(card, False, False, 0)

    def _build_memories(self, outer) -> None:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.get_style_context().add_class("card")
        head = Gtk.Label()
        head.set_xalign(0)
        head.set_markup("<b>回忆</b>")
        head.get_style_context().add_class("head")
        card.pack_start(head, False, False, 0)
        self.memory_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.pack_start(self.memory_box, False, False, 0)
        outer.pack_start(card, False, False, 0)

    # ------------------------------------------------------------- events

    def _on_delete(self, *_):
        self.hide()
        return True

    def _pick_skin(self, key: str) -> None:
        if self.on_skin is not None:
            self.on_skin(key)

    def _rename(self, *_):
        if self.on_rename is None:
            return
        name = self.name_entry.get_text().strip()
        if name:
            self.on_rename(name[:16])

    # ------------------------------------------------------------- update

    def set_portrait(self, surface: cairo.ImageSurface) -> None:
        try:
            self.portrait.set_from_pixbuf(surface_to_pixbuf(surface, surface.get_width(),
                                                            surface.get_height()))
        except Exception:
            pass

    def refresh(self, profile, neural: dict | None = None, portrait=None,
                skin_key: str | None = None, state_text: str | None = None) -> None:
        skin = get_skin(skin_key or profile.skin)
        self._refresh_identity(profile, skin)
        if portrait is not None:
            self.set_portrait(portrait)
        self._refresh_stats(profile)
        self._refresh_neural(profile, neural, state_text)
        self._refresh_achievements(profile)
        self._refresh_memories(profile)

    def _refresh_identity(self, profile, skin) -> None:
        info = level_info(profile.bond)
        self.name_label.set_text(profile.name)
        nxt = info["next"]
        bond_text = f"Lv.{info['level']} · {info['title']}"
        if nxt is not None:
            bond_text += f"   ·   亲密 {int(profile.bond)} / {int(nxt)}"
        self.level_label.set_text(bond_text)
        self.tagline.set_text(skin.tagline)
        self.bond_bar.set_fraction(info["progress"])
        registry = get_registry()
        visible_keys = registry.visible_order()
        rebuilt = list(self.skin_buttons) != visible_keys
        if rebuilt:
            self._rebuild_skin_buttons()
        if rebuilt or self._last_skin != skin.key:
            self._last_skin = skin.key
            for key, button in self.skin_buttons.items():
                button.set_label(("✓ " if key == skin.key else "") + get_skin(key).name)
                ctx = button.get_style_context()
                if key == skin.key:
                    ctx.add_class("current")
                else:
                    ctx.remove_class("current")
        if self._last_name != profile.name:
            self._last_name = profile.name
            self.name_entry.set_text(profile.name)

    def _refresh_stats(self, profile) -> None:
        s = profile
        self._stat_labels["time"].set_text(s.companion_time())
        self._stat_labels["pettings"].set_text(f"{s.pettings} 次")
        self._stat_labels["treats"].set_text(f"{s.treats} 块")
        self._stat_labels["plays"].set_text(f"{s.plays} 个")
        self._stat_labels["gf"].set_text(f"{s.gf_spikes} 次")
        self._stat_labels["skins"].set_text(
            f"{len([x for x in s.seen_skins if x in MAIN_SKINS])} / {len(MAIN_SKINS)}"
        )

    def _refresh_neural(self, profile, neural: dict | None,
                        state_text: str | None) -> None:
        if state_text:
            self.now_label.set_text(state_text)
        if not neural:
            return
        self._neural_labels["loom"].set_text(f"{neural.get('loom', 0.0):.1f} Hz")
        self._neural_labels["dna"].set_text(
            f"L {neural.get('dna_l', 0.0):.1f} Hz  ·  R {neural.get('dna_r', 0.0):.1f} Hz"
        )
        self._neural_labels["fwd"].set_text(f"{neural.get('fwd', 0.0):.1f} Hz")
        self._neural_labels["groom"].set_text(f"{neural.get('groom', 0.0):.1f} Hz")
        self._neural_labels["gf"].set_text(
            f"{neural.get('gf', 0.0):.1f} Hz  ·  累计 {profile.gf_spikes} 次"
        )
        self._neural_labels["pop"].set_text(
            f"{neural.get('pop', 0.0):.2f} Hz / 神经元"
        )

    def _refresh_achievements(self, profile) -> None:
        unlocked = [ACHIEVEMENT_BY_ID[a] for a in profile.unlocked
                    if a in ACHIEVEMENT_BY_ID]
        self.ach_head.set_markup(f"<b>成就 · {len(unlocked)} / {len(ACHIEVEMENTS)}</b>")
        if unlocked:
            self.ach_label.set_text(
                "  ·  ".join(f"{a['icon']} {a['title']}" for a in unlocked)
            )
        else:
            self.ach_label.set_text("还没有解锁成就。摸摸它，故事就开始了。")

    def _refresh_memories(self, profile) -> None:
        mems = list(reversed(profile.memories[-10:]))
        key = (len(profile.memories), mems[0].get("time") if mems else 0)
        if key == self._last_memory_key:
            return
        self._last_memory_key = key
        for child in self.memory_box.get_children():
            child.destroy()
        for m in mems:
            self.memory_box.pack_start(self._memory_row(m), False, False, 0)
        self.memory_box.show_all()

    def _memory_row(self, memory: dict):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        icon = Gtk.Label(label=memory.get("icon", "·"))
        icon.set_valign(Gtk.Align.START)
        text = Gtk.Label()
        text.set_xalign(0)
        text.set_line_wrap(True)
        text.set_max_width_chars(52)
        text.get_style_context().add_class("value")
        try:
            stamp = datetime.fromtimestamp(float(memory.get("time", time.time())))
            when = stamp.strftime("%m-%d %H:%M")
        except (ValueError, OSError):
            when = ""
        text.set_text(f"{when}  {memory.get('text', '')}")
        row.pack_start(icon, False, False, 0)
        row.pack_start(text, True, True, 0)
        return row

    # ------------------------------------------------------------ control

    @property
    def visible(self) -> bool:
        return self._visible

    def show(self) -> None:
        self._visible = True
        self.win.show_all()
        self.win.present()

    def hide(self) -> None:
        self._visible = False
        self.win.hide()

    def toggle(self) -> None:
        self.hide() if self._visible else self.show()
