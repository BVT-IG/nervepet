"""User-created characters: DNA, wardrobe registry and the recovery station.

The built-in skins are still the original procedural artwork.  A custom
character is just identity metadata plus a small JSON DNA dictionary that the
same cairo renderer draws.  Nothing in a character file is executable.

Storage layout (under ``NERVEPET_CHARACTERS`` or the normal XDG data dir)::

    characters/
      state.json                 # hidden built-ins
      user/<custom-id>/character.json
      recovery/<key>-<stamp>/    # deleted custom characters, bounded
        character.json
        meta.json

Deleting a custom character *moves* its directory out of the active wardrobe
into the recovery station.  The station is intentionally bounded: the oldest
entries are pruned once it exceeds either the item count or byte budget.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from .parts import migrate_v1, normalize_dna
from .skins import DEFAULT_SKIN, SKIN_ORDER, SKINS, Skin

RECOVERY_MAX_ITEMS = 12
RECOVERY_MAX_BYTES = 8 * 1024 * 1024
_CUSTOM_PREFIX = "custom-"


class CharacterError(ValueError):
    """A character operation failed for a user-facing reason."""


def default_characters_root() -> Path:
    explicit = os.environ.get("NERVEPET_CHARACTERS")
    if explicit:
        return Path(explicit).expanduser()
    home = os.environ.get("NERVEPET_HOME")
    if home:
        return Path(home).expanduser() / "characters"
    data = os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share")
    return Path(data).expanduser() / "nervepet" / "characters"


def new_custom_key() -> str:
    return _CUSTOM_PREFIX + uuid.uuid4().hex[:10]


def build_custom_skin(*, key: str, name: str, dna: dict,
                      tagline: str = "") -> Skin:
    """Build a renderable custom Skin from modular part DNA."""
    clean_name = (name or "").strip()[:16] or "我的小宠"
    dna = normalize_dna(dna)
    base_skin = SKINS[DEFAULT_SKIN]
    return Skin(
        key=key,
        name=clean_name,
        short=clean_name[:2],
        default_name=clean_name,
        tagline=(tagline or "").strip()[:90] or "用身体、头、眼睛、四腿、尾巴和翅膀拼出来的新朋友。",
        accent=tuple(dna["colors"]["fur"]),
        glow=tuple(dna["colors"]["light"]),
        sound=base_skin.sound,
        emoji=base_skin.emoji,
        dna=dna,
        base="custom",
        builtin=False,
        editable=True,
    )


def _skin_from_dict(raw: dict, fallback_key: str = "") -> Skin | None:
    if not isinstance(raw, dict):
        return None
    key = str(raw.get("key") or fallback_key)
    if not key:
        return None
    name = str(raw.get("name") or "我的小宠")[:16]
    raw_dna = raw.get("dna") if isinstance(raw.get("dna"), dict) else {}
    if int(raw_dna.get("version") or 1) >= 2:
        dna = normalize_dna(raw_dna)
    else:
        dna = migrate_v1(str(raw.get("base") or "capybara"), raw_dna)
    return build_custom_skin(
        key=key, name=name, dna=dna,
        tagline=str(raw.get("tagline") or ""),
    )


def _skin_to_dict(skin: Skin) -> dict:
    return {
        "version": 2,
        "key": skin.key,
        "name": skin.name,
        "short": skin.short,
        "default_name": skin.default_name,
        "tagline": skin.tagline,
        "accent": list(skin.accent),
        "glow": list(skin.glow),
        "sound": skin.sound,
        "emoji": skin.emoji,
        "base": "custom",
        "dna": skin.dna,
    }


@dataclass(frozen=True)
class RecoveryItem:
    rid: str
    key: str
    name: str
    base: str
    deleted_at: float
    path: Path
    size: int


def _directory_size(path: Path) -> int:
    total = 0
    for base, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                pass
    return total


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".character-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=1)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except OSError:
            pass


def _read_json(path: Path) -> dict | None:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        return raw if isinstance(raw, dict) else None
    except (OSError, ValueError, TypeError):
        return None


class CharacterRegistry:
    """The live wardrobe: built-ins, user characters, hidden and deleted."""

    def __init__(self, root: str | Path | None = None,
                 recovery_max_items: int = RECOVERY_MAX_ITEMS,
                 recovery_max_bytes: int = RECOVERY_MAX_BYTES):
        self.root = Path(root).expanduser() if root else default_characters_root()
        self.user_dir = self.root / "user"
        self.recovery_dir = self.root / "recovery"
        self.state_file = self.root / "state.json"
        self.recovery_max_items = max(1, int(recovery_max_items))
        self.recovery_max_bytes = max(1, int(recovery_max_bytes))
        self._hidden: set[str] = set()
        self._custom: dict[str, Skin] = {}
        self.refresh()

    # --------------------------------------------------------------- loading

    def refresh(self) -> None:
        state = _read_json(self.state_file) or {}
        hidden = state.get("hidden", [])
        self._hidden = {str(k) for k in hidden if str(k) in SKINS}
        self._custom = {}
        if self.user_dir.is_dir():
            for entry in sorted(self.user_dir.iterdir()):
                if not entry.is_dir():
                    continue
                raw = _read_json(entry / "character.json")
                skin = _skin_from_dict(raw or {}, fallback_key=entry.name)
                if skin is not None and skin.key not in SKINS:
                    self._custom[skin.key] = skin
        # Enforce the recovery budget even if it was exceeded outside the app.
        self._prune_recovery()

    def get(self, key: str | None) -> Skin | None:
        if not key:
            return None
        if key in self._custom:
            return self._custom[key]
        return SKINS.get(key)

    def custom_entries(self) -> list[Skin]:
        return sorted(self._custom.values(), key=lambda skin: (skin.name.lower(), skin.key))

    def entries(self, include_hidden: bool = False) -> list[Skin]:
        result: list[Skin] = []
        for key in SKIN_ORDER:
            skin = SKINS[key]
            if include_hidden or self.is_visible(skin):
                result.append(skin)
        result.extend(self.custom_entries())
        return result

    def order(self, include_hidden: bool = False) -> list[str]:
        return [skin.key for skin in self.entries(include_hidden=include_hidden)]

    def visible_order(self) -> list[str]:
        return self.order(include_hidden=False)

    def is_hidden(self, key: str) -> bool:
        return key in self._hidden and key in SKINS

    def is_visible(self, skin: Skin) -> bool:
        return skin.locked or not self.is_hidden(skin.key)

    def hidden_builtins(self) -> list[Skin]:
        return [SKINS[k] for k in SKIN_ORDER if self.is_hidden(k)]

    def default_visible_key(self) -> str:
        if self.is_visible(SKINS[DEFAULT_SKIN]):
            return DEFAULT_SKIN
        for key in SKIN_ORDER:
            if self.is_visible(SKINS[key]):
                return key
        return "fly"  # fly is locked and always visible

    # ---------------------------------------------------------- built-in hide

    def hide_builtin(self, key: str) -> None:
        skin = SKINS.get(key)
        if skin is None:
            raise CharacterError("没有这个内置角色")
        if skin.locked:
            raise CharacterError("初代小飞已锁定，不能隐藏")
        if not skin.builtin:
            raise CharacterError("不是内置角色")
        self._hidden.add(key)
        self._save_state()

    def restore_builtin(self, key: str) -> None:
        if key not in SKINS:
            raise CharacterError("没有这个内置角色")
        self._hidden.discard(key)
        self._save_state()

    def _save_state(self) -> None:
        _write_json(self.state_file, {"version": 1, "hidden": sorted(self._hidden)})

    # -------------------------------------------------------- custom creation

    def create_custom(self, name: str, dna: dict, tagline: str = "") -> Skin:
        key = new_custom_key()
        while key in SKINS or key in self._custom or (self.user_dir / key).exists():
            key = new_custom_key()
        skin = build_custom_skin(key=key, name=name, dna=dna, tagline=tagline)
        self._write_custom(skin)
        self.refresh()
        return self._custom.get(key, skin)

    def update_custom(self, key: str, name: str, dna: dict,
                      tagline: str = "") -> Skin:
        if key not in self._custom:
            raise CharacterError("只能编辑自定义角色")
        skin = build_custom_skin(key=key, name=name, dna=dna, tagline=tagline)
        self._write_custom(skin)
        self.refresh()
        return self._custom.get(key, skin)

    def _write_custom(self, skin: Skin) -> None:
        directory = self.user_dir / skin.key
        directory.mkdir(parents=True, exist_ok=True)
        _write_json(directory / "character.json", _skin_to_dict(skin))

    # ---------------------------------------------------------- custom delete

    def delete_custom(self, key: str) -> RecoveryItem | None:
        skin = self._custom.get(key)
        if skin is None:
            raise CharacterError("只能删除自定义角色")
        source = self.user_dir / key
        if not source.exists():
            self.refresh()
            raise CharacterError("角色文件已经不存在")
        stamp = int(time.time() * 1000)
        rid = f"{key}-{stamp}"
        dest = self.recovery_dir / rid
        suffix = 1
        while dest.exists():
            rid = f"{key}-{stamp}-{suffix}"
            dest = self.recovery_dir / rid
            suffix += 1
        self.recovery_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(dest))
        meta = {
            "version": 1,
            "key": skin.key,
            "name": skin.name,
            "base": skin.base,
            "deleted_at": time.time(),
        }
        _write_json(dest / "meta.json", meta)
        self._prune_recovery()
        self.refresh()
        for item in self.recovery_items():
            if item.rid == rid:
                return item
        return None

    # --------------------------------------------------------- recovery station

    def _recovery_items(self) -> list[RecoveryItem]:
        items: list[RecoveryItem] = []
        if not self.recovery_dir.is_dir():
            return items
        for entry in self.recovery_dir.iterdir():
            if not entry.is_dir():
                continue
            meta = _read_json(entry / "meta.json") or {}
            raw = _read_json(entry / "character.json") or {}
            skin = _skin_from_dict(raw, fallback_key=str(meta.get("key") or ""))
            if skin is None:
                continue
            items.append(RecoveryItem(
                rid=entry.name,
                key=skin.key,
                name=skin.name,
                base=skin.base,
                deleted_at=float(meta.get("deleted_at") or entry.stat().st_mtime),
                path=entry,
                size=_directory_size(entry),
            ))
        return items

    def recovery_items(self) -> list[RecoveryItem]:
        return sorted(self._recovery_items(), key=lambda item: item.deleted_at)

    def _prune_recovery(self) -> list[RecoveryItem]:
        items = self.recovery_items()
        while len(items) > self.recovery_max_items:
            victim = items.pop(0)
            shutil.rmtree(victim.path, ignore_errors=True)
        total = sum(item.size for item in items)
        while items and total > self.recovery_max_bytes:
            victim = items.pop(0)
            total -= victim.size
            shutil.rmtree(victim.path, ignore_errors=True)
        return items

    def recovery_usage(self) -> tuple[int, int, int, int]:
        items = self.recovery_items()
        return len(items), self.recovery_max_items, sum(i.size for i in items), self.recovery_max_bytes

    def restore_recovery(self, rid: str) -> Skin:
        item = next((i for i in self.recovery_items() if i.rid == rid), None)
        if item is None:
            raise CharacterError("恢复站里没有这个角色")
        dest = self.user_dir / item.key
        if dest.exists():
            raise CharacterError("衣柜里已经有同名角色，先处理它再恢复")
        self.user_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(item.path), str(dest))
        try:
            (dest / "meta.json").unlink()
        except OSError:
            pass
        self.refresh()
        found = self._custom.get(item.key)
        if found is None:
            raise CharacterError("角色文件损坏，无法恢复")
        return found

    def purge_recovery(self, rid: str) -> None:
        item = next((i for i in self.recovery_items() if i.rid == rid), None)
        if item is not None:
            shutil.rmtree(item.path, ignore_errors=True)

    def clear_recovery(self) -> None:
        for item in self.recovery_items():
            shutil.rmtree(item.path, ignore_errors=True)


_REGISTRY: CharacterRegistry | None = None
_REGISTRY_ROOT: Path | None = None


def get_registry() -> CharacterRegistry:
    global _REGISTRY, _REGISTRY_ROOT
    root = default_characters_root()
    if _REGISTRY is None or _REGISTRY_ROOT != root:
        reset_character_registry()
        _REGISTRY = CharacterRegistry(root)
        _REGISTRY_ROOT = root
    return _REGISTRY


def reset_character_registry() -> None:
    global _REGISTRY, _REGISTRY_ROOT
    _REGISTRY = None
    _REGISTRY_ROOT = None


def character_exists(key: str | None) -> bool:
    return bool(key) and get_registry().get(str(key)) is not None


def character_visible(key: str | None) -> bool:
    if not key:
        return False
    skin = get_registry().get(str(key))
    return bool(skin and get_registry().is_visible(skin))
