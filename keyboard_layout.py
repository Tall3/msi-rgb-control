"""Keyboard layout (US) with SteelSeries KLC codes.

Each key: dict(label, codes, x, y, w, h, groups)
  * x, y, w, h in key units (1.0 = one regular key, including spacing)
  * codes: KLC/HID matrix codes. Empty list = no RGB LED (the power button).
"""
from __future__ import annotations

from typing import Dict, List, Set

# Main block is 15 units after Enter, Backspace, and the right-edge */\\ key
# are one unit narrower. The numpad starts on that edge. The top row, from Esc
# through the power key, is shorter than the other rows and spans the full keyboard width.
MAIN_W = 15.0
GAP = 0.0
NUM_X = 15.0
TOTAL_W = NUM_X + 4.0
TOP_H = 0.72
TOTAL_H = 5.72
ROW_Y = (TOP_H, TOP_H + 1.0, TOP_H + 2.0, TOP_H + 3.0, TOP_H + 4.0)

POWER_ID = -1  # virtual code for the power button (real KLC codes live in led_map.json)

KEYS: List[Dict] = []


def _k(label, codes, x, y, w=1.0, h=1.0, groups=()):
    KEYS.append({"label": label, "codes": list(codes), "x": float(x), "y": float(y),
                 "w": float(w), "h": float(h), "groups": set(groups), "rgb": True,
                 "power": POWER_ID in codes})


# ---- Row 0: Esc through the power key, compressed to the full keyboard width
_top = [("Esc", [0x29], {"mods"})]
_top += [("F%d" % i, [0x3A + i - 1], {"f_row"}) for i in range(1, 13)]
_top += [("Scroll\nLock", [0x47], {"mods"}), ("Insert", [0x49], {"mods"}), ("Delete", [0x4C], {"mods"})]
_top += [("PrtScr\nSysRq", [0x46], {"mods"}), ("PgUp\nHome", [0x4B, 0x4A], {"mods"}),
         ("PgDn\nEnd", [0x4E, 0x4D], {"mods"}), ("\u23fb", [POWER_ID], set())]
_tw = TOTAL_W / len(_top)
for i, (lab, codes, g) in enumerate(_top):
    _k(lab, codes, i * _tw, 0.0, _tw, TOP_H, g)

# ---- Row 1
_r1 = [("~\n\u0060", [0x35], 1.0, {"num_row"})]
for i, ch in enumerate("1234567890"):
    _r1.append((ch, [0x1E + i], 1.0, {"num_row"}))
_r1 += [("_\n-", [0x2D], 1.0, {"num_row"}), ("+\n=", [0x2E], 1.0, {"num_row"}),
        ("\u2190 Backspace", [0x2A], 2.0, {"mods"})]
x = 0.0
for lab, codes, w, g in _r1:
    _k(lab, codes, x, ROW_Y[0], w, 1, g)
    x += w
for i, (lab, code) in enumerate([("Num\nLock", 0x53), ("/", 0x54), ("*", 0x55), ("-", 0x56)]):
    _k(lab, [code], NUM_X + i, ROW_Y[0], 1, 1, {"numpad"})

# ---- Row 2
_r2 = [("Tab", [0x2B], 1.5, {"mods"})]
for ch, code in zip("QWERTYUIOP", [0x14, 0x1A, 0x08, 0x15, 0x17, 0x1C, 0x18, 0x0C, 0x12, 0x13]):
    _r2.append((ch, [code], 1.0, {"letters", "wasd"} if ch == "W" else {"letters"}))
# Right-edge key of the main block. Swedish legends show this as * / '.
_r2 += [("[", [0x2F], 1.0, {"letters"}), ("]", [0x30], 1.0, {"letters"}), ("\\", [0x31, 0x32], 1.5, {"letters"})]
x = 0.0
for lab, codes, w, g in _r2:
    _k(lab, codes, x, ROW_Y[1], w, 1, g)
    x += w
for i, (lab, code) in enumerate([("7", 0x5F), ("8", 0x60), ("9", 0x61)]):
    _k(lab, [code], NUM_X + i, ROW_Y[1], 1, 1, {"numpad"})
