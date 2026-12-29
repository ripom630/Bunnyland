"""Now-playing media via Windows SMTC, with a manual fallback.

SMTC (Global System Media Transport Controls) is what Windows itself
uses for the volume-key media flyout, so it sees Spotify, YouTube in
Chrome/Edge/Brave, VLC, Apple Music, Media Player, foobar2000, etc.
without any login or per-app API key.

The PyWinRT packages are optional: on Windows install them with
``pip install winrt-Windows.Media winrt-Windows.Storage.Streams winrt-Windows.Foundation``.
If they are missing (or this is not Windows) the manager falls back to
Manual mode, where the user types the song title/artist and Bunnyland
keeps its own play position timer.
"""
from __future__ import annotations

import asyncio
import os
import tempfile
import time
from dataclasses import dataclass, field


@dataclass
class MediaInfo:
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: float = 0.0          # seconds, 0 = unknown
    position: float = 0.0          # seconds
    playing: bool = False
    thumbnail_path: str = ""       # local file, "" if none
    source: str = "manual"         # "smtc" or "manual"
    available: bool = False        # False when nothing is playing

    @property
    def display(self) -> str:
        if not self.title:
            return "Nothing playing"
        return f"{self.title} — {self.artist}" if self.artist else self.title


# ---------------------------------------------------------------- manual --
class ManualMedia:
    """Fallback player: the user supplies the track, we keep time."""

    def __init__(self):
        self.title = ""
        self.artist = ""
        self.album = ""
        self.duration = 0.0
        self._position = 0.0
        self.playing = False
        self._last_tick = time.monotonic()

    def set_track(self, title: str, artist: str = "",
                  album: str = "", duration: float = 0.0) -> None:
        self.title, self.artist = title.strip(), artist.strip()
        self.album = album.strip()
        self.duration = max(0.0, duration)
        self._position = 0.0
        self.playing = bool(title)
        self._last_tick = time.monotonic()

    def _advance(self) -> None:
        now = time.monotonic()
        if self.playing and self.duration:
            self._position = min(self.duration,
                                 self._position + (now - self._last_tick))
            if self._position >= self.duration:
                self.playing = False
        self._last_tick = now

    def info(self) -> MediaInfo:
        self._advance()
        return MediaInfo(
            title=self.title, artist=self.artist, album=self.album,
            duration=self.duration, position=self._position,
            playing=self.playing, source="manual",
            available=bool(self.title),
        )

    def toggle(self) -> None:
        self._advance()
        if self.title:
            self.playing = not self.playing

    def seek(self, seconds: float) -> None:
        self._position = max(0.0, min(self.duration, seconds))
        self._last_tick = time.monotonic()

    def next(self) -> None:
        self._position = 0.0

    def previous(self) -> None:
        self._position = 0.0


