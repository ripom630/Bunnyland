"""Dynamic Island pill + expanded panel + fullscreen lyrics.

The pill is a borderless always-on-top window at the top-centre.
Clicking it toggles the expanded panel. The panel holds playback
controls, seek bar, battery + net speed, quick tiles, the
notification centre (recent song changes), and settings.
"""
from __future__ import annotations

import datetime
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from battery import get_battery
from lyrics import Lyrics, LyricsFetcher
from media import MediaInfo, MediaManager
from network import NetMonitor
from settings import Settings
from styles import STYLE_NAMES, get_style, next_style, prev_style
from tiles import get_tiles
from widgets import ClockWidget, SystemWidget

BG, FG, MUTED, ACCENT = "#0b0b0f", "#f2f2f2", "#9a9aa5", "#7c7cff"


def fmt_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class SongNotification(tk.Toplevel):
    """Small non-intrusive popup, bottom-right, ~4 seconds, no focus,
    no sound. Shows title / artist (+ album art if we have a file)."""

    def __init__(self, master, info: MediaInfo):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        # Do not steal focus: transient + withdraw/show trick is not
        # needed for a Toplevel with overrideredirect on Windows;
        # we simply never call focus().
        self.configure(bg="#1c1c22")
        w, h = 320, 76
        x = self.winfo_screenwidth() - w - 16
        y = self.winfo_screenheight() - h - 48
        self.geometry(f"{w}x{h}+{x}+{y}")
        tk.Label(self, text="♪  Now playing", font=("Segoe UI", 9),
                 bg="#1c1c22", fg=MUTED, anchor="w").pack(
                     fill="x", padx=12, pady=(8, 0))
        tk.Label(self, text=info.title or "Unknown title",
                 font=("Segoe UI", 12, "bold"), bg="#1c1c22", fg=FG,
                 anchor="w").pack(fill="x", padx=12)
        sub = info.artist
        if info.album:
            sub += f"  •  {info.album}"
        tk.Label(self, text=sub, font=("Segoe UI", 10),
                 bg="#1c1c22", fg=MUTED, anchor="w").pack(
                     fill="x", padx=12, pady=(0, 8))
        self.after(4000, self._fade)

    def _fade(self):
        # Simple fade-out in 5 steps, then destroy. Guarded so a
        # platform without -alpha support still closes cleanly.
        try:
            alpha = self.attributes("-alpha") - 0.2
            if alpha <= 0:
                self.destroy()
            else:
                self.attributes("-alpha", alpha)
                self.after(60, self._fade)
        except Exception:
            self.destroy()


