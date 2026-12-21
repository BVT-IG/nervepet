"""Tray menu + generated panel icons for the neural pets.

GNOME dropped GtkStatusIcon and does not implement the tray protocol itself,
but Ubuntu ships the ``ubuntu-appindicators`` shell extension and
libayatana-appindicator, which together provide the same thing over
``org.kde.StatusNotifierWatcher``.  If the indicator is unavailable the app
still runs, so construction failing is not fatal — see :attr:`Tray.available`.

The icons are drawn here, procedurally, so the panel always shows the current
skin's face instead of a generic placeholder.
"""

from __future__ import annotations

import math
import os

import cairo
import gi

from .gtkcompat import Gtk
from ..pet.skins import SKIN_ORDER


def _icon_dir() -> str:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    d = os.path.join(base, "nervepet")
    os.makedirs(d, exist_ok=True)
    return d


def _ellipse(cr, cx, cy, rx, ry, fill=None, stroke=None, lw=2.0, rot=0.0):
    cr.save()
    cr.translate(cx, cy)
    if rot:
        cr.rotate(rot)
    cr.scale(rx, ry)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()
    if fill:
        cr.set_source_rgba(*fill)
        if stroke:
            cr.fill_preserve()
        else:
            cr.fill()
    if stroke:
        cr.set_source_rgba(*stroke)
        cr.set_line_width(lw)
        cr.stroke()


def _face_capybara(cr, c, out):
    fur = (0.77, 0.59, 0.39, 1)
    muzzle = (0.91, 0.78, 0.58, 1)
    for ex in (c - 15, c + 15):
        _ellipse(cr, ex, c - 16, 7.0, 8.0, fur, out, 1.5)
    _ellipse(cr, c, c + 4, 22, 21, fur, out, 1.8)
    _ellipse(cr, c + 9, c + 10, 14, 10, muzzle, out, 1.3)
    _ellipse(cr, c - 9, c - 4, 3.0, 3.6, (0.15, 0.10, 0.07, 1))
    _ellipse(cr, c + 9, c - 4, 3.0, 3.6, (0.15, 0.10, 0.07, 1))
    _ellipse(cr, c + 17, c + 8, 4.0, 3.0, (0.25, 0.16, 0.11, 1))
    _ellipse(cr, c, c - 19, 7.5, 7.0, (1.0, 0.63, 0.20, 1), (0.62, 0.34, 0.10, 1), 1.2)
    cr.set_source_rgba(0.35, 0.58, 0.28, 1)
    cr.save(); cr.translate(c + 1, c - 25); cr.rotate(-0.5); cr.scale(5, 2.5)
    cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore(); cr.fill()


def _face_yier(cr, c, out):
    for ex in (c - 15, c + 15):
        _ellipse(cr, ex, c - 16, 9.0, 9.0, (0.09, 0.08, 0.09, 1))
    _ellipse(cr, c, c + 3, 22, 21, (0.99, 0.98, 0.95, 1), out, 1.5)
    for ex in (c - 9, c + 9):
        _ellipse(cr, ex, c - 3, 8.0, 9.0, (0.09, 0.08, 0.09, 1))
        _ellipse(cr, ex, c - 3, 3.2, 3.8, (1, 1, 1, 0.95))
        _ellipse(cr, ex, c - 2.5, 1.6, 2.0, (0.2, 0.15, 0.13, 1))
    _ellipse(cr, c, c + 9, 2.5, 2.0, (0.09, 0.08, 0.09, 1))
    cr.set_source_rgba(0.35, 0.55, 0.28, 1)
    cr.save(); cr.translate(c + 16, c - 24); cr.rotate(-0.5); cr.scale(7, 2.6)
    cr.arc(0, 0, 1, 0, 2 * math.pi); cr.restore(); cr.fill()
    _ellipse(cr, c - 14, c + 6, 4.5, 2.6, (1.0, 0.55, 0.62, 0.5))
    _ellipse(cr, c + 14, c + 6, 4.5, 2.6, (1.0, 0.55, 0.62, 0.5))