# ------------------------------------------------------------------ SMTC --
class SMTCMedia:
    """Thin wrapper around winrt's GlobalSystemMediaTransportControls.

    Each poll runs one short asyncio event loop. That is a little
    wasteful, but it keeps the code simple and thread-safe from a
    tkinter ``after()`` callback, and at 2 polls/second it is cheap
    (a few ms on the target laptop). Thumbnail bytes are cached per
    track so the image is only downloaded once per song.
    """

    def __init__(self):
        self.available = False
        self._thumb_key = ""
        self._thumb_path = ""
        try:
            from winrt.windows.media.control import (  # type: ignore
                GlobalSystemMediaTransportControlsSessionManager as Manager,
            )
            from winrt.windows.storage.streams import DataReader  # type: ignore
            self._Manager = Manager
            self._DataReader = DataReader
            self.available = True
        except Exception:
            self.available = False

    def _run(self, coro):
        return asyncio.run(coro)

    async def _session(self):
        manager = await self._Manager.request_async()
        return manager.get_current_session()

    async def _info_async(self) -> MediaInfo:
        session = await self._session()
        if session is None:
            return MediaInfo(source="smtc", available=False)
        props = await session.try_get_media_properties_async()
        timeline = session.get_timeline_properties()
        playback = session.get_playback_info()
        playing = False
        try:
            # 4 == Playing in GlobalSystemMediaTransportControlsPlaybackStatus
            playing = int(playback.playback_status) == 4
        except Exception:
            pass
        title = props.title or ""
        artist = props.artist or ""
        album = props.album_title or ""
        duration = timeline.end_time.total_seconds() if timeline else 0.0
        position = timeline.position.total_seconds() if timeline else 0.0

        thumb_path = ""
        thumb = props.thumbnail
        if thumb is not None:
            key = f"{title}|{artist}|{album}"
            if key == self._thumb_key and self._thumb_path:
                thumb_path = self._thumb_path
            else:
                try:
                    stream = await thumb.open_read_async()
                    size = int(stream.size)
                    reader = self._DataReader(stream.get_input_stream_at(0))
                    await reader.load_async(size)
                    data = bytes(reader.read_buffer(size))
                    fd, path = tempfile.mkstemp(
                        prefix="bunnyland-cover-", suffix=".jpg")
                    with os.fdopen(fd, "wb") as f:
                        f.write(data)
                    self._thumb_key, self._thumb_path = key, path
                    thumb_path = path
                except Exception:
                    thumb_path = ""
        return MediaInfo(
            title=title, artist=artist, album=album,
            duration=duration, position=position, playing=playing,
            thumbnail_path=thumb_path, source="smtc",
            available=bool(title),
        )

    def info(self) -> MediaInfo:
        if not self.available:
            return MediaInfo(source="smtc", available=False)
        try:
            return self._run(self._info_async())
        except Exception:
            return MediaInfo(source="smtc", available=False)

    async def _control_async(self, action: str, seconds: float = 0.0):
        session = await self._session()
        if session is None:
            return
        if action == "toggle":
            await session.try_toggle_play_pause_async()
        elif action == "next":
            await session.try_skip_next_async()
        elif action == "previous":
            await session.try_skip_previous_async()
        elif action == "seek":
            from winrt.windows.foundation import TimeSpan  # type: ignore
            await session.try_change_playback_position_async(
                int(seconds * 10_000_000))

    def control(self, action: str, seconds: float = 0.0) -> None:
        if not self.available:
            return
        try:
            self._run(self._control_async(action, seconds))
        except Exception:
            pass


# --------------------------------------------------------------- manager --
class MediaManager:
    """Prefers SMTC on Windows; manual mode otherwise / on demand."""

    def __init__(self):
        self.smtc = SMTCMedia()
        self.manual = ManualMedia()
        self.use_manual = not self.smtc.available
        self._last_info = MediaInfo()

    @property
    def mode(self) -> str:
        return "manual" if self.use_manual else "smtc"

    def set_manual_track(self, title: str, artist: str = "",
                         album: str = "", duration: float = 0.0) -> None:
        self.use_manual = True
        self.manual.set_track(title, artist, album, duration)

    def use_smtc(self) -> None:
        if self.smtc.available:
            self.use_manual = False

    def info(self) -> MediaInfo:
        if self.use_manual:
            info = self.manual.info()
        else:
            info = self.smtc.info()
            if not info.available:
                # Keep showing the last known track instead of flashing
                # "Nothing playing" between songs.
                info = self._last_info if self._last_info.available else info
            else:
                self._last_info = info
        return info

    def toggle(self) -> None:
        if self.use_manual:
            self.manual.toggle()
        else:
            self.smtc.control("toggle")

    def next(self) -> None:
        if self.use_manual:
            self.manual.next()
        else:
            self.smtc.control("next")

    def previous(self) -> None:
        if self.use_manual:
            self.manual.previous()
        else:
            self.smtc.control("previous")

    def seek(self, seconds: float) -> None:
        if self.use_manual:
            self.manual.seek(seconds)
        else:
            self.smtc.control("seek", seconds)
