# 🐰 Bunnyland v1

A lightweight, free, original Dynamic Island app for Windows — inspired
by WinOrbit / Astraeus, but simpler and built for a low-end laptop.

**No Electron, no webview, no ads, no telemetry, no account, fully free.**
Python 3.12 + tkinter only for the UI.

Target: **under 60 MB RAM idle** on an HP ProBook x360 11 G3 EE
(Pentium Silver N5000, 4 GB RAM, Windows 11 Pro Education).

## What it does

- **Dynamic Island pill** — small black pill, top-centre, always on top.
  Shows the current song + play/pause state. Click it to expand.
- **Now Playing** — reads what's playing from Windows SMTC
  (Global System Media Transport Controls): Spotify, YouTube in
  Chrome / Edge / Brave, VLC, Apple Music, Media Player, and more.
  No login needed. Play / pause, next, previous, seek bar.
  If SMTC is unavailable, use **✎ Manual song** and type the track.
- **Synced lyrics** — fetched from LRCLIB (free, no account/key),
  highlighted in time with the song. Click a line in fullscreen mode
  to seek (seek works via SMTC where the player supports it).
  No synced lyrics → plain lyrics if available → "No lyrics found".
- **Fullscreen Lyrics Mode** — large lyrics, 5 styles to cycle with
  ← / → keys: **Dark, Neon, Glass, Sunset, Minimal**. Esc closes.
  Album art is shown from SMTC when available, otherwise a
  generated gradient cover is used (no art file is bundled in v1 —
  the fullscreen view is text-first).
- **Desktop widgets** — clock widget and a system widget with
  **CPU % / RAM %**, **battery % + charging state**, and
  **internet speed ↓ / ↑**. Drag them anywhere, right-click to close.
- **Battery** — shown in the expanded panel and the system widget,
  e.g. `🔋 [██████░░░░] 62%  Charging`, with state
  Charging / Discharging / Plugged in. Polled at most once every
  30 seconds. On a desktop PC with no battery the row is hidden.
  Source: `psutil.sensors_battery()` if psutil is installed,
  otherwise Windows `GetSystemPowerStatus` via ctypes.
- **Internet speed** — current **↓ download / ↑ upload** in the
  expanded panel and system widget, e.g. `↓ 1.2 MB/s  ↑ 0.3 MB/s`.
  Measured from Windows network counters
  (`psutil.net_io_counters()`, sampled once per second, delta only).
  **This is not a speed test** — no test data is uploaded/downloaded.
  Formatted as KB/s under 1 MB/s, MB/s above, 1 decimal place.
  If counters are unavailable it shows `—`.
- **Notifications** — when a song changes, a small popup appears
  bottom-right with title / artist (and album art if SMTC gave one),
  for about 4 seconds, then fades. No sound, no focus steal.
  The expanded panel also has a **Recent songs** notification centre
  with the last 5 song changes and their times. Toggle on/off in the
  panel (Settings → "Song-change notifications", default on).
  Built-in tkinter popup only — no win10toast / plyer dependency.
- **Quick tiles (3×2 grid)** in the expanded panel:
  | Tile | What tapping does |
  |---|---|
  | Wi-Fi 📶 | Opens Windows Wi-Fi settings (`ms-settings:network-wifi`); state read from the adapter |
  | Bluetooth 🔵 | Opens Bluetooth settings (`ms-settings:bluetooth`); state from the Bluetooth service |
  | Brightness 🔆 | Cycles 40 → 70 → 100% via WMI (no admin on most laptops); falls back to Display settings |
  | Volume 🔊 | Mute / unmute via the standard volume-mute key |
  | Dark mode 🌙 | **Toggles directly** — Windows dark/light app theme via registry (`AppsUseLightTheme`, HKCU, no admin) |
  | Do Not Disturb 🔕 | Opens Focus / Notifications settings (`ms-settings:quiethours`) — no supported no-admin direct toggle, so it does not fake one |
- **Settings** — saved as JSON (`bunnyland-settings.json` next to
  the app): island position, theme, lyric style, notification toggle,
  start-with-Windows (writes a HKCU Run key on Windows only).

## How to run on Windows

1. Install **Python 3.12** from python.org (tick "Add python to PATH").
2. Copy this `leo-island` folder to your PC (the folder name stays
   `leo-island`; the app itself is called Bunnyland).
3. Install the optional extras (SMTC + system counters):
   ```
   pip install -r requirements.txt
   ```
   Without them the app still runs: SMTC falls back to Manual mode,
   and CPU/RAM/battery/net fall back to Windows APIs or `—`.
4. Run:
   ```
   python main.py
   ```

## How to build a single .exe on Windows

On Windows, in this folder, double-click `build_exe.bat`, or run:

```
pip install -r requirements.txt
pyinstaller --noconfirm --clean --onefile --windowed --name Bunnyland ^
  --hidden-import winrt.windows.media.control ^
  --hidden-import winrt.windows.storage.streams ^
  --hidden-import winrt.windows.foundation ^
  main.py
```

Output: `dist\Bunnyland.exe` — copy it anywhere and run it.
Settings are saved next to the exe.

**SmartScreen note:** the exe is unsigned (a code-signing certificate
costs money), so Windows SmartScreen will warn on first run. Choose
**More info → Run anyway**. Verify the exe came from this source
folder before doing that.

## How lyrics work

When the song changes, Bunnyland calls LRCLIB:
`https://lrclib.net/api/get?artist_name=…&track_name=…&album_name=…&duration=…`
in a background thread (the UI never blocks). Results are cached in
memory per track. Synced (time-stamped) lyrics are highlighted line
by line; otherwise plain lyrics are shown.

## Shortcuts

| Key / click | Action |
|---|---|
| Click the pill | Expand / collapse the panel |
| Esc (in panel / fullscreen) | Close |
| ← / → (fullscreen lyrics) | Previous / next lyric style |
| Space (fullscreen lyrics) | Play / pause |
| Right-click a desktop widget | Close that widget |

## Files

| File | What it is |
|---|---|
| `main.py` | Entry point (+ optional pystray tray icon) |
| `island.py` | Pill, expanded panel, fullscreen lyrics, notifications |
| `media.py` | SMTC now-playing + manual fallback |
| `lyrics.py` | LRCLIB fetch + LRC parsing |
| `styles.py` | The 5 fullscreen lyric styles |
| `widgets.py` | Clock + system widgets (CPU/RAM/battery/net) |
| `battery.py` | Battery % / charging, psutil or ctypes, 30 s cache |
| `network.py` | Download/upload speed from counters, 1 s sampling |
| `tiles.py` | Quick tiles (Wi-Fi, Bluetooth, brightness, volume, dark mode, DND) |
| `settings.py` | JSON settings + start-with-Windows registry key |
| `requirements.txt` | Optional deps (`winrt`, `psutil`, `pystray`, `Pillow`, `PyInstaller`) |
| `build_exe.bat` | One-click PyInstaller build on Windows |
| `TESTS.md` | What was checked here vs what must be tested on Windows |
