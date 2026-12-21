"""Start-at-login support for NervePet.

Linux uses the XDG autostart directory; Windows uses the per-user
``HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run`` key.  The actual
launch command is resolved at runtime so the same code works for a source
checkout, a ``.deb`` install, and a portable/Windows bundle.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

APP_NAME = "NervePet"
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# ---------------------------------------------------------------- command

def launch_command() -> list[str]:
    """Best available command that starts this same installation."""
    override = os.environ.get("NERVEPET_LAUNCHER")
    if override:
        return [override]
    if getattr(sys, "frozen", False):
        return [sys.executable]
    installed = shutil.which("nervepet")
    if installed:
        return [os.path.abspath(installed)]
    root = Path(__file__).resolve().parents[2]
    run_sh = root / "run.sh"
    if run_sh.exists():
        return [str(run_sh)]
    return [sys.executable, "-m", "nervepet"]


def _desktop_quote(arg: str) -> str:
    if arg and not any(ch in arg for ch in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    return '"' + (arg.replace("\\", "\\\\").replace('"', '\\"')
                  .replace("`", "\\`").replace("$", "\\$")) + '"'


def _desktop_exec(args: list[str]) -> str:
    return " ".join(_desktop_quote(a) for a in args)


# ------------------------------------------------------------------ linux

def desktop_path() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME")
                or (Path.home() / ".config"))
    return base / "autostart" / "nervepet.desktop"


def _desktop_text(args: list[str]) -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=NervePet\n"
        "Name[zh_CN]=神经小宠\n"
        "Comment=A living FlyWire connectome desktop pet\n"
        "Comment[zh_CN]=一块真实连接组驱动的桌宠\n"
        f"Exec={_desktop_exec(args)}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def _linux_enabled() -> bool:
    path = desktop_path()
    if not path.exists():
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if "Hidden=true" in text or "X-GNOME-Autostart-enabled=false" in text:
        return False
    return "Exec=" in text


def _linux_enable() -> None:
    path = desktop_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_desktop_text(launch_command()), encoding="utf-8")


def _linux_disable() -> None:
    try:
        desktop_path().unlink()
    except FileNotFoundError:
        pass


# ---------------------------------------------------------------- windows

def _windows_enabled() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_READ) as key:
            try:
                winreg.QueryValueEx(key, APP_NAME)
                return True
            except FileNotFoundError:
                return False
    except OSError:
        return False


def _windows_enable() -> None:
    import winreg
    command = subprocess.list2cmdline(launch_command())
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command)


def _windows_disable() -> None:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, APP_NAME)
    except FileNotFoundError:
        pass


# ------------------------------------------------------------------- api

def is_enabled() -> bool:
    if os.name == "nt":
        return _windows_enabled()
    if sys.platform.startswith("linux"):
        return _linux_enabled()
    return False


def set_enabled(enabled: bool) -> None:
    if os.name == "nt":
        if enabled:
            _windows_enable()
        else:
            _windows_disable()
        return
    if sys.platform.startswith("linux"):
        if enabled:
            _linux_enable()
        else:
            _linux_disable()
        return
    raise RuntimeError("autostart is only implemented for Linux and Windows")


def status() -> dict:
    if os.name == "nt":
        entry = f"HKCU\\{_RUN_KEY}\\{APP_NAME}"
    else:
        entry = str(desktop_path())
    return {
        "enabled": is_enabled(),
        "entry": entry,
        "command": launch_command(),
    }
