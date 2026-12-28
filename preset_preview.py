"""Live keyboard-preview colours for SteelSeries hardware presets.

The keyboard firmware runs these animations itself. This module only paints a
matching preview on the GUI map from each key's normalised (x, y) position.
It never talks to HID and never writes saved per-key state.
"""
from __future__ import annotations

import math
from typing import Dict, Tuple

import keyboard_layout

RGB = Tuple[int, int, int]

ANIMATED_PRESETS = (
    "default",
    "aqua",
    "chakra",
    "disco",
    "drain",
    "freeway",
    "rainbow-split",
    "roulette",
)

PREVIEW_LABELS = {
    "default": "Default",
    "aqua": "Aqua",
    "chakra": "Chakra",
    "disco": "Disco",
    "drain": "Drain",
    "freeway": "Freeway",
    "rainbow-split": "Rainbow Split",
    "roulette": "Roulette",
}


def preview_status_text(preset_name: str) -> str:
    label = PREVIEW_LABELS.get(preset_name, preset_name.replace("-", " ").title())
    return "Active hardware preset: %s (live preview)" % label


def _clamp(v: float) -> int:
    return 0 if v <= 0 else 255 if v >= 255 else int(round(v))


def _hsv(h: float, s: float, v: float) -> RGB:
    h = h % 1.0
    s = 0.0 if s < 0 else 1.0 if s > 1 else s
    v = 0.0 if v < 0 else 1.0 if v > 1 else v
    i = int(h * 6.0)
    f = h * 6.0 - i
    p = v * (1.0 - s)
    q = v * (1.0 - f * s)
    t = v * (1.0 - (1.0 - f) * s)
    i %= 6
    if i == 0:
        r, g, b = v, t, p
    elif i == 1:
        r, g, b = q, v, p
    elif i == 2:
        r, g, b = p, v, t
    elif i == 3:
        r, g, b = p, q, v
    elif i == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q
    return _clamp(r * 255), _clamp(g * 255), _clamp(b * 255)


def _mix(a: RGB, b: RGB, t: float) -> RGB:
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return (
        _clamp(a[0] + (b[0] - a[0]) * t),
        _clamp(a[1] + (b[1] - a[1]) * t),
        _clamp(a[2] + (b[2] - a[2]) * t),
    )


def _wave(phase: float) -> float:
    return 0.5 + 0.5 * math.sin(phase * math.tau)


def key_center(spec: Dict) -> Tuple[float, float]:
    x = (float(spec["x"]) + float(spec["w"]) * 0.5) / keyboard_layout.TOTAL_W
    y = (float(spec["y"]) + float(spec["h"]) * 0.5) / keyboard_layout.TOTAL_H
    return x, y


def _hash01(x: float, y: float, salt: float) -> float:
    n = math.sin(x * 127.1 + y * 311.7 + salt * 74.7) * 43758.5453
    return n - math.floor(n)