class FullscreenLyrics(tk.Toplevel):
    """Fullscreen lyrics with 5 cyclable styles."""

    def __init__(self, master, app: "IslandApp"):
        super().__init__(master)
        self.app = app
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Right>", lambda e: self._cycle(1))
        self.bind("<Left>", lambda e: self._cycle(-1))
        self.bind("<space>", lambda e: app.media.toggle())
        self.style_name = app.settings.get("lyric_style")
        self._build()
        self._tick()

    def _build(self):
        self.style = get_style(self.style_name)
        self.configure(bg=self.style["bg"])
        top = tk.Frame(self, bg=self.style["bg"])
        top.pack(fill="x", padx=24, pady=16)
        self.title_lbl = tk.Label(top, bg=self.style["bg"],
                                  fg=self.style["current"],
                                  font=(self.style["font"], 22, "bold"))
        self.title_lbl.pack(side="left")
        hint = tk.Label(top, text="← → style   •   Esc close   •   Space play/pause",
                        bg=self.style["bg"], fg=self.style["muted"],
                        font=(self.style["font"], 11))
        hint.pack(side="right")
        self.style_lbl = tk.Label(self, bg=self.style["bg"],
                                  fg=self.style["accent"],
                                  font=(self.style["font"], 12))
        self.style_lbl.pack()
        self.lines_frame = tk.Frame(self, bg=self.style["bg"])
        self.lines_frame.pack(expand=True, fill="both", padx=40, pady=10)
        self.line_labels: list[tk.Label] = []
        for _ in range(5):
            lbl = tk.Label(self.lines_frame, bg=self.style["bg"],
                           fg=self.style["fg"],
                           font=(self.style["font"], 20), wraplength=900)
            lbl.pack(pady=6)
            self.line_labels.append(lbl)

    def _cycle(self, direction: int):
        self.style_name = (next_style(self.style_name) if direction > 0
                           else prev_style(self.style_name))
        self.app.settings.set("lyric_style", self.style_name)
        for widget in (self, self.lines_frame):
            widget.configure(bg=get_style(self.style_name)["bg"])
        self._build_refresh()

    def _build_refresh(self):
        self.style = get_style(self.style_name)
        self.configure(bg=self.style["bg"])
        for lbl in self.line_labels:
            lbl.configure(bg=self.style["bg"],
                          font=(self.style["font"], 20))

    def _tick(self):
        if not self.winfo_exists():
            return
        info = self.app.current_info
        lyrics = self.app.current_lyrics
        self.title_lbl.config(text=info.display or "Nothing playing")
        self.style_lbl.config(text=f"Style: {self.style_name}  "
                                   f"({STYLE_NAMES.index(self.style_name) + 1}/{len(STYLE_NAMES)})")
        if lyrics and lyrics.synced:
            idx = lyrics.line_at(info.position)
            for i, lbl in enumerate(self.line_labels):
                line_no = idx - 2 + i
                if 0 <= line_no < len(lyrics.synced):
                    line = lyrics.synced[line_no]
                    is_cur = line_no == idx
                    lbl.config(
                        text=line.text,
                        fg=self.style["current"] if is_cur else self.style["fg"],
                        font=(self.style["font"],
                              self.style["current_size"] if is_cur
                              else self.style["size"],
                              "bold" if is_cur else "normal"))
                else:
                    lbl.config(text="")
        elif lyrics and lyrics.plain:
            self.line_labels[2].config(text=lyrics.plain[:400],
                                       fg=self.style["fg"],
                                       font=(self.style["font"], 16))
            for i, lbl in enumerate(self.line_labels):
                if i != 2:
                    lbl.config(text="")
        else:
            self.line_labels[2].config(text="No lyrics found",
                                       fg=self.style["muted"],
                                       font=(self.style["font"], 18))
            for i, lbl in enumerate(self.line_labels):
                if i != 2:
                    lbl.config(text="")
        self.after(250, self._tick)


