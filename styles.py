"""Lyric visual styles for Fullscreen Lyrics Mode.

Each style is a plain dict of colours + fonts so the fullscreen window
can be re-skinned by changing one name. No images needed.
"""
from __future__ import annotations

STYLES = {
    "Dark": {
        "bg": "#0b0b0f", "fg": "#8a8a95", "current": "#ffffff",
        "accent": "#7c7cff", "muted": "#55555f",
        "font": "Segoe UI", "current_size": 34, "size": 20,
    },
    "Neon": {
        "bg": "#050510", "fg": "#3d5a80", "current": "#00f5d4",
        "accent": "#ff006e", "muted": "#29324a",
        "font": "Segoe UI", "current_size": 36, "size": 20,
    },
    "Glass": {
        "bg": "#1c2430", "fg": "#b8c4d4", "current": "#eaf2ff",
        "accent": "#7dd3fc", "muted": "#5b6b80",
        "font": "Segoe UI", "current_size": 34, "size": 20,
    },
    "Sunset": {
        "bg": "#1a0b12", "fg": "#c98a7a", "current": "#ffd166",
        "accent": "#ef476f", "muted": "#6b3a44",
        "font": "Segoe UI", "current_size": 34, "size": 20,
    },
    "Minimal": {
        "bg": "#f5f2ea", "fg": "#9a958a", "current": "#1a1a1a",
        "accent": "#1a1a1a", "muted": "#c9c4b8",
        "font": "Segoe UI", "current_size": 32, "size": 18,
    },
}

STYLE_NAMES = list(STYLES)


def get_style(name: str) -> dict:
    return STYLES.get(name, STYLES["Dark"])


def next_style(current: str) -> str:
    idx = STYLE_NAMES.index(current) if current in STYLE_NAMES else 0
    return STYLE_NAMES[(idx + 1) % len(STYLE_NAMES)]


def prev_style(current: str) -> str:
    idx = STYLE_NAMES.index(current) if current in STYLE_NAMES else 0
    return STYLE_NAMES[(idx - 1) % len(STYLE_NAMES)]
