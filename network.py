"""Live download / upload speed from local network counters.

This is NOT a speed test: it never uploads or downloads test data.
It samples the OS network byte counters once per second and reports
the delta, i.e. how fast *your* PC is actually transferring right now
(Spotify streaming, a download, a video call, ...).

Primary source: psutil.net_io_counters(). If psutil is missing there
is no portable stdlib counter on Windows, so the reading is None and
callers show "—" instead of crashing.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

SAMPLE_INTERVAL_S = 1.0


def format_speed(bytes_per_s: float) -> str:
    """KB/s under 1 MB/s, MB/s above, 1 decimal place."""
    if bytes_per_s < 1024 * 1024:
        return f"{bytes_per_s / 1024:.1f} KB/s"
    return f"{bytes_per_s / (1024 * 1024):.1f} MB/s"


@dataclass
class NetSpeed:
    down: float = 0.0   # bytes / second
    up: float = 0.0

    @property
    def display(self) -> str:
        return f"↓ {format_speed(self.down)}  ↑ {format_speed(self.up)}"


class NetMonitor:
    def __init__(self):
        self._last_at: float = 0.0
        self._last_recv = 0
        self._last_sent = 0
        self._last = NetSpeed()
        self._available: bool | None = None

    def _counters(self):
        try:
            import psutil
        except ImportError:
            return None
        try:
            c = psutil.net_io_counters()
            return c.bytes_recv, c.bytes_sent
        except Exception:
            return None

    def sample(self) -> NetSpeed | None:
        """Return the latest speed; samples counters at most 1x/second."""
        now = time.monotonic()
        if now - self._last_at < SAMPLE_INTERVAL_S:
            return self._last if self._available else None
        self._last_at = now
        counters = self._counters()
        if counters is None:
            self._available = False
            return None
        self._available = True
        recv, sent = counters
        if self._last_recv:
            # Real elapsed time since the previous sample (~1s).
            dt = max(now - getattr(self, "_prev_at", now), 0.01)
            self._last = NetSpeed(
                down=max(0.0, (recv - self._last_recv) / dt),
                up=max(0.0, (sent - self._last_sent) / dt),
            )
        self._prev_at = now
        self._last_recv, self._last_sent = recv, sent
        return self._last