_k("+", [0x57], NUM_X + 3, ROW_Y[1], 1, 2, {"numpad"})

# ---- Row 3
_r3 = [("Caps Lock", [0x39], 1.75, {"mods"})]
for ch, code in zip("ASDFGHJKL", [0x04, 0x16, 0x07, 0x09, 0x0A, 0x0B, 0x0D, 0x0E, 0x0F]):
    g = {"letters", "wasd"} if ch in "ASD" else {"letters"}
    _r3.append((ch, [code], 1.0, g))
_r3 += [(";", [0x33], 1.0, {"letters"}), ("'", [0x34], 1.0, {"letters"}), ("Enter \u21b5", [0x28], 2.25, {"mods"})]
x = 0.0
for lab, codes, w, g in _r3:
    _k(lab, codes, x, ROW_Y[2], w, 1, g)
    x += w
for i, (lab, code) in enumerate([("4", 0x5C), ("5", 0x5D), ("6", 0x5E)]):
    _k(lab, [code], NUM_X + i, ROW_Y[2], 1, 1, {"numpad"})

# ---- Row 4
_r4 = [("Shift", [0xE1], 2.25, {"mods"})]
for ch, code in zip("ZXCVBNM", [0x1D, 0x1B, 0x06, 0x19, 0x05, 0x11, 0x10]):
    _r4.append((ch, [code], 1.0, {"letters"}))
_r4 += [(",", [0x36], 1.0, {"letters"}), (".", [0x37], 1.0, {"letters"}), ("/", [0x38], 1.0, {"letters"}),
        ("Shift", [0xE5], 1.75, {"mods"}), ("\u2191", [0x52], 1.0, {"arrows"})]
x = 0.0
for lab, codes, w, g in _r4:
    _k(lab, codes, x, ROW_Y[3], w, 1, g)
    x += w
for i, (lab, code) in enumerate([("1", 0x59), ("2", 0x5A), ("3", 0x5B)]):
    _k(lab, [code], NUM_X + i, ROW_Y[3], 1, 1, {"numpad"})
_k("Enter", [0x58], NUM_X + 3, ROW_Y[3], 1, 2, {"numpad"})

# ---- Row 5
_r5 = [("Ctrl", [0xE0], 1.5, {"mods"}), ("Win", [0xE3], 1.0, {"mods"}), ("Alt", [0xE2], 1.0, {"mods"}),
       ("", [0x2C], 5.5, {"mods"}), ("Alt Gr", [0xE6], 1.0, {"mods"}), ("\\", [0x64], 1.0, {"mods"}),
       ("Copilot", [0x65], 1.0, {"mods"}), ("Fn", [0xF0], 1.0, {"mods"}),
       ("\u2190", [0x50], 1.0, {"arrows"}), ("\u2193", [0x51], 1.0, {"arrows"}), ("\u2192", [0x4F], 1.0, {"arrows"})]
x = 0.0
for lab, codes, w, g in _r5:
    _k(lab, codes, x, ROW_Y[4], w, 1, g)
    x += w
# Numpad 0 sits under numpad 2; Right arrow sits under numpad 1.
_k("0", [0x62], NUM_X + 1, ROW_Y[4], 1, 1, {"numpad"})
_k(".", [0x63], NUM_X + 2, ROW_Y[4], 1, 1, {"numpad"})


def all_physical_codes() -> List[int]:
    codes: Set[int] = set()
    for k in KEYS:
        codes.update(c for c in k["codes"] if c >= 0)
    return sorted(codes)


def codes_for_group(group: str) -> Set[int]:
    out: Set[int] = set()
    for k in KEYS:
        if k["codes"] and (group == "all" or group in k["groups"]):
            out.update(k["codes"])
    return out


def code_to_label() -> Dict[int, str]:
    out: Dict[int, str] = {}
    for k in KEYS:
        for c in k["codes"]:
            out[c] = k["label"].replace("\n", " ")
    return out