def _face_nailong(cr, c, out):
    yellow = (1.0, 0.82, 0.36, 1)
    for ex, rot in ((c - 13, -0.25), (c + 13, 0.25)):
        cr.save(); cr.translate(ex, c - 22); cr.rotate(rot)
        cr.move_to(-5, 5); cr.line_to(1, -8); cr.line_to(6, 5); cr.close_path()
        cr.set_source_rgba(0.98, 0.63, 0.24, 1); cr.fill_preserve()
        cr.set_source_rgba(*out); cr.set_line_width(1.4); cr.stroke(); cr.restore()
    _ellipse(cr, c, c + 3, 22, 21, yellow, out, 1.8)
    _ellipse(cr, c + 9, c + 10, 13, 9.5, (1.0, 0.94, 0.72, 1), out, 1.2)
    _ellipse(cr, c - 9, c - 4, 5.5, 6.5, (1, 0.99, 0.95, 1), out, 1.2)
    _ellipse(cr, c + 9, c - 4, 5.5, 6.5, (1, 0.99, 0.95, 1), out, 1.2)
    _ellipse(cr, c - 9, c - 3, 3.0, 3.6, (0.35, 0.22, 0.12, 1))
    _ellipse(cr, c + 9, c - 3, 3.0, 3.6, (0.35, 0.22, 0.12, 1))
    _ellipse(cr, c + 16, c + 8, 3.8, 2.8, (0.25, 0.16, 0.11, 1))
    cr.set_source_rgba(0.93, 0.35, 0.28, 1)
    cr.rectangle(c - 20, c + 17, 40, 7)
    cr.fill()


def _face_bee(cr, c, out):
    for sx in (-1, 1):
        cr.set_source_rgba(0.25, 0.17, 0.08, 1)
        cr.set_line_width(2.0)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(c + sx * 10, c - 17)
        cr.line_to(c + sx * 14, c - 27)
        cr.stroke()
        _ellipse(cr, c + sx * 14, c - 28, 3.0, 3.0, (0.25, 0.17, 0.08, 1))
    _ellipse(cr, c, c + 2, 21, 19, (1.0, 0.78, 0.18, 1), out, 1.6)
    for sx in (-11, 0, 11):
        cr.set_source_rgba(0.24, 0.17, 0.08, 0.9)
        cr.rectangle(c + sx - 2.5, c - 12, 5, 27)
        cr.fill()
    for ex in (c - 8, c + 8):
        _ellipse(cr, ex, c - 3, 4.0, 5.0, (0.95, 0.94, 0.88, 1), out, 1.1)
        _ellipse(cr, ex, c - 2, 2.0, 2.4, (0.30, 0.20, 0.10, 1))
    _ellipse(cr, c, c + 9, 3.0, 2.0, (0.45, 0.25, 0.10, 1))


def _face_mouse(cr, c, out):
    for ex in (c - 14, c + 14):
        _ellipse(cr, ex, c - 18, 10, 10, (0.64, 0.60, 0.56, 1), out, 1.3)
        _ellipse(cr, ex, c - 18, 5.5, 5.5, (0.95, 0.63, 0.66, 1))
    _ellipse(cr, c, c + 2, 20, 19, (0.64, 0.60, 0.56, 1), out, 1.6)
    for ex in (c - 8, c + 8):
        _ellipse(cr, ex, c - 4, 3.6, 4.6, (0.95, 0.94, 0.88, 1), out, 1.0)
        _ellipse(cr, ex, c - 3, 1.8, 2.2, (0.25, 0.18, 0.13, 1))
    _ellipse(cr, c, c + 8, 4.2, 3.4, (0.95, 0.63, 0.66, 1), out, 1.0)
    for sx in (-1, 1):
        cr.set_source_rgba(0.29, 0.25, 0.22, 0.6)
        cr.set_line_width(1.0)
        for dy in (-2, 2):
            cr.move_to(c + sx * 17, c + 8 + dy * 0.3)
            cr.line_to(c + sx * 28, c + 7 + dy)
            cr.stroke()


def _face_cat(cr, c, out):
    for ex, flip in ((c - 13, -1), (c + 13, 1)):
        cr.save(); cr.translate(ex, c - 18); cr.rotate(flip * 0.14)
        cr.move_to(-9, 7); cr.line_to(0, -13); cr.line_to(9, 7); cr.close_path()
        cr.set_source_rgba(0.95, 0.66, 0.32, 1); cr.fill_preserve()
        cr.set_source_rgba(*out); cr.set_line_width(1.3); cr.stroke()
        cr.move_to(-5, 4); cr.line_to(0, -7); cr.line_to(5, 4); cr.close_path()
        cr.set_source_rgba(0.98, 0.66, 0.70, 0.75); cr.fill(); cr.restore()
    _ellipse(cr, c, c + 3, 21, 20, (0.95, 0.66, 0.32, 1), out, 1.6)
    _ellipse(cr, c + 5, c + 10, 11, 8, (1.0, 0.91, 0.80, 1), out, 1.0)
    for ex in (c - 8, c + 8):
        _ellipse(cr, ex, c - 3, 3.8, 4.8, (0.95, 0.94, 0.88, 1), out, 1.0)
        _ellipse(cr, ex, c - 2, 2.0, 2.4, (0.30, 0.20, 0.10, 1))
    cr.move_to(c, c + 7); cr.line_to(c - 3, c + 11); cr.line_to(c + 3, c + 11); cr.close_path()
    cr.set_source_rgba(0.98, 0.66, 0.70, 1); cr.fill()


