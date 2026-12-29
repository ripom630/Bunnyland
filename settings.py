"""Settings for Bunnyland.

Stored as JSON next to the app (next to main.py when run from source,
next to the .exe when frozen). All Windows-only behaviour is guarded.
"""
from __future__ import annotations

import json
import os
import sys

DEFAULTS = {
    "island_position": "top-center",   # top-center | top-left | top-right
    "island_y": 8,
    "theme": "dark",
    "lyric_style": "Neon",
    "poll_interval_ms": 500,           # SMTC poll, max 2x / second
    "show_clock_widget": True,
    "show_system_widget": True,
    "start_with_windows": False,
    "lyrics_enabled": True,
    "notifications_enabled": True,  # song-change popup + recent list
}


def app_dir() -> str:
    """Directory the app lives in (source dir, or exe dir when frozen)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def settings_path() -> str:
    return os.path.join(app_dir(), "bunnyland-settings.json")


class Settings:
    def __init__(self, path: str | None = None):
        self.path = path or settings_path()
        self.data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                for key, value in saved.items():
                    if key in DEFAULTS:
                        self.data[key] = value
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass

    def save(self) -> None:
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def get(self, key: str):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        if key in DEFAULTS:
            self.data[key] = value
            self.save()

    # -- Start with Windows (registry Run key, Windows only) --------------
    def apply_startup(self) -> bool:
        """Create/remove the Run key. Returns True if it ran on Windows."""
        if os.name != "nt":
            return False
        try:
            import winreg
        except ImportError:
            return False
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            if getattr(sys, "frozen", False):
                target = f'"{sys.executable}"'
            else:
                target = (
                    f'"{sys.executable}" '
                    f'"{os.path.join(app_dir(), "main.py")}"'
                )
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, key_path, 0,
                winreg.KEY_SET_VALUE,
            ) as key:
                if self.get("start_with_windows"):
                    winreg.SetValueEx(key, "Bunnyland", 0,
                                      winreg.REG_SZ, target)
                else:
                    try:
                        winreg.DeleteValue(key, "Bunnyland")
                    except FileNotFoundError:
                        pass
            return True
        except OSError:
            return False
