"""Synced lyrics from LRCLIB (https://lrclib.net).

No account, no API key. One GET per track, cached in memory.
Uses only the standard library (urllib) so `requests` is not required.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

LRCLIB_URL = "https://lrclib.net/api/get"
TIMEOUT_S = 6

_LRC_RE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)")


@dataclass
class LyricLine:
    time: float   # seconds
    text: str


@dataclass
class Lyrics:
    artist: str = ""
    title: str = ""
    synced: list[LyricLine] = field(default_factory=list)
    plain: str = ""
    found: bool = False

    def line_at(self, position: float) -> int:
        """Index of the line being sung at `position`, or -1."""
        idx = -1
        for i, line in enumerate(self.synced):
            if line.time <= position + 0.05:
                idx = i
            else:
                break
        return idx


def parse_lrc(text: str) -> list[LyricLine]:
    lines: list[LyricLine] = []
    for raw in (text or "").splitlines():
        m = _LRC_RE.match(raw.strip())
        if not m:
            continue
        minutes, seconds, lyric = m.groups()
        try:
            t = int(minutes) * 60 + float(seconds)
        except ValueError:
            continue
        if lyric.strip():
            lines.append(LyricLine(time=t, text=lyric.strip()))
    lines.sort(key=lambda line: line.time)
    return lines


class LyricsFetcher:
    def __init__(self):
        self._cache: dict[str, Lyrics] = {}

    @staticmethod
    def _key(artist: str, title: str, duration: float) -> str:
        return f"{artist.lower()}|{title.lower()}|{int(duration)}"

    def fetch(self, artist: str, title: str, album: str = "",
              duration: float = 0.0) -> Lyrics:
        """Fetch (cached) lyrics for one track. Never raises."""
        key = self._key(artist, title, duration)
        if key in self._cache:
            return self._cache[key]
        result = Lyrics(artist=artist, title=title)
        if not artist and not title:
            self._cache[key] = result
            return result
        params = {
            "artist_name": artist,
            "track_name": title,
            "album_name": album,
        }
        if duration:
            params["duration"] = str(int(duration))
        url = LRCLIB_URL + "?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Bunnyland/1.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                if resp.status != 200:
                    self._cache[key] = result
                    return result
                data = json.loads(resp.read().decode("utf-8", "replace"))
        except Exception:
            self._cache[key] = result
            return result
        synced_text = data.get("syncedLyrics") or ""
        plain_text = data.get("plainLyrics") or ""
        result.synced = parse_lrc(synced_text)
        result.plain = plain_text.strip()
        result.found = bool(result.synced or result.plain)
        self._cache[key] = result
        return result
