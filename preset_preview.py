"""Live keyboard-preview colours decoded from SteelSeries hardware presets.

The keyboard firmware runs these animations itself. This module reads the
actual HID preset packets in ``vendor/msi_perkeyrgb/protocol_data/``, binds
each key to the effect slot those packets assign, and paints a matching
preview. It never talks to HID and never writes saved per-key state.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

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

# Controller tick length. Durations and the loop total in the captured 0x0B
# packets are counted in these ticks, and each transition rate is added once
# per tick. Measured KLC/ALC timing is 10 ms per tick.
TIME_UNIT = 0.01
# Preview rates relative to that tick clock. Disco's short wavelength and
# Aqua's fade both run ahead of the keyboard, so those two previews are slowed.
PREVIEW_RATE = {
    "disco": 0.50,
    "aqua": 0.88,
}
# Chosen once per process so Disco preview hues stay fixed for that session.
_DISCO_SESSION_SEED = random.SystemRandom().randrange(1, 1 << 30)
WAVE_X_MAX = 0x105C
WAVE_Y_MAX = 0x040D
MODE_EFFECT = 0
MODE_STATIC = 1
MODE_EFFECT_REFRESH = 2
MODE_REACTIVE = 8


def preview_status_text(preset_name: str) -> str:
    label = PREVIEW_LABELS.get(preset_name, preset_name.replace("-", " ").title())
    return "Active hardware preset: %s (live preview)" % label


def preset_label(preset_name: str) -> str:
    return PREVIEW_LABELS.get(preset_name, preset_name.replace("-", " ").title())


def _clamp_byte(v: float) -> int:
    if v <= 0:
        return 0
    if v >= 255:
        return 255
    return int(round(v))


def _s8(v: int) -> int:
    return v - 256 if v >= 128 else v


def _u16(buf: bytes, i: int) -> int:
    return buf[i] | (buf[i + 1] << 8)


def _vendor_dir() -> str:
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "vendor")


def _load_raw_presets() -> Dict[str, List[str]]:
    vendor = _vendor_dir()
    if vendor not in sys.path:
        sys.path.append(vendor)
    from msi_lightbar.device import MODEL  # noqa: WPS433
    from msi_perkeyrgb.msi_keyboard import MSI_Keyboard  # noqa: WPS433

    return MSI_Keyboard.get_model_presets(MODEL)


@dataclass
class Transition:
    slope: RGB
    duration: int


@dataclass
class Effect:
    slot: int
    start: RGB
    transitions: List[Transition] = field(default_factory=list)
    origin_x: int = 0
    origin_y: int = 0
    along_x: bool = False
    along_y: bool = False
    wavelength: int = 0
    # Byte 0x9A: 1 = bands move away from the origin, 0 = toward it.
    outward: bool = False
    total: int = 0
    empty: bool = False

    @property
    def has_wave(self) -> bool:
        return bool(self.along_x or self.along_y)

    @property
    def animated(self) -> bool:
        return (not self.empty) and any(any(tr.slope) for tr in self.transitions)


@dataclass
class KeyBinding:
    code: int
    mode: int
    effect: int
    base: RGB
    reactive: RGB
    reactive_ms: int


@dataclass
class PresetScene:
    name: str
    effects: Dict[int, Effect]
    keys: Dict[int, KeyBinding]


_SCENES: Dict[str, PresetScene] = {}
_KEY_POS: Optional[Dict[int, Tuple[float, float]]] = None


def _key_positions() -> Dict[int, Tuple[float, float]]:
    global _KEY_POS
    if _KEY_POS is None:
        pos: Dict[int, Tuple[float, float]] = {}
        for spec in keyboard_layout.KEYS:
            x = (float(spec["x"]) + float(spec["w"]) * 0.5) / keyboard_layout.TOTAL_W
            y = (float(spec["y"]) + float(spec["h"]) * 0.5) / keyboard_layout.TOTAL_H
            for code in spec["codes"]:
                pos[int(code)] = (x, y)
        _KEY_POS = pos
    return _KEY_POS


def _parse_effect(packet: bytes) -> Effect:
    slot = packet[2]
    count = packet[0x96]
    total = _u16(packet, 0x98)
    start = tuple(_clamp_byte((_u16(packet, 0x84 + c * 2) >> 4)) for c in range(3))
    transitions: List[Transition] = []
    n = count if 1 <= count <= 16 else 0
    for i in range(n):
        off = 2 + i * 8
        slope = (_s8(packet[off + 2]), _s8(packet[off + 3]), _s8(packet[off + 4]))
        duration = _u16(packet, off + 6)
        transitions.append(Transition(slope=slope, duration=duration))
    empty = count == 0 or total == 0 or not transitions
    if empty:
        return Effect(slot=slot, start=(0, 0, 0), empty=True)
    summed = sum(tr.duration for tr in transitions)
    return Effect(
        slot=slot,
        start=start,  # type: ignore[arg-type]
        transitions=transitions,
        origin_x=_u16(packet, 0x8C),
        origin_y=_u16(packet, 0x8E),
        along_x=_u16(packet, 0x90) != 0,
        along_y=_u16(packet, 0x92) != 0,
        wavelength=_u16(packet, 0x94),
        outward=packet[0x9A] != 0,
        total=total or summed,
        empty=False,
    )


def _parse_key_packet(packet: bytes) -> Dict[int, KeyBinding]:
    out: Dict[int, KeyBinding] = {}
    for i in range(42):
        frag = packet[4 + i * 12: 16 + i * 12]
        if frag == bytes(12):
            continue
        code = frag[11]
        if code == 0:
            continue
        out[code] = KeyBinding(
            code=code,
            mode=frag[9],
            effect=frag[8],
            base=(frag[0], frag[1], frag[2]),
            reactive=(frag[3], frag[4], frag[5]),
            reactive_ms=_u16(frag, 6),
        )
    return out


def decode_preset(preset_name: str) -> PresetScene:
    cached = _SCENES.get(preset_name)
    if cached is not None:
        return cached
    raw = _load_raw_presets()
    if preset_name not in raw:
        raise KeyError("Unknown hardware preset: %s" % preset_name)
    effects: Dict[int, Effect] = {}
    keys: Dict[int, KeyBinding] = {}
    for hex_pkt in raw[preset_name]:
        packet = bytes.fromhex(hex_pkt)
        if not packet:
            continue
        op = packet[0]
        if op == 0x0B:
            effect = _parse_effect(packet)
            effects[effect.slot] = effect
        elif op == 0x0E:
            keys.update(_parse_key_packet(packet))
    if preset_name == "drain":
        keys = _complete_drain_bindings(effects, keys)
    scene = PresetScene(name=preset_name, effects=effects, keys=keys)
    _SCENES[preset_name] = scene
    return scene


def _complete_drain_bindings(effects: Dict[int, Effect], keys: Dict[int, KeyBinding]) -> Dict[int, KeyBinding]:
    """The GE75 Drain capture only programs 11 keys, and most of those are static off.

    The Drain effect packet itself is a full-keyboard colour wave. When the key
    table is truncated, bind every physical key to that decoded effect so the
    preview matches the animation instead of staying dark.
    """
    effect = effects.get(0)
    if effect is None or effect.empty:
        return keys
    animated = [binding for binding in keys.values() if binding.mode in (MODE_EFFECT, MODE_EFFECT_REFRESH)]
    if len(animated) >= 40:
        return keys
    completed = dict(keys)
    for code in keyboard_layout.all_physical_codes():
        completed[code] = KeyBinding(
            code=code,
            mode=MODE_EFFECT,
            effect=effect.slot,
            base=(0, 0, 0),
            reactive=(0, 0, 0),
            reactive_ms=0,
        )
    return completed


def decode_all_presets() -> Dict[str, PresetScene]:
    return {name: decode_preset(name) for name in ANIMATED_PRESETS}


def _wave_unit(value: int, vmax: int) -> float:
    # Origins just off the left/top edge are stored as unsigned wrap-around.
    if value > 0x8000:
        value -= 0x10000
    return float(value) / float(vmax)


def _keyboard_center_x() -> float:
    return (keyboard_layout.MAIN_W * 0.5) / keyboard_layout.TOTAL_W


def _disco_phase_ticks(code: int, total: int) -> float:
    """Per-key colour offset for the Disco preview.

    The decoded packet paints one short wave across the keyboard. The preview
    shifts each key to its own point in that colour loop so neighbouring keys
    do not share the same hue. The offset is seeded once per session.
    """
    span = float(max(int(total), 1))
    rng = random.Random(_DISCO_SESSION_SEED ^ (int(code) * 0x9E3779B1))
    return rng.random() * span


def _wave_delay_ticks(effect: Effect, code: int, preset_name: str = "") -> float:
    if effect.empty or not effect.has_wave:
        return 0.0
    pos = _key_positions().get(code)
    if pos is None:
        return 0.0
    kx, ky = pos
    wavelength = max(1, effect.wavelength)
    # Rainbow Split binds the left half to a left-edge origin and the right half
    # to a right-edge origin, both with the inward flag. Inward toward those
    # edge origins means each half leaves the centre and travels outward.
    if preset_name == "rainbow-split":
        dist = abs(kx - _keyboard_center_x())
        phase = dist * (18000.0 / float(wavelength))
        return phase
    dx = (kx - _wave_unit(effect.origin_x, WAVE_X_MAX)) if effect.along_x else 0.0
    dy = (ky - _wave_unit(effect.origin_y, WAVE_Y_MAX)) if effect.along_y else 0.0
    dist = math.hypot(dx, dy)
    # Measured wave spread: a band crosses the canvas in about 18000/wavelength ticks.
    # Outward (flag 1): farther keys lag, so the band leaves the origin.
    # Inward (flag 0): farther keys lead, so the band arrives at the origin.
    phase = dist * (18000.0 / float(wavelength))
    return phase if effect.outward else -phase


def _effect_color(effect: Effect, ticks: float) -> RGB:
    if effect.empty or effect.total <= 0:
        return (0, 0, 0)
    u = ticks % float(effect.total)
    if u < 0:
        u += float(effect.total)
    value = [c << 4 for c in effect.start]
    elapsed = 0.0
    for tr in effect.transitions:
        dur = float(max(tr.duration, 0))
        if u < elapsed + dur or tr is effect.transitions[-1]:
            dt = max(0.0, min(dur, u - elapsed))
            rgb = []
            for i in range(3):
                channel = value[i] + tr.slope[i] * dt
                rgb.append(_clamp_byte(channel / 16.0))
            return (rgb[0], rgb[1], rgb[2])
        for i in range(3):
            value[i] += tr.slope[i] * tr.duration
            if value[i] < 0:
                value[i] = 0
            elif value[i] > 4080:
                value[i] = 4080
        elapsed += dur
    return tuple(_clamp_byte(v / 16.0) for v in value)  # type: ignore[return-value]


def _binding_for_codes(scene: PresetScene, codes: List[int]) -> Optional[KeyBinding]:
    for code in codes:
        binding = scene.keys.get(int(code))
        if binding is not None:
            return binding
    return None


def color_for_binding(scene: PresetScene, binding: KeyBinding, t: float) -> RGB:
    mode = binding.mode
    if mode == MODE_STATIC:
        return binding.base
    if mode >= MODE_REACTIVE:
        # Resting colour; the press highlight is firmware-internal until the key is hit.
        return binding.base
    if mode in (MODE_EFFECT, MODE_EFFECT_REFRESH) or mode == 0:
        effect = scene.effects.get(binding.effect)
        if effect is None or effect.empty:
            return (0, 0, 0)
        rate = PREVIEW_RATE.get(scene.name, 1.0)
        ticks = ((t * rate) / TIME_UNIT) - _wave_delay_ticks(effect, binding.code, scene.name)
        if scene.name == "disco":
            ticks += _disco_phase_ticks(binding.code, effect.total)
        return _effect_color(effect, ticks)
    return binding.base


def color_for_key(preset: str, t: float, codes: List[int]) -> Optional[RGB]:
    scene = decode_preset(preset)
    binding = _binding_for_codes(scene, codes)
    if binding is None:
        return None
    return color_for_binding(scene, binding, t)


def frame_for_preset(preset: str, t: float) -> Dict[int, RGB]:
    """Map every rebound RGB-capable key code to a preview colour."""
    scene = decode_preset(preset)
    out: Dict[int, RGB] = {}
    for spec in keyboard_layout.KEYS:
        codes = [int(c) for c in spec.get("codes") or [] if int(c) >= 0]
        if not codes:
            continue
        binding = _binding_for_codes(scene, codes)
        if binding is None:
            continue
        rgb = color_for_binding(scene, binding, t)
        for code in codes:
            out[code] = rgb
    return out


def _stops_text(effect: Effect) -> str:
    colors = [effect.start]
    value = [c << 4 for c in effect.start]
    for tr in effect.transitions:
        for i in range(3):
            value[i] += tr.slope[i] * tr.duration
            value[i] = 0 if value[i] < 0 else 4080 if value[i] > 4080 else value[i]
        colors.append(tuple(_clamp_byte(v / 16.0) for v in value))  # type: ignore[arg-type]
    uniq: List[str] = []
    for col in colors:
        hx = "#%02x%02x%02x" % col
        if not uniq or uniq[-1] != hx:
            uniq.append(hx)
    if len(uniq) > 6:
        uniq = uniq[:5] + ["…"]
    return " → ".join(uniq)


def describe_effect(effect: Optional[Effect]) -> str:
    if effect is None:
        return "unbound effect slot (off)"
    if effect.empty:
        return "firmware slot %d cleared (off)" % effect.slot
    loop_s = effect.total * TIME_UNIT
    stops = _stops_text(effect)
    if not effect.animated:
        return "steady #%02x%02x%02x on slot %d" % (effect.start + (effect.slot,))
    if effect.has_wave:
        axes = []
        if effect.along_x:
            axes.append("X")
        if effect.along_y:
            axes.append("Y")
        direction = "outward" if effect.outward else "inward"
        return (
            "wave color-shift slot %d (%s, %s, wavelength %d, loop %.2fs) stops %s"
            % (effect.slot, "/".join(axes), direction, effect.wavelength, loop_s, stops)
        )
    return "color-shift slot %d (loop %.2fs) stops %s" % (effect.slot, loop_s, stops)


def describe_binding(scene: PresetScene, binding: KeyBinding, live: RGB) -> str:
    live_hex = "#%02x%02x%02x" % live
    mode = binding.mode
    if mode == MODE_STATIC:
        if binding.base == (0, 0, 0):
            return "Static Off (live color %s)" % live_hex
        return "Static #%02x%02x%02x (live color %s)" % (binding.base + (live_hex,))
    if mode >= MODE_REACTIVE:
        return (
            "Reactive on keypress: rest #%02x%02x%02x → press #%02x%02x%02x for %d ms "
            "(firmware-internal reactive effect; live color %s)"
            % (binding.base + binding.reactive + (binding.reactive_ms, live_hex))
        )
    effect = scene.effects.get(binding.effect)
    kind = describe_effect(effect)
    refresh = " with refresh" if mode == MODE_EFFECT_REFRESH else ""
    return "Effect%s: %s (live color %s)" % (refresh, kind, live_hex)


def describe_preset_key(preset: str, codes: List[int], t: float, live: Optional[RGB] = None) -> str:
    scene = decode_preset(preset)
    binding = _binding_for_codes(scene, [int(c) for c in codes if int(c) >= 0])
    label = preset_label(preset)
    if binding is None:
        return (
            'Hardware preset "%s": this key is not rebound by the captured HID packets '
            "(firmware keeps its previous lighting)" % label
        )
    rgb = live if live is not None else color_for_binding(scene, binding, t)
    return 'Hardware preset "%s": %s' % (label, describe_binding(scene, binding, rgb))


def effect_period_seconds(effect: Effect, preset_name: str = "") -> float:
    """Wall-clock length of one effect loop, from the packet's tick total."""
    if effect.empty or effect.total <= 0:
        return 0.0
    rate = PREVIEW_RATE.get(preset_name, 1.0) or 1.0
    return float(effect.total) * TIME_UNIT / rate


def preset_period_seconds(preset: str) -> float:
    """Longest animated loop in a decoded preset, in seconds."""
    scene = decode_preset(preset)
    periods = [effect_period_seconds(effect, preset) for effect in scene.effects.values()]
    return max(periods) if periods else 0.0


def key_center(spec: Dict) -> Tuple[float, float]:
    x = (float(spec["x"]) + float(spec["w"]) * 0.5) / keyboard_layout.TOTAL_W
    y = (float(spec["y"]) + float(spec["h"]) * 0.5) / keyboard_layout.TOTAL_H
    return x, y
