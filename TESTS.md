# Bunnyland v1 — Tests

## What was checked on Linux (this build machine, 2026-12-29)

Run in `~/workspace/leo-island/`:

```
python3 -m py_compile main.py island.py media.py lyrics.py styles.py \
  widgets.py settings.py battery.py network.py tiles.py
```

Result: **all modules compile clean** (no syntax errors).

Also checked by importing on Linux (no display needed for these):

- `lyrics.parse_lrc()` — parses `[mm:ss.xx] text` lines, sorts by time,
  ignores malformed lines; `Lyrics.line_at()` returns the correct
  current-line index.
- `styles` — all 5 styles present: Dark, Neon, Glass, Sunset, Minimal;
  `next_style()` / `prev_style()` cycle correctly.
- `network.format_speed()` — 512 B/s → `0.5 KB/s`, 1.5 MB/s → `1.5 MB/s`.
- `battery.get_battery()` — returns `None` on this Linux VM (no battery),
  does not crash; callers hide the battery row in that case.
- `network.NetMonitor.sample()` — returns `None` without psutil
  installed here; callers show `—` instead of crashing.
- `settings.Settings` — loads defaults, saves/loads
  `bunnyland-settings.json`, ignores unknown keys, `apply_startup()`
  returns `False` on non-Windows (guarded, no registry touched).
- `media.MediaManager` — SMTC unavailable on Linux (`winrt` not
  installed), so it correctly falls back to Manual mode; manual
  play/pause/seek advance time as expected.
- `tiles.get_tiles()` — returns 6 tiles; on Linux the state functions
  return `—` / `Open` and actions are no-ops or guarded (no Settings
  pages opened, no registry written).

No Windows .exe was built here (PyInstaller / .NET are not the issue —
this is a Python app; the exe must be built on Windows, see README).

## What could NOT be tested here — must be tested on Ripom's Windows PC

- **SMTC now-playing**: play a song in Spotify / YouTube in Brave /
  Chrome, check the pill shows title + artist, and play/pause/next/
  previous/seek work. Needs `pip install winrt` first.
- **Synced lyrics**: with a song playing, check LRCLIB returns synced
  lyrics and the current line highlights; check "No lyrics found"
  for a track with no lyrics.
- **Fullscreen lyrics**: open it, cycle styles with ← / →, Esc closes.
- **Island / panel / widgets on screen**: pill at top-centre, click to
  expand, clock + system widgets draggable, right-click closes them.
- **Battery**: on the laptop, check % + Charging/Discharging shows and
  updates (max once per 30 s).
- **Internet speed**: stream/download something, check ↓ / ↑ move
  (sampled once per second, no speed test is run).
- **Notifications**: change song, check the 4-second popup appears
  bottom-right, and the Recent songs list grows; toggle it off in
  Settings and confirm no popup.
- **Quick tiles**: Wi-Fi/Bluetooth open Settings; Brightness cycles;
  Volume mutes; Dark mode toggles the Windows theme; DND opens Focus
  settings. None of these need admin.
- **Tray icon**: only if `pystray` + `Pillow` are installed.
- **Start with Windows**: tick it, restart, check Bunnyland starts.
- **RAM target**: idle should stay under ~60 MB in Task Manager
  (tkinter + 0.5 s SMTC poll). Check with widgets + fullscreen closed.
- **SmartScreen**: first run of the unsigned exe warns — More info →
  Run anyway.
