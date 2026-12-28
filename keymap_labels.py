"""Key legends for the preview map.

Physical key positions and LED codes stay the same. Only the printed labels
change. Legends follow the XKB symbol tables (se, se nodeadkeys, and the
other layouts offered in the picker).
"""
from __future__ import annotations

import os
import shutil
import subprocess
from typing import Dict, List, Optional, Tuple

import keyboard_layout

# id, menu label, xkb layout, xkb variant ("" means the default variant)
LAYOUT_CHOICES: List[Tuple[str, str, str, str]] = [
    ("auto", "Auto-detect", "", ""),
    ("us", "English US", "us", ""),
    ("se", "Swedish", "se", ""),
    ("se-nodeadkeys", "Swedish (no dead keys)", "se", "nodeadkeys"),
    ("no", "Norwegian", "no", ""),
    ("dk", "Danish", "dk", ""),
    ("fi", "Finnish", "fi", ""),
    ("de", "German", "de", ""),
    ("gb", "English UK", "gb", ""),
]

LAYOUT_IDS = {item[0] for item in LAYOUT_CHOICES}

# Unshifted legends for keys whose print differs from the US map.
# Codes are the keyboard HID usages already used by keyboard_layout.
_LEGENDS: Dict[str, Dict[int, str]] = {
    "se": {
        0x35: "§\n½",
        0x2D: "?\n+",
        0x2E: "`\n´",
        0x2F: "Å",
        0x30: "^\n¨",
        0x33: "Ö",
        0x34: "Ä",
        0x31: "*\n'",
        0x32: "*\n'",
        0x64: ">\n<",
    },
    "se-nodeadkeys": {
        0x35: "§\n½",
        0x2D: "?\n+",
        0x2E: "`\n´",
        0x2F: "Å",
        0x30: "^\n¨",
        0x33: "Ö",
        0x34: "Ä",
        0x31: "*\n'",
        0x32: "*\n'",
        0x64: ">\n<",
    },
    "no": {
        0x35: "§\n|",
        0x2D: "?\n+",
        0x2E: "`\n\\",
        0x2F: "Å",
        0x30: "^\n¨",
        0x33: "Ø",
        0x34: "Æ",
        0x31: "*\n'",
        0x32: "*\n'",
        0x64: ">\n<",
    },
    "dk": {
        0x35: "§\n½",
        0x2D: "?\n+",
        0x2E: "`\n´",
        0x2F: "Å",
        0x30: "^\n¨",
        0x33: "Æ",
        0x34: "Ø",
        0x31: "*\n'",
        0x32: "*\n'",
        0x64: ">\n<",
    },
    "fi": {
        0x35: "§\n½",
        0x2D: "?\n+",
        0x2E: "`\n´",
        0x2F: "Å",
        0x30: "^\n¨",
        0x33: "Ö",
        0x34: "Ä",
        0x31: "*\n'",
        0x32: "*\n'",
        0x64: ">\n<",
    },
    "de": {
        0x35: "°\n^",
        0x1C: "Z",
        0x2D: "?\nß",
        0x2E: "`\n´",
        0x2F: "Ü",
        0x30: "*\n+",
        0x33: "Ö",
        0x34: "Ä",
        0x31: "'\n#",
        0x32: "'\n#",
        0x64: ">\n<",
        0x1D: "Y",
    },
    "gb": {
        0x35: "¬\n`",
        0x1F: "\"\n2",
        0x20: "£\n3",
        0x34: "@\n'",
        0x31: "~\n#",
        0x32: "~\n#",
        0x64: "|\n\\",
    },
}


def choice_label(layout_id: str) -> str:
    for item in LAYOUT_CHOICES:
        if item[0] == layout_id:
            return item[1]
    return layout_id


def _normalize_layout(layout: str, variant: str) -> Optional[str]:
    layout = (layout or "").strip().lower()
    variant = (variant or "").strip().lower()
    if not layout:
        return None
    if layout == "se" and variant == "nodeadkeys":
        return "se-nodeadkeys"
    if layout in ("us", "se", "no", "dk", "fi", "de", "gb"):
        return layout
    if layout == "en" and variant in ("", "us"):
        return "us"
    return None


def _read_kxkbrc() -> Optional[str]:
    path = os.path.join(os.path.expanduser("~"), ".config", "kxkbrc")
    layout = ""
    variant = ""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("LayoutList="):
                    layout = line.split("=", 1)[1].split(",")[0]
                elif line.startswith("VariantList="):
                    variant = line.split("=", 1)[1].split(",")[0]
    except OSError:
        return None
    return _normalize_layout(layout, variant)


def _run_query(cmd: List[str]) -> str:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=2, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if proc.returncode != 0:
        return ""
    return proc.stdout or ""


def _parse_localectl(text: str) -> Optional[str]:
    layout = ""
    variant = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("X11 Layout:"):
            layout = stripped.split(":", 1)[1].strip().split(",")[0]
        elif stripped.startswith("X11 Variant:"):
            variant = stripped.split(":", 1)[1].strip().split(",")[0]
    return _normalize_layout(layout, variant)


def _parse_setxkbmap(text: str) -> Optional[str]:
    layout = ""
    variant = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("layout:"):
            layout = stripped.split(":", 1)[1].strip().split(",")[0]
        elif stripped.startswith("variant:"):
            variant = stripped.split(":", 1)[1].strip().split(",")[0]
    return _normalize_layout(layout, variant)


def detect_layout() -> str:
    """Return a layout id from KDE, then localectl, then setxkbmap."""
    found = _read_kxkbrc()
    if found:
        return found
    if shutil.which("localectl"):
        found = _parse_localectl(_run_query(["localectl", "status"]))
        if found:
            return found
    if shutil.which("setxkbmap"):
        found = _parse_setxkbmap(_run_query(["setxkbmap", "-query"]))
        if found:
            return found
    return "us"


def resolve_layout(choice: Optional[str]) -> str:
    if choice in LAYOUT_IDS and choice != "auto":
        return str(choice)
    return detect_layout()


def label_for_codes(layout_id: str, codes: List[int], fallback: str) -> str:
    legends = _LEGENDS.get(layout_id) or {}
    for code in codes:
        if int(code) in legends:
            return legends[int(code)]
    return fallback


def labels_for_layout(layout_id: str) -> Dict[int, str]:
    """Map every physical code to the legend shown for this layout."""
    resolved = layout_id if layout_id in _LEGENDS or layout_id == "us" else "us"
    out: Dict[int, str] = {}
    for spec in keyboard_layout.KEYS:
        label = label_for_codes(resolved, list(spec["codes"]), spec["label"])
        for code in spec["codes"]:
            out[int(code)] = label
    return out
