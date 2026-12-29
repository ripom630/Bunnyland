"""Bunnyland v1 -- entry point.

Lightweight Dynamic Island + lyrics app for Windows, built for a
4 GB laptop: tkinter only for UI, no Electron, no webview, no ads,
no telemetry, no account. Run:  python main.py
"""
from __future__ import annotations

import sys
import tkinter as tk

from island import IslandApp
from settings import Settings


def _start_tray(root: tk.Tk, app: IslandApp):
    """Optional system-tray icon (pystray + Pillow, if installed).
    The app works fully without it; closing the island quits."""
    try:
        import pystray  # type: ignore
        from PIL import Image, ImageDraw  # type: ignore
    except Exception:
        return None
    img = Image.new("RGB", (64, 64), "black")
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 20, 56, 44], fill="white")
    def _show(icon, item):
        root.after(0, root.deiconify)
    def _quit(icon, item):
        icon.stop()
        root.after(0, app.quit)
    menu = pystray.Menu(
        pystray.MenuItem("Show island", _show),
        pystray.MenuItem("Quit Bunnyland", _quit))
    icon = pystray.Icon("Bunnyland", img, "Bunnyland", menu)
    import threading
    threading.Thread(target=icon.run, daemon=True).start()
    return icon


def main() -> int:
    settings = Settings()
    root = tk.Tk()
    root.title("Bunnyland")
    # The pill is the main window; hide the taskbar button clutter by
    # keeping it borderless (see island.py). Withdrawing would hide it.
    app = IslandApp(root, settings)
    _start_tray(root, app)
    root.protocol("WM_DELETE_WINDOW", app.quit)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