def _face_dog(cr, c, out):
    for ex, flip in ((c - 17, -1), (c + 17, 1)):
        _ellipse(cr, ex, c - 5, 8, 16, (0.62, 0.42, 0.27, 1), out, 1.3, rot=flip * 0.18)
    _ellipse(cr, c, c + 3, 21, 20, (0.72, 0.49, 0.31, 1), out, 1.6)
    _ellipse(cr, c + 7, c + 10, 13, 10, (0.98, 0.88, 0.74, 1), out, 1.1)
    for ex in (c - 8, c + 8):
        _ellipse(cr, ex, c - 3, 3.8, 4.8, (0.95, 0.94, 0.88, 1), out, 1.0)
        _ellipse(cr, ex, c - 2, 2.0, 2.4, (0.30, 0.20, 0.10, 1))
    _ellipse(cr, c + 16, c + 8, 4.0, 3.2, (0.28, 0.18, 0.11, 1))
    cr.move_to(c + 6, c + 18); cr.curve_to(c + 8, c + 28, c + 15, c + 28, c + 18, c + 18)
    cr.set_source_rgba(0.98, 0.62, 0.65, 1); cr.fill()


def _face_fly(cr, c, out):
    for side in (-1, 1):
        cr.save(); cr.translate(c + side * 8, c - 2); cr.rotate(side * 0.55)
        cr.scale(4.5, 9)
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(0.95, 0.95, 0.95, 0.45); cr.fill()
    _ellipse(cr, c, c + 10, 8, 12, (0.95, 0.94, 0.90, 1))
    _ellipse(cr, c, c - 2, 7, 8, (0.95, 0.94, 0.90, 1))
    _ellipse(cr, c, c - 13, 6, 5, (0.95, 0.94, 0.90, 1))
    for ex in (c - 3, c + 3):
        _ellipse(cr, ex, c - 14, 1.8, 2.2, (0.62, 0.10, 0.07, 1))


def _face_generic(cr, c, out):
    _ellipse(cr, c, c + 8, 13, 11, (1.0, 0.72, 0.55, 1))
    for dx, dy in ((-14, -8), (-5, -15), (5, -15), (14, -8)):
        _ellipse(cr, c + dx, c + dy, 5.5, 6.5, (1.0, 0.72, 0.55, 1))
    _ellipse(cr, c, c + 4, 12, 10, (1.0, 0.90, 0.80, 0.35))


_FACE_DRAWERS = {
    "capybara": _face_capybara,
    "yier": _face_yier,
    "nailong": _face_nailong,
    "bee": _face_bee,
    "mouse": _face_mouse,
    "cat": _face_cat,
    "dog": _face_dog,
    "fly": _face_fly,
}


def _draw_face(cr, skin: str, size: int):
    c = size / 2.0
    out = (0.27, 0.19, 0.14, 1)
    _FACE_DRAWERS.get(skin, _face_generic)(cr, c, out)


def ensure_icon(name: str = "nervepet", skin: str | None = None) -> tuple[str, str]:
    """Draw a panel icon for one skin and return (directory, icon name).

    Cached under ``~/.cache/nervepet``.  The file is only regenerated when it
    is missing, so the panel icon is instant on the next launch.
    """
    d = _icon_dir()
    path = os.path.join(d, f"{name}.png")
    if not os.path.exists(path):
        size = 64
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        cr = cairo.Context(surf)
        cr.set_antialias(cairo.ANTIALIAS_GOOD)
        _draw_face(cr, skin or "", size)
        surf.write_to_png(path)
    return d, name


try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as AppIndicator

    _HAVE_INDICATOR = True
except (ValueError, ImportError):  # pragma: no cover - depends on the desktop
    AppIndicator = None
    _HAVE_INDICATOR = False


