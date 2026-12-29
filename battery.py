"""Battery status, polled at most once every 30 seconds.

Windows: psutil.sensors_battery() if psutil is installed, otherwise
the native GetSystemPowerStatus API via ctypes (no dependency).
Desktop PCs have no battery -- in that case this returns None and
callers simply hide the battery row. Never raises.
"""
from __future__ import annotations

import ctypes
import time
from dataclasses import dataclass

POLL_INTERVAL_S = 30.0
_cache: dict = {"at": 0.0, "value": None}


@dataclass
class BatteryInfo:
    percent: int            # 0-100
    charging: bool
    plugged_in: bool

    @property
    def state(self) -> str:
        if self.charging:
            return "Charging"
        if self.plugged_in:
            return "Plugged in"
        return "Discharging"

    @property
    def icon(self) -> str:
        # Simple text bar: 10 cells, filled = charge level.
        filled = max(0, min(10, round(self.percent / 10)))
        bar = "█" * filled + "░" * (10 - filled)
        bolt = " ⚡" if self.charging else ""
        return f"[{bar}] {self.percent}%{bolt}"


def _from_psutil():
    try:
        import psutil
    except ImportError:
        return None
    try:
        b = psutil.sensors_battery()
    except Exception:
        return None
    if b is None:
        return None
    return BatteryInfo(percent=int(b.percent),
                        charging=bool(b.power_plugged and b.percent < 100),
                        plugged_in=bool(b.power_plugged))


def _from_windows_api():
    """GetSystemPowerStatus via ctypes. Returns None if no battery."""
    try:
        class _Status(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_byte),
                ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte),
                ("Reserved1", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong),
            ]
        status = _Status()
        ok = ctypes.windll.kernel32.GetSystemPowerStatus(
            ctypes.byref(status))
        if not ok:
            return None
        pct = int(status.BatteryLifePercent)
        if pct == 255:  # 255 = unknown / no battery
            return None
        ac = int(status.ACLineStatus) == 1
        return BatteryInfo(percent=pct, charging=ac and pct < 100,
                           plugged_in=ac)
    except Exception:
        return None


def get_battery() -> BatteryInfo | None:
    """Cached battery reading; at most one real poll per 30 seconds."""
    now = time.monotonic()
    if now - _cache["at"] < POLL_INTERVAL_S:
        return _cache["value"]
    value = _from_psutil()
    if value is None:
        value = _from_windows_api()
    _cache["at"] = now
    _cache["value"] = value
    return value