def color_for_preset(preset: str, t: float, x: float, y: float) -> RGB:
    """Return an RGB preview colour for one key at time ``t`` (seconds)."""
    if preset == "rainbow-split":
        # Mirrored rainbow radiating from the centre, left and right together.
        dist = abs(x - 0.5) * 2.0
        hue = (dist * 0.92 + t * 0.38) % 1.0
        val = 0.72 + 0.28 * _wave(dist * 1.4 - t * 0.55)
        return _hsv(hue, 0.95, val)

    if preset == "default":
        # Smooth horizontal rainbow sweeping left to right.
        hue = (x * 1.05 + y * 0.08 - t * 0.32) % 1.0
        return _hsv(hue, 0.92, 0.96)

    if preset == "aqua":
        # Flowing cyan / turquoise / deep-blue ocean wave.
        phase = x * 1.55 + y * 0.42 - t * 0.62
        w = _wave(phase)
        w2 = _wave(phase * 0.55 + 0.33)
        deep = (0, 38, 92)
        teal = (0, 168, 176)
        cyan = (64, 245, 236)
        foam = (170, 255, 250)
        col = _mix(deep, teal, w)
        col = _mix(col, cyan, w2 * 0.85)
        if w > 0.82:
            col = _mix(col, foam, (w - 0.82) / 0.18)
        return col

    if preset == "chakra":
        # Warm-to-violet spectrum sweeping diagonally, with a soft pulse.
        travel = (x * 0.62 + y * 0.38 + t * 0.24) % 1.0
        hue = 0.02 + 0.78 * travel  # red/orange through violet
        pulse = 0.62 + 0.38 * _wave(t * 0.7 + x * 0.4)
        return _hsv(hue, 0.88, pulse)

    if preset == "disco":
        # Per-key twinkle: each key holds a colour, then sparkles to another.
        seed = _hash01(x, y, 1.7)
        beat = t * 3.4 + seed * 8.0
        step = math.floor(beat)
        frac = beat - step
        h1 = _hash01(x, y, step)
        h2 = _hash01(x, y, step + 1.0)
        sparkle = 0.35 + 0.65 * (frac ** 0.45)
        if frac > 0.78:
            sparkle *= 1.0 - (frac - 0.78) / 0.22 * 0.55
        hue = h1 + (h2 - h1) * min(1.0, frac * 1.6)
        sat = 0.75 + 0.25 * _hash01(x, y, step + 3.1)
        return _hsv(hue, sat, sparkle)

    if preset == "drain":
        # Colour cascade draining downward, then filling back in.
        cycle = (t * 0.42) % 1.0
        front = cycle * 1.25
        hue = (0.02 + y * 0.55 + x * 0.12 + t * 0.08) % 1.0
        if y < front - 0.18:
            # Already drained: dim residual
            return _hsv(hue, 0.55, 0.12)
        if y < front:
            fade = (front - y) / 0.18
            return _hsv(hue, 0.9, 0.95 * (1.0 - fade) + 0.12 * fade)
        # Still lit above/ahead of the drain front, with a bright lip
        lip = max(0.0, 1.0 - abs(y - front) * 6.0)
        return _hsv(hue, 0.92, 0.78 + 0.22 * lip)

    if preset == "freeway":
        # Fast horizontal traffic-light bands cruising across each row.
        row = int(y * 6.0)
        palette = (
            (255, 48, 32),
            (255, 176, 0),
            (48, 220, 64),
            (0, 210, 255),
            (255, 48, 32),
            (255, 210, 40),
        )
        base = palette[row % len(palette)]
        speed = 1.35 + (row % 3) * 0.28
        pos = (x - t * speed) % 1.0
        band = 0.18
        if pos < band:
            glow = 1.0 - pos / band
            return _mix((18, 18, 22), base, 0.35 + 0.65 * glow)
        trail = max(0.0, 1.0 - (pos - band) / 0.55)
        return _mix((12, 12, 16), base, 0.18 + 0.42 * trail)

    if preset == "roulette":
        # Rotating radial sweep around the keyboard centre.
        dx = x - 0.5
        dy = (y - 0.5) * 1.35
        ang = math.atan2(dy, dx) / math.tau
        radius = math.sqrt(dx * dx + dy * dy)
        hue = (ang + t * 0.42) % 1.0
        sweep = _wave(ang + t * 0.42)
        val = 0.28 + 0.72 * (sweep ** 1.4)
        val *= 0.75 + 0.25 * min(1.0, radius * 2.2)
        return _hsv(hue, 0.9, val)

    # Unknown animated preset: still show a distinct moving wave.
    hue = (x + t * 0.3) % 1.0
    return _hsv(hue, 0.85, 0.9)


def frame_for_preset(preset: str, t: float) -> Dict[int, RGB]:
    """Map every RGB-capable key code to a preview colour."""
    out: Dict[int, RGB] = {}
    for spec in keyboard_layout.KEYS:
        if not spec.get("codes"):
            continue
        x, y = key_center(spec)
        rgb = color_for_preset(preset, t, x, y)
        for code in spec["codes"]:
            out[int(code)] = rgb
    return out