class Tray:
    def __init__(self, title: str, subtitle: str, actions: dict,
                 icon: str | None = None, submenus: dict | None = None):
        self.available = _HAVE_INDICATOR
        self.title = title
        self.menu = Gtk.Menu()
        self._items: dict[str, Gtk.MenuItem] = {}
        self._skin_items: dict[str, Gtk.MenuItem] = {}
        self._submenu_entries: dict[str, list[tuple]] = {}
        self._submenu_keys: dict[str, list[str]] = {}
        self._submenu_parents: dict[str, Gtk.MenuItem] = {}
        self._submenu_menus: dict[str, Gtk.Menu] = {}
        self._build_menu(title, subtitle, actions, submenus)
        self._install_indicator(icon)

    def _build_menu(self, title: str, subtitle: str, actions: dict,
                    submenus: dict | None) -> None:
        header = Gtk.MenuItem(label=title)
        header.set_sensitive(False)
        self.menu.append(header)
        info = Gtk.MenuItem(label=subtitle)
        info.set_sensitive(False)
        self.menu.append(info)
        self._header = header
        self._info = info
        self.menu.append(Gtk.SeparatorMenuItem())
        for key, value in actions.items():
            label, callback = value
            if label is None:
                self.menu.append(Gtk.SeparatorMenuItem())
                continue
            # A third element can mark the item as part of the skin radio group.
            is_skin = len(value) > 2 and value[2]
            item = Gtk.MenuItem(label=label)
            item.connect("activate", callback)
            self.menu.append(item)
            self._items[key] = item
            if is_skin:
                self._skin_items[key] = item
        for key, (label, entries) in (submenus or {}).items():
            if label is None:
                self.menu.append(Gtk.SeparatorMenuItem())
                continue
            parent = Gtk.MenuItem(label=label)
            sub = Gtk.Menu()
            self._submenu_parents[key] = parent
            self._submenu_menus[key] = sub
            self._fill_submenu(key, entries)
            sub.show_all()
            parent.set_submenu(sub)
            self.menu.append(parent)
        self.menu.show_all()

    def _fill_submenu(self, key: str, entries: list[tuple]) -> None:
        """Replace the children of an existing submenu (e.g. after a new skin)."""
        sub = self._submenu_menus.get(key)
        if sub is None:
            return
        for child in list(sub.get_children()):
            sub.remove(child)
        for old_key in self._submenu_keys.get(key, []):
            self._items.pop(old_key, None)
            self._skin_items.pop(old_key, None)
        self._submenu_entries[key] = list(entries)
        self._submenu_keys[key] = [entry[0] for entry in entries if entry[1] is not None]
        for skey, slabel, callback, *rest in entries:
            if slabel is None:
                sub.append(Gtk.SeparatorMenuItem())
                continue
            item = Gtk.MenuItem(label=slabel)
            item.connect("activate", callback)
            sub.append(item)
            self._items[skey] = item
            if rest and rest[0]:
                self._skin_items[skey] = item
        sub.show_all()

    def set_submenu(self, key: str, entries: list[tuple]) -> None:
        """Rebuild a named submenu without recreating the tray indicator."""
        self._fill_submenu(key, entries)
        parent = self._submenu_parents.get(key)
        if parent is not None:
            parent.set_submenu(self._submenu_menus[key])

    def _install_indicator(self, icon: str | None) -> None:
        self.indicator = None
        if not _HAVE_INDICATOR:
            return
        # v2: the reference-driven redesigns must not pick up stale icons
        # that older builds cached under the old names.
        for _skin in SKIN_ORDER:
            ensure_icon(f"nervepet-v3-{_skin}", skin=_skin)
        icon_dir, icon_name = ensure_icon(icon or "nervepet-v3", skin="capybara")
        self.indicator = AppIndicator.Indicator.new_with_path(
            "nervepet", icon_name,
            AppIndicator.IndicatorCategory.APPLICATION_STATUS, icon_dir,
        )
        self.indicator.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        self.indicator.set_title(self.title)
        self.indicator.set_label("🐾", "🐾")
        self.indicator.set_menu(self.menu)

    def set_header(self, title: str, subtitle: str | None = None) -> None:
        self.title = title
        self._header.set_label(title)
        if subtitle is not None:
            self._info.set_label(subtitle)

    def set_label(self, key: str, text: str) -> None:
        if key in self._items:
            self._items[key].set_label(text)

    def set_visible(self, key: str, visible: bool) -> None:
        if key in self._items:
            self._items[key].set_visible(visible)

    def set_icon(self, skin: str) -> None:
        """Swap the panel icon to the current skin's face."""
        if self.indicator is None:
            return
        _dir, name = ensure_icon(f"nervepet-v3-{skin}", skin=skin)
        try:
            self.indicator.set_icon_full(name, self.title)
        except Exception:
            try:
                self.indicator.set_icon(name)
            except Exception:
                pass

    def set_skin_marks(self, current: str, keys: dict[str, str]) -> None:
        """Put a check mark on the current skin's menu entry."""
        for key, item in self._skin_items.items():
            skin_key = keys.get(key, "")
            base = item.get_label().lstrip("✓ ").strip()
            mark = "✓ " if skin_key == current else "   "
            item.set_label(mark + base)