class IslandApp:
    def __init__(self, root: tk.Tk, settings: Settings):
        self.root = root
        self.settings = settings
        self.media = MediaManager()
        self.lyrics_fetcher = LyricsFetcher()
        self.net = NetMonitor()
        self.current_info = MediaInfo()
        self.current_lyrics = Lyrics()
        self._last_track_key = ""
        self._seeking = False
        self.recent: list[tuple[str, str]] = []  # (time, "Title — Artist")
        self.expanded: tk.Toplevel | None = None
        self.fullscreen: FullscreenLyrics | None = None
        self.widgets_open: list[tk.Toplevel] = []
        self._build_pill()
        self._poll()

    # ---------------------------------------------------------------- pill --
    def _build_pill(self):
        root = self.root
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        w, h = 420, 44
        x = (root.winfo_screenwidth() - w) // 2
        root.geometry(f"{w}x{h}+{x}+{int(self.settings.get('island_y'))}")
        self.pill_label = tk.Label(
            root, text="🐰  ♪  Nothing playing", font=("Segoe UI", 11),
            bg="black", fg="white", anchor="w")
        self.pill_label.pack(fill="both", expand=True, padx=18)
        self.pill_label.bind("<Button-1>", lambda e: self.toggle_expanded())
        root.bind("<Button-1>", lambda e: self.toggle_expanded())

    # ------------------------------------------------------------ expanded --
    def toggle_expanded(self):
        if self.expanded and self.expanded.winfo_exists():
            self.expanded.destroy()
            self.expanded = None
            return
        self._build_expanded()

    def _build_expanded(self):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=BG)
        w, h = 440, 560
        x = (win.winfo_screenwidth() - w) // 2
        win.geometry(f"{w}x{h}+{x}+60")
        self.expanded = win

        info = self.current_info
        tk.Label(win, text="🐰 Bunnyland", font=("Segoe UI", 10),
                 bg=BG, fg=MUTED).pack(pady=(10, 0))
        self.exp_title = tk.Label(win, text=info.display,
                                  font=("Segoe UI", 13, "bold"),
                                  bg=BG, fg=FG, wraplength=400)
        self.exp_title.pack(pady=(12, 2))
        self.exp_sub = tk.Label(win, text=info.album or self.media.mode,
                                font=("Segoe UI", 10), bg=BG, fg=MUTED)
        self.exp_sub.pack()

        # Seek bar
        self.seek_var = tk.DoubleVar(value=0)
        self.seek = ttk.Scale(win, from_=0, to=100, variable=self.seek_var,
                              orient="horizontal", length=380,
                              command=lambda v: self._on_seek_drag())
        self.seek.pack(pady=8)
        self.seek.bind("<ButtonRelease-1>",
                       lambda e: self.media.seek(self.seek_var.get()))
        self.time_lbl = tk.Label(win, text="0:00 / 0:00",
                                 font=("Segoe UI", 10), bg=BG, fg=MUTED)
        self.time_lbl.pack()

        btns = tk.Frame(win, bg=BG)
        btns.pack(pady=6)
        for text, cmd in [("⏮", self.media.previous),
                          ("⏯  Play / Pause", self.media.toggle),
                          ("⏭", self.media.next)]:
            tk.Button(btns, text=text, command=cmd, bg="#22222a",
                      fg=FG, font=("Segoe UI", 11),
                      relief="flat", padx=10, pady=4).pack(side="left", padx=4)

        # Battery + net speed row
        self.sys_lbl = tk.Label(win, text="—", font=("Segoe UI", 11),
                                bg=BG, fg=FG, justify="left")
        self.sys_lbl.pack(pady=4)

        # Quick tiles, 3x2
        tk.Label(win, text="Quick tiles", font=("Segoe UI", 11, "bold"),
                 bg=BG, fg=FG, anchor="w").pack(fill="x", padx=16, pady=(8, 2))
        grid = tk.Frame(win, bg=BG)
        grid.pack(padx=12)
        self._tile_labels: dict[str, tk.Label] = {}
        for i, tile in enumerate(get_tiles()):
            cell = tk.Frame(grid, bg="#1c1c22", padx=6, pady=6)
            cell.grid(row=i // 3, column=i % 3, padx=4, pady=4, sticky="nsew")
            lbl = tk.Label(cell, text=f"{tile.icon}\n{tile.label}",
                           bg="#1c1c22", fg=FG, font=("Segoe UI", 10))
            lbl.pack()
            state = tk.Label(cell, text=tile.state(), bg="#1c1c22",
                             fg=ACCENT, font=("Segoe UI", 9))
            state.pack()
            self._tile_labels[tile.label] = state
            for wdg in (cell, lbl, state):
                wdg.bind("<Button-1>",
                         lambda e, t=tile: self._tile_clicked(t))

        # Notification centre
        tk.Label(win, text="Recent songs", font=("Segoe UI", 11, "bold"),
                 bg=BG, fg=FG, anchor="w").pack(fill="x", padx=16, pady=(8, 2))
        self.recent_lbl = tk.Label(win, text="No songs yet",
                                   font=("Segoe UI", 10), bg=BG, fg=MUTED,
                                   justify="left", anchor="w")
        self.recent_lbl.pack(fill="x", padx=16)

        # Actions + settings
        row = tk.Frame(win, bg=BG)
        row.pack(pady=10)
        tk.Button(row, text="🎵 Fullscreen lyrics",
                  command=self.open_fullscreen, bg="#22222a", fg=FG,
                  relief="flat", padx=8, pady=4).pack(side="left", padx=4)
        tk.Button(row, text="🕐 Widgets", command=self.toggle_widgets,
                  bg="#22222a", fg=FG, relief="flat",
                  padx=8, pady=4).pack(side="left", padx=4)
        tk.Button(row, text="✎ Manual song", command=self._manual_song,
                  bg="#22222a", fg=FG, relief="flat",
                  padx=8, pady=4).pack(side="left", padx=4)

        self.notif_var = tk.BooleanVar(
            value=bool(self.settings.get("notifications_enabled")))
        tk.Checkbutton(win, text="Song-change notifications",
                       variable=self.notif_var, bg=BG, fg=FG,
                       selectcolor="#22222a",
                       command=self._toggle_notifs).pack()
        self.startup_var = tk.BooleanVar(
            value=bool(self.settings.get("start_with_windows")))
        tk.Checkbutton(win, text="Start with Windows",
                       variable=self.startup_var, bg=BG, fg=FG,
                       selectcolor="#22222a",
                       command=self._toggle_startup).pack()
        tk.Button(win, text="Quit Bunnyland", command=self.quit,
                  bg="#3a1a1a", fg="#ff9a9a", relief="flat",
                  padx=8, pady=4).pack(pady=6)
        win.bind("<Escape>", lambda e: self.toggle_expanded())

    def _tile_clicked(self, tile):
        tile.action()
        # Refresh tile states shortly after (Settings pages change
        # things outside the app, so re-read on next poll too).
        self.root.after(800, self._refresh_tiles)

    def _refresh_tiles(self):
        if not self.expanded or not self.expanded.winfo_exists():
            return
        for tile in get_tiles():
            lbl = self._tile_labels.get(tile.label)
            if lbl is not None:
                lbl.config(text=tile.state())

    def _toggle_notifs(self):
        self.settings.set("notifications_enabled", self.notif_var.get())

    def _toggle_startup(self):
        self.settings.set("start_with_windows", self.startup_var.get())
        self.settings.apply_startup()

    def _manual_song(self):
        title = simpledialog.askstring("Manual song", "Song title:",
                                       parent=self.root)
        if not title:
            return
        artist = simpledialog.askstring("Manual song", "Artist:",
                                        parent=self.root) or ""
        self.media.set_manual_track(title, artist)
        messagebox.showinfo("Bunnyland", "Manual mode on — SMTC off.\n"
                            "Use the panel again to switch back by "
                            "restarting the app.", parent=self.root)

    def _on_seek_drag(self):
        self._seeking = True
        self.root.after(400, lambda: setattr(self, "_seeking", False))

    def open_fullscreen(self):
        if self.fullscreen and self.fullscreen.winfo_exists():
            self.fullscreen.lift()
            return
        self.fullscreen = FullscreenLyrics(self.root, self)

    def toggle_widgets(self):
        if self.widgets_open:
            for w in self.widgets_open:
                try:
                    w.destroy()
                except Exception:
                    pass
            self.widgets_open = []
            return
        clock = ClockWidget(self.root)
        system = SystemWidget(self.root, net=self.net)
        self.widgets_open = [clock, system]

    # -------------------------------------------------------------- polling --
    def _poll(self):
        info = self.media.info()
        self.current_info = info
        # Pill text
        state = "⏸" if info.playing else "▶"
        self.pill_label.config(
            text=f"{state}  {info.display[:52]}" if info.available
            else "🐰  ♪  Nothing playing — click for panel")

        # Track change -> fetch lyrics + notify
        key = f"{info.title}|{info.artist}"
        if info.available and key != self._last_track_key:
            self._last_track_key = key
            self._on_track_change(info)

        # Expanded panel refresh
        if self.expanded and self.expanded.winfo_exists():
            self.exp_title.config(text=info.display)
            self.exp_sub.config(
                text=f"{info.album}  •  {self.media.mode}" if info.album
                else self.media.mode)
            if info.duration and not self._seeking:
                self.seek.config(to=info.duration)
                self.seek_var.set(info.position)
            self.time_lbl.config(
                text=f"{fmt_time(info.position)} / {fmt_time(info.duration)}")
            batt = get_battery()
            speed = self.net.sample()
            batt_txt = (f"🔋 {batt.icon}  {batt.state}" if batt
                        else "🔋 No battery (desktop)")
            net_txt = speed.display if speed else "↓ —  ↑ —"
            self.sys_lbl.config(text=f"{batt_txt}\n{net_txt}")

        self.root.after(int(self.settings.get("poll_interval_ms")), self._poll)

    def _on_track_change(self, info: MediaInfo):
        stamp = datetime.datetime.now().strftime("%H:%M")
        self.recent.insert(0, (stamp, info.display))
        self.recent = self.recent[:5]
        if self.expanded and self.expanded.winfo_exists():
            self.recent_lbl.config(
                text="\n".join(f"{t}  {s}" for t, s in self.recent))
        if self.settings.get("notifications_enabled"):
            try:
                SongNotification(self.root, info)
            except Exception:
                pass
        # Fetch lyrics in a thread so the UI never blocks on the network.
        def _fetch():
            lyrics = self.lyrics_fetcher.fetch(
                info.artist, info.title, info.album, info.duration)
            self.root.after(0, lambda: setattr(self, "current_lyrics", lyrics))
        threading.Thread(target=_fetch, daemon=True).start()

    def quit(self):
        for w in list(self.widgets_open):
            try:
                w.destroy()
            except Exception:
                pass
        self.root.quit()
        self.root.destroy()
