"""Desktop widgets: clock + system (CPU / RAM / battery / net speed).

Both are small borderless, draggable Toplevel windows that sit on
the desktop. They update once a second (battery is cached at 30s
inside battery.py, net speed is sampled at most 1x/second).
"""
from __future__ import annotations

import ctypes
import datetime
import tkinter as tk

from battery import get_battery
from network import NetMonitor

BG, FG, MUTED = "#14141a", "#f2f2f2", "#9a9aa5"


def get_cpu_ram() -> tuple[float | None, float | None]:
    """(cpu %, ram %) -- psutil first, ctypes fallback for RAM."""
    cpu = ram = None
    try:
        import psutil
        cpu = float(psutil.cpu_percent(interval=None))
        ram = float(psutil.virtual_memory().percent)
        return cpu, ram
    except Exception:
        pass
    # RAM fallback on Windows: GlobalMemoryStatusEx via ctypes.
    try:
        class _Mem(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = _Mem()
        m.dwLength = ctypes.sizeof(_Mem)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            ram = float(m.dwMemoryLoad)
    except Exception:
        pass
    return cpu, ram


class _Draggable(tk.Toplevel):
    def __init__(self, master, title: str, x: int, y: int):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=BG)
        self.geometry(f"+{x}+{y}")
        self.title(title)
        self._dx = self._dy = 0
        self.bind("<Button-1>", self._down)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<Button-3>", lambda e: self.destroy())

    def _down(self, e):
        self._dx, self._dy = e.x, e.y

    def _drag(self, e):
        self.geometry(f"+{self.winfo_x() + e.x - self._dx}"
                      f"+{self.winfo_y() + e.y - self._dy}")


class ClockWidget(_Draggable):
    def __init__(self, master, x: int = 40, y: int = 40):
        super().__init__(master, "Bunnyland Clock", x, y)
        self.time_lbl = tk.Label(self, font=("Segoe UI", 28, "bold"),
                                 bg=BG, fg=FG)
        self.date_lbl = tk.Label(self, font=("Segoe UI", 11),
                                 bg=BG, fg=MUTED)
        self.time_lbl.pack(padx=16, pady=(10, 0))
        self.date_lbl.pack(padx=16, pady=(0, 10))
        self._tick()

    def _tick(self):
        now = datetime.datetime.now()
        self.time_lbl.config(text=now.strftime("%H:%M"))
        self.date_lbl.config(text=now.strftime("%A, %d %B %Y"))
        self.after(1000, self._tick)


class SystemWidget(_Draggable):
    def __init__(self, master, net: NetMonitor | None = None,
                 x: int = 40, y: int = 180):
        super().__init__(master, "Bunnyland System", x, y)
        self.net = net or NetMonitor()
        self.lbl = tk.Label(self, font=("Segoe UI", 11), bg=BG, fg=FG,
                            justify="left", anchor="w")
        self.lbl.pack(padx=14, pady=10)
        self._tick()

    def _tick(self):
        cpu, ram = get_cpu_ram()
        lines = [
            f"CPU  {cpu:.0f}%" if cpu is not None else "CPU  —",
            f"RAM  {ram:.0f}%" if ram is not None else "RAM  —",
        ]
        batt = get_battery()
        if batt is not None:
            lines.append(f"🔋 {batt.percent}%  {batt.state}")
        speed = self.net.sample()
        lines.append(speed.display if speed else "↓ —  ↑ —")
        self.lbl.config(text="\n".join(lines))
        self.after(1000, self._tick)
