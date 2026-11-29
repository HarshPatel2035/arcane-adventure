"""HUD color themes and meter animation, independent of Pygame.

The HUD code was written with parchment colors. Rather than rewriting every color, the
view passes each one through a theme: "day" returns it unchanged; "night" (used with the
3D rooftop) turns light parchment into dark glass and dark ink into light text, and
leaves saturated accent colors alone.
"""

from __future__ import annotations

THEMES = ("day", "night")
NIGHT_SLATE = (17, 23, 32)  # bars that were dark teal
NIGHT_EDGE = (64, 76, 92)  # panel outlines
NIGHT_SIDEBAR = (13, 17, 24)
NIGHT_LETTERBOX = (9, 12, 18)
NIGHT_TRACK = (38, 46, 58)  # empty part of a meter
NIGHT_INK = (232, 238, 244)
NIGHT_QUIET = (150, 164, 180)
DAY_TRACK = (36, 72, 72)

LIGHT_SURFACE = 150  # lightness above which a low-chroma fill counts as parchment
MUTED_CHROMA = 70
DARK_SURFACE = 70
READABLE_INK = 125  # text at least this light already reads on dark glass
GREY_INK_CHROMA = 45
EDGE_CHROMA = 60

METER_EASE = 0.28  # fraction of the remaining distance covered each frame
METER_SNAP = 0.4  # close enough to land exactly on the value
GHOST_HOLD_FRAMES = 14  # how long the damage trail waits before draining
GHOST_DRAIN = 1.6  # units per frame


def _check(theme):
    if theme not in THEMES:
        raise ValueError(f"Unknown HUD theme {theme!r}; expected one of {THEMES}.")


def _lightness(color):
    return (max(color[:3]) + min(color[:3])) / 2


def _chroma(color):
    return max(color[:3]) - min(color[:3])


def surface(theme, color):
    """Fill color for panels, cards and tracks."""
    _check(theme)
    if theme == "day":
        return color
    lightness, chroma = _lightness(color), _chroma(color)
    if lightness >= LIGHT_SURFACE and chroma < MUTED_CHROMA:
        # Lighter parchment maps to deeper glass, so neighbouring fills stay distinct.
        value = 22 + (255 - lightness) * 0.35
        return (round(value), round(value + 6), round(value + 14))
    if lightness < DARK_SURFACE and chroma >= 20:
        return NIGHT_SLATE
    return color


def ink(theme, color):
    """Text color."""
    _check(theme)
    if theme == "day":
        return color
    lightness = _lightness(color)
    if lightness >= READABLE_INK:
        return color
    if _chroma(color) < GREY_INK_CHROMA:
        return NIGHT_INK if lightness < DARK_SURFACE else NIGHT_QUIET
    return tuple(round(channel + (255 - channel) * 0.5) for channel in color[:3])


def edge(theme, color):
    """Outline color; saturated borders (gold, teal buttons) keep their meaning."""
    _check(theme)
    if theme == "day" or _chroma(color) >= EDGE_CHROMA:
        return color
    return NIGHT_EDGE


def card(theme, ready, hover):
    """(fill, border) for a spell card."""
    _check(theme)
    if theme == "day":
        fill = (255, 250, 232) if ready else (221, 226, 211)
        return fill, (222, 172, 77) if ready and hover else (202, 213, 195)
    if not ready:
        return (19, 24, 32), (44, 53, 66)
    return (32, 44, 56), (255, 204, 112) if hover else (70, 178, 164)


def track(theme):
    _check(theme)
    return DAY_TRACK if theme == "day" else NIGHT_TRACK


class MeterState:
    """Eases a bar toward its value and keeps a trailing marker after a drop."""

    def __init__(self, value):
        self.shown = float(value)
        self.ghost = float(value)
        self._hold = 0

    def update(self, value):
        value = float(value)
        self.shown += (value - self.shown) * METER_EASE
        if abs(value - self.shown) < METER_SNAP:
            self.shown = value
        if value >= self.ghost:
            self.ghost, self._hold = max(value, self.shown), 0
        elif self._hold < GHOST_HOLD_FRAMES:
            self._hold += 1
        else:
            self.ghost = max(value, self.ghost - GHOST_DRAIN)
        return self.shown, self.ghost
