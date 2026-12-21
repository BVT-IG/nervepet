"""The character studio: modular parts editor, wardrobe and recovery station."""

from __future__ import annotations

import random

from ..body.fly import Fly
from ..pet.characters import CharacterError, CharacterRegistry, build_custom_skin
from ..pet.parts import (
    PART_GROUPS,
    PART_KEYS,
    STYLE_LABELS,
    default_dna,
    normalize_dna,
)
from ..pet.soul import PetSoul
from ..render.pet_renderer import TILE, make_pet_renderer
from .gtkcompat import Gdk, Gtk
from .overlay import surface_to_pixbuf

_COLOR_LABELS = (
    ("fur", "主毛色"),
    ("light", "高光色"),
    ("belly", "腹部色"),
    ("muzzle", "口鼻色"),
    ("outline", "描边色"),
    ("iris", "虹膜色"),
    ("nose", "鼻头色"),
    ("leg_color", "腿脚色"),
    ("pad", "肉垫色"),
)


def _rgba_widget(rgba) -> Gdk.RGBA:
    out = Gdk.RGBA()
    out.red = float(rgba[0])
    out.green = float(rgba[1])
    out.blue = float(rgba[2])
    out.alpha = 1.0
    return out


class CharacterStudio:
    """A hidden-on-close editor window owned by the running pet."""

    WIDTH = 1040
    HEIGHT = 800

    def __init__(self, registry: CharacterRegistry, on_apply=None, on_changed=None):
        self.registry = registry
        self.on_apply = on_apply
        self.on_changed = on_changed
        self._editing_key: str | None = None
        self._loading = True
        self._init_window()
        self._build_ui()
        self._loading = False
        self._new_character(announce=False)

    # ------------------------------------------------------------- window

    def _init_window(self) -> None:
        self.win = Gtk.Window(title="角色工坊 · NervePet")
        self.win.set_default_size(self.WIDTH, self.HEIGHT)
        self.win.set_resizable(True)
        self.win.connect("delete-event", self._on_delete)

    def _on_delete(self, *_args):
        self.hide()
        return True

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_start(14)
        root.set_margin_end(14)
        root.set_margin_top(12)
        root.set_margin_bottom(12)
        self.notebook = Gtk.Notebook()
        self.notebook.append_page(self._build_editor_page(), Gtk.Label(label="捏一只"))
        self.notebook.append_page(self._build_manager_page(), Gtk.Label(label="衣柜与恢复站"))
        root.pack_start(self.notebook, True, True, 0)
        self.win.add(root)

    # ------------------------------------------------------------- editor

    def _build_editor_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        page.pack_start(self._build_preview_panel(), False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        controls.set_margin_end(4)
        scroll.add(controls)
        page.pack_start(scroll, True, True, 0)
        self._build_identity_controls(controls)
        self._build_lines_controls(controls)
        self._build_part_controls(controls)
        self._build_color_controls(controls)
        self._build_detail_controls(controls)
        self._build_action_controls(controls)
        return page

    def _build_preview_panel(self):
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        left.set_size_request(320, -1)
        self.preview = Gtk.Image()
        self.preview.set_size_request(300, 300)
        left.pack_start(self.preview, False, False, 0)
        self.preview_caption = Gtk.Label()
        self.preview_caption.set_line_wrap(True)
        self.preview_caption.set_xalign(0)
        self.preview_caption.set_max_width_chars(34)
        left.pack_start(self.preview_caption, False, False, 0)
        self.status_label = Gtk.Label()
        self.status_label.set_xalign(0)
        self.status_label.set_line_wrap(True)
        self.status_label.set_max_width_chars(34)
        left.pack_start(self.status_label, False, False, 0)
        return left

    def _build_identity_controls(self, controls) -> None:
        controls.pack_start(self._section("名字"), False, False, 0)
        self.name_entry = Gtk.Entry()
        self.name_entry.set_placeholder_text("给它起个名字…")
        self.name_entry.set_max_length(16)
        self.name_entry.connect("changed", self._on_change)
        controls.pack_start(self.name_entry, False, False, 0)
        self.tagline_entry = Gtk.Entry()
        self.tagline_entry.set_placeholder_text("一句自我介绍（可留空）")
        self.tagline_entry.set_max_length(90)
        self.tagline_entry.connect("changed", self._on_change)
        controls.pack_start(self.tagline_entry, False, False, 0)

    def _build_lines_controls(self, controls) -> None:
        controls.pack_start(self._section("专属台词"), False, False, 0)
        hint = Gtk.Label()
        hint.set_text("一行一句；留空则用固定台词。专属台词会并入固定台词池，AI 开启时共用 25% 槽位。")
        hint.set_xalign(0)
        hint.set_line_wrap(True)
        hint.set_max_width_chars(38)
        controls.pack_start(hint, False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_size_request(-1, 104)
        self.lines_view = Gtk.TextView()
        self.lines_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.lines_view.set_left_margin(6)
        self.lines_view.set_right_margin(6)
        self.lines_view.get_buffer().connect("changed", self._on_change)
        scroll.add(self.lines_view)
        controls.pack_start(scroll, False, False, 0)

    def _build_part_controls(self, controls) -> None:
        controls.pack_start(self._section("拼接零件"), False, False, 0)
        grid = Gtk.Grid()
        grid.set_row_spacing(4)
        grid.set_column_spacing(10)
        self.part_combos: dict[str, Gtk.ComboBoxText] = {}
        for row, (field, label, mapping) in enumerate(PART_GROUPS):
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            grid.attach(text, 0, row, 1, 1)
            combo = Gtk.ComboBoxText()
            for key, part in mapping.items():
                combo.append(key, f"{part.label}（{STYLE_LABELS.get(part.style, part.style)}）")
            combo.connect("changed", self._on_change)
            grid.attach(combo, 1, row, 1, 1)
            self.part_combos[field] = combo
        controls.pack_start(grid, False, False, 0)

    def _build_color_controls(self, controls) -> None:
        controls.pack_start(self._section("颜色"), False, False, 0)
        colors = Gtk.Grid()
        colors.set_row_spacing(4)
        colors.set_column_spacing(10)
        self.color_buttons: dict[str, Gtk.ColorButton] = {}
        for row, (key, label) in enumerate(_COLOR_LABELS):
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            colors.attach(text, 0, row, 1, 1)
            button = Gtk.ColorButton()
            button.set_use_alpha(False)
            button.connect("color-set", self._on_change)
            colors.attach(button, 1, row, 1, 1)
            self.color_buttons[key] = button
        controls.pack_start(colors, False, False, 0)

    def _build_detail_controls(self, controls) -> None:
        controls.pack_start(self._section("比例与细节"), False, False, 0)
        self.scale = self._slider(0.60, 1.30, 0.01)
        self.body_width = self._slider(0.80, 1.20, 0.01)
        self.body_height = self._slider(0.85, 1.15, 0.01)
        self.eye_size = self._slider(0.55, 1.60, 0.01)
        self.blush = self._slider(0.0, 1.80, 0.01)
        for label, scale in (("整体大小", self.scale), ("身体宽度", self.body_width),
                             ("身体高度", self.body_height), ("眼睛大小", self.eye_size),
                             ("腮红", self.blush)):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            text = Gtk.Label(label=label)
            text.set_size_request(76, -1)
            text.set_xalign(0)
            row.pack_start(text, False, False, 0)
            row.pack_start(scale, True, True, 0)
            controls.pack_start(row, False, False, 0)

    def _build_action_controls(self, controls) -> None:
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for label, callback in (
            ("新建", lambda *_: self._new_character()),
            ("随机", lambda *_: self._randomize()),
            ("重置", lambda *_: self._reset_to_default()),
            ("保存角色", lambda *_: self._save(apply=False)),
            ("保存并换上", lambda *_: self._save(apply=True)),
        ):
            button = Gtk.Button(label=label)
            button.connect("clicked", callback)
            actions.pack_start(button, True, True, 0)
        controls.pack_start(actions, False, False, 0)

    def _section(self, text: str):
        label = Gtk.Label()
        label.set_markup(f"<b>{text}</b>")
        label.set_xalign(0)
        return label

    def _slider(self, low: float, high: float, step: float):
        slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, step)
        slider.set_digits(2)
        slider.set_size_request(180, -1)
        slider.set_value((low + high) / 2.0)
        slider.connect("value-changed", self._on_change)
        return slider

    # ------------------------------------------------------------ manager

    def _build_manager_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_margin_start(4)
        page.set_margin_end(4)
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label()
        title.set_markup("<b>衣柜</b>")
        title.set_xalign(0)
        top.pack_start(title, True, True, 0)
        new_button = Gtk.Button(label="新建角色")
        new_button.connect("clicked", lambda *_: self._new_character())
        top.pack_start(new_button, False, False, 0)
        page.pack_start(top, False, False, 0)

        self.manager_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        page.pack_start(self.manager_box, False, False, 0)

        self.recovery_title = Gtk.Label()
        self.recovery_title.set_xalign(0)
        self.recovery_title.set_markup("<b>恢复站</b>")
        page.pack_start(self.recovery_title, False, False, 0)
        self.recovery_usage = Gtk.Label()
        self.recovery_usage.set_xalign(0)
        self.recovery_usage.set_line_wrap(True)
        page.pack_start(self.recovery_usage, False, False, 0)
        clear_btn = Gtk.Button(label="清空恢复站")
        clear_btn.connect("clicked", lambda *_: self._clear_recovery())
        page.pack_start(clear_btn, False, False, 0)
        self.recovery_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        page.pack_start(self.recovery_box, False, False, 0)
        return page

    # ------------------------------------------------------------ lifecycle

    def toggle(self) -> None:
        if self.win.get_visible():
            self.hide()
        else:
            self.show()

    def show(self) -> None:
        self.refresh()
        self.win.show_all()
        self.win.present()

    def hide(self) -> None:
        self.win.hide()

    def refresh(self) -> None:
        self._rebuild_manager()
        self._refresh_recovery()
        self._on_change()

    # ------------------------------------------------------------- editing

    def _new_character(self, announce: bool = True) -> None:
        self._editing_key = None
        self.name_entry.set_text("")
        self.tagline_entry.set_text("")
        self._loading = True
        try:
            self._set_controls(default_dna())
        finally:
            self._loading = False
        if announce:
            self._set_status("从空白零件开始拼一个角色；保存后才会进入衣柜。")
        self._on_change()

    def _reset_to_default(self) -> None:
        lines = self._lines_from_controls()
        dna = default_dna()
        dna["lines"] = lines
        self._loading = True
        try:
            self._set_controls(dna)
        finally:
            self._loading = False
        self._set_status("已恢复为默认零件。")
        self._on_change()

    def _load_skin(self, skin) -> None:
        self._editing_key = skin.key
        self.name_entry.set_text(skin.name)
        self.tagline_entry.set_text(skin.tagline)
        self._loading = True
        try:
            self._set_controls(skin.dna or default_dna())
        finally:
            self._loading = False
        self.notebook.set_current_page(0)
        self._set_status("正在编辑：" + skin.name)
        self._on_change()

    def _set_controls(self, dna: dict) -> None:
        self.lines_view.get_buffer().set_text("\n".join(dna.get("lines") or []))
        for field, combo in self.part_combos.items():
            combo.set_active_id(str(dna.get(field, "")))
        for key, button in self.color_buttons.items():
            button.set_rgba(_rgba_widget(dna["colors"].get(key, (0.5, 0.5, 0.5))))
        self.scale.set_value(float(dna.get("scale", 1.0)))
        self.body_width.set_value(float(dna.get("body_width", 1.0)))
        self.body_height.set_value(float(dna.get("body_height", 1.0)))
        self.eye_size.set_value(float(dna.get("eye_size", 1.0)))
        self.blush.set_value(float(dna.get("blush", 1.0)))

    def _lines_from_controls(self) -> list[str]:
        buffer = self.lines_view.get_buffer()
        start, end = buffer.get_bounds()
        return [line.strip() for line in buffer.get_text(start, end, False).splitlines()
                if line.strip()]

    def _dna_from_controls(self) -> dict:
        colors = {}
        for key, button in self.color_buttons.items():
            rgba = button.get_rgba()
            colors[key] = (rgba.red, rgba.green, rgba.blue)
        return normalize_dna({
            **{field: combo.get_active_id() or "" for field, combo in self.part_combos.items()},
            "lines": self._lines_from_controls(),
            "colors": colors,
            "scale": self.scale.get_value(),
            "body_width": self.body_width.get_value(),
            "body_height": self.body_height.get_value(),
            "eye_size": self.eye_size.get_value(),
            "blush": self.blush.get_value(),
        })

    def _preview_skin(self):
        return build_custom_skin(
            key="preview", name=self.name_entry.get_text() or "我的小宠",
            dna=self._dna_from_controls(),
            tagline=self.tagline_entry.get_text(),
        )

    def _on_change(self, *_args) -> None:
        if self._loading or not hasattr(self, "preview"):
            return
        try:
            skin = self._preview_skin()
            fly = Fly(0.0, 0.0)
            soul = PetSoul(profile=None, skin="capybara")
            renderer = make_pet_renderer(skin, TILE)
            surface = renderer.render(fly, soul)
            self.preview.set_from_pixbuf(surface_to_pixbuf(surface, TILE, TILE))
            self.preview_caption.set_text(
                (self.name_entry.get_text() or "未命名") + " · " + skin.tagline
            )
        except Exception as exc:  # preview must never break the editor
            self.preview_caption.set_text(f"预览失败：{exc}")

    def _randomize(self) -> None:
        lines = self._lines_from_controls()
        dna = default_dna()
        dna["lines"] = lines
        for field, mapping in PART_KEYS.items():
            dna[field] = random.choice(list(mapping))
        dna["colors"]["fur"] = tuple(random.uniform(0.20, 0.95) for _ in range(3))
        dna["colors"]["light"] = tuple(min(1.0, v * 1.18 + 0.06) for v in dna["colors"]["fur"])
        dna["colors"]["belly"] = tuple(min(1.0, v * 1.22 + 0.08) for v in dna["colors"]["fur"])
        dna["colors"]["muzzle"] = tuple(min(1.0, v * 1.12 + 0.10) for v in dna["colors"]["fur"])
        dna["colors"]["leg_color"] = tuple(max(0.0, v * 0.88) for v in dna["colors"]["fur"])
        dna["colors"]["outline"] = tuple(max(0.0, v * 0.34) for v in dna["colors"]["fur"])
        dna["scale"] = random.uniform(0.86, 1.08)
        dna["body_width"] = random.uniform(0.90, 1.10)
        dna["body_height"] = random.uniform(0.93, 1.07)
        dna["eye_size"] = random.uniform(0.85, 1.18)
        dna["blush"] = random.uniform(0.6, 1.35)
        self._loading = True
        try:
            self._set_controls(dna)
        finally:
            self._loading = False
        self._set_status("随机拼了一套零件。喜欢就保存，不喜欢就再随机。")
        self._on_change()

    # --------------------------------------------------------------- saving

    def _save(self, apply: bool = False) -> None:
        name = self.name_entry.get_text().strip()
        dna = self._dna_from_controls()
        tagline = self.tagline_entry.get_text().strip()
        try:
            if self._editing_key:
                skin = self.registry.update_custom(self._editing_key, name, dna, tagline)
            else:
                skin = self.registry.create_custom(name, dna, tagline)
        except CharacterError as exc:
            self._set_status(str(exc))
            return
        self._editing_key = skin.key
        self._set_status(f"已保存：{skin.name}。")
        if self.on_changed is not None:
            self.on_changed()
        self.refresh()
        if apply and self.on_apply is not None:
            self.on_apply(skin.key)

    # ------------------------------------------------------------- manager

    def _clear(self, box) -> None:
        for child in list(box.get_children()):
            box.remove(child)

    def _row(self, text: str, buttons: list[tuple[str, object]]) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        row.pack_start(label, True, True, 0)
        for caption, callback in buttons:
            button = Gtk.Button(label=caption)
            button.connect("clicked", lambda _b, cb=callback: cb())
            row.pack_start(button, False, False, 0)
        return row

    def _rebuild_manager(self) -> None:
        self._clear(self.manager_box)
        for skin in self.registry.entries(include_hidden=False):
            tags = "内置" if skin.builtin else "自定义"
            buttons = [("使用", lambda k=skin.key: self._use(k))]
            if skin.editable:
                buttons.append(("编辑", lambda k=skin.key: self._edit(k)))
            if skin.builtin and skin.locked:
                tags += " · 锁定"
            elif skin.builtin:
                buttons.append(("隐藏", lambda k=skin.key: self._hide(k)))
            else:
                buttons.append(("删到恢复站", lambda k=skin.key: self._delete(k)))
            self.manager_box.pack_start(self._row(f"{skin.name} · {tags}", buttons), False, False, 0)
        self.manager_box.show_all()

    def _refresh_recovery(self) -> None:
        self._clear(self.recovery_box)
        hidden = self.registry.hidden_builtins()
        items = self.registry.recovery_items()
        count, limit, size, limit_bytes = self.registry.recovery_usage()
        self.recovery_usage.set_text(
            f"已隐藏的内置角色 {len(hidden)} 个；删除的自定义角色 {count}/{limit} 个，"
            f"占用 {size / 1024:.1f}/{limit_bytes / 1024 / 1024:.0f} MB。"
            "恢复站满时会自动清理最旧的一项。"
        )
        if hidden:
            self.recovery_box.pack_start(self._section("已隐藏的内置角色"), False, False, 0)
            for skin in hidden:
                self.recovery_box.pack_start(
                    self._row(f"{skin.name}（内置）", [("恢复", lambda k=skin.key: self._restore_builtin(k))]),
                    False, False, 0,
                )
        if items:
            self.recovery_box.pack_start(self._section("已删除的自定义角色"), False, False, 0)
            for item in items:
                self.recovery_box.pack_start(
                    self._row(f"{item.name}（自定义）", [
                        ("恢复", lambda rid=item.rid: self._restore_recovery(rid)),
                        ("永久删除", lambda rid=item.rid: self._purge_recovery(rid)),
                    ]),
                    False, False, 0,
                )
        if not hidden and not items:
            self.recovery_box.pack_start(Gtk.Label(label="恢复站是空的。"), False, False, 0)
        self.recovery_box.show_all()

    def _use(self, key: str) -> None:
        if self.on_apply is not None:
            self.on_apply(key)

    def _edit(self, key: str) -> None:
        skin = self.registry.get(key)
        if skin is not None and skin.editable:
            self._load_skin(skin)

    def _hide(self, key: str) -> None:
        try:
            self.registry.hide_builtin(key)
        except CharacterError as exc:
            self._set_status(str(exc))
            return
        self._after_change()

    def _restore_builtin(self, key: str) -> None:
        try:
            self.registry.restore_builtin(key)
        except CharacterError as exc:
            self._set_status(str(exc))
            return
        self._after_change()

    def _delete(self, key: str) -> None:
        try:
            self.registry.delete_custom(key)
        except CharacterError as exc:
            self._set_status(str(exc))
            return
        if self._editing_key == key:
            self._editing_key = None
        self._after_change()

    def _restore_recovery(self, rid: str) -> None:
        try:
            skin = self.registry.restore_recovery(rid)
        except CharacterError as exc:
            self._set_status(str(exc))
            return
        self._set_status(f"已恢复：{skin.name}")
        self._after_change()

    def _purge_recovery(self, rid: str) -> None:
        self.registry.purge_recovery(rid)
        self._after_change()

    def _clear_recovery(self) -> None:
        self.registry.clear_recovery()
        self._after_change()

    def _after_change(self) -> None:
        if self.on_changed is not None:
            self.on_changed()
        self.refresh()

    def _set_status(self, text: str) -> None:
        self.status_label.set_text(text)
