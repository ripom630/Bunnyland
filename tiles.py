"""Quick tiles for the expanded island panel (3x2 grid).

Rule: never fake a toggle. A tile either toggles something directly
with a safe, no-admin method, or it honestly opens the right Windows
Settings page. State is shown only when it can actually be read.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
from dataclasses import dataclass


def open_settings(uri: str) -> None:
    """Open a Windows Settings page, e.g. ms-settings:bluetooth."""
    if os.name == "nt":
        try:
            os.startfile(uri)  # type: ignore[attr-defined]
        except Exception:
            pass


def _powershell(script: str, timeout: int = 5) -> str:
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        return (out.stdout or "").strip()
    except Exception:
        return ""


# ------------------------------------------------------------------ Wi-Fi --
def wifi_state() -> str:
    out = _powershell(
        "(Get-NetAdapter -Name '*Wi-Fi*' -ErrorAction SilentlyContinue "
        "| Select-Object -First 1 Status).Status")
    return {"Up": "On", "Disconnected": "Off",
            "Disabled": "Off"}.get(out, "Open" if out else "—")


def wifi_action() -> None:
    open_settings("ms-settings:network-wifi")


# -------------------------------------------------------------- Bluetooth --
def bluetooth_state() -> str:
    out = _powershell(
        "(Get-Service bthserv -ErrorAction SilentlyContinue).Status")
    return "On" if out == "Running" else "—"


def bluetooth_action() -> None:
    open_settings("ms-settings:bluetooth")


# ------------------------------------------------------------- Brightness --
def brightness_state() -> str:
    out = _powershell(
        "(Get-CimInstance -Namespace root/wmi -ClassName "
        "WmiMonitorBrightness -ErrorAction SilentlyContinue "
        "| Select-Object -First 1 -ExpandProperty CurrentBrightness)")
    return f"{out}%" if out.isdigit() else "—"


def brightness_action() -> None:
    """Cycle 40 -> 70 -> 100%. WMI brightness works on most laptops
    without admin; if it fails, fall back to the Display settings."""
    cur = brightness_state().rstrip("%")
    nxt = {"40": 70, "70": 100}.get(cur, 40)
    out = _powershell(
        f"(Get-WmiObject -Namespace root/wmi -Class "
        f"WmiMonitorBrightnessMethods -ErrorAction SilentlyContinue "
        f"| Select-Object -First 1).WmiSetBrightness(1, {nxt})")
    if not out:
        open_settings("ms-settings:display")


# ----------------------------------------------------------------- Volume --
def volume_action() -> None:
    """Mute / unmute via the standard VK_VOLUME_MUTE key (no admin)."""
    if os.name != "nt":
        return
    try:
        VK_VOLUME_MUTE = 0xAD
        ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
        ctypes.windll.user32.keybd_event(VK_VOLUME_MUTE, 0, 2, 0)
    except Exception:
        open_settings("ms-settings:sound")


# ------------------------------------------------------- Dark mode (real) --
def dark_mode_state() -> str:
    if os.name != "nt":
        return "—"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion"
                            r"\Themes\Personalize") as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "Dark" if val == 0 else "Light"
    except Exception:
        return "—"


def dark_mode_action() -> None:
    """Toggle AppsUseLightTheme + SystemUsesLightTheme (HKCU, no admin)
    and broadcast the change so Windows repaints."""
    if os.name != "nt":
        return
    try:
        import winreg
        path = (r"Software\Microsoft\Windows\CurrentVersion"
                r"\Themes\Personalize")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0,
                            winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
            try:
                cur, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            except FileNotFoundError:
                cur = 1
            new = 0 if cur == 1 else 1
            winreg.SetValueEx(key, "AppsUseLightTheme", 0,
                              winreg.REG_DWORD, new)
            winreg.SetValueEx(key, "SystemUsesLightTheme", 0,
                              winreg.REG_DWORD, new)
        # WM_SETTINGCHANGE broadcast ("ImmersiveColorSet")
        HWND_BROADCAST, WM_SETTINGCHANGE = 0xFFFF, 0x001A
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST, WM_SETTINGCHANGE, 0,
            "ImmersiveColorSet", 2, 1000, None)
    except Exception:
        open_settings("ms-settings:personalization")


# ------------------------------------------------------------ Do Not Disturb
def dnd_action() -> None:
    """Windows has no supported no-admin DND toggle from plain Python,
    so this honestly opens Focus / Notifications settings."""
    open_settings("ms-settings:quiethours")


@dataclass
class Tile:
    label: str
    icon: str
    state_fn: object = None   # () -> str, or None
    action_fn: object = None  # () -> None

    def state(self) -> str:
        if self.state_fn is None:
            return ""
        try:
            return str(self.state_fn())  # type: ignore[operator]
        except Exception:
            return "—"

    def action(self) -> None:
        if self.action_fn is not None:
            self.action_fn()  # type: ignore[operator]


def get_tiles() -> list[Tile]:
    """3x2 grid, in display order."""
    return [
        Tile("Wi-Fi", "📶", wifi_state, wifi_action),
        Tile("Bluetooth", "🔵", bluetooth_state, bluetooth_action),
        Tile("Brightness", "🔆", brightness_state, brightness_action),
        Tile("Volume", "🔊", None, volume_action),
        Tile("Dark mode", "🌙", dark_mode_state, dark_mode_action),
        Tile("Do Not Disturb", "🔕", None, dnd_action),
    ]
