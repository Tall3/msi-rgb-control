"""Backend for MSI RGB Control (v2: per-key, separate logo/light bar, unified state).

Built on the tools bundled in the AppImage under vendor/:
  * msi-perkeyrgb  (SteelSeries KLC USB 1038:1122, HID feature/output reports)
  * msi-lightbar-linux (0x0e matrix protocol, region-wipe-safe batching, profiles)

All control uses targeted 0x0e matrix packets with batch sizes that never
collide with firmware region IDs (0x0b, 0x18, 0x24, 0x2a). That means:
  1. Changing the logo or light bar NEVER overwrites the keyboard.
  2. Changing individual keys only sends the keys that changed.
  3. All physical keys + logo + light bar are stored in one unified state.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import keyboard_layout

APP_DIR_NAME = "msi-rgb-control"


def _base_dir() -> str:
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _setup_paths() -> None:
    here = _base_dir()
    candidates = [
        os.path.join(here, "vendor"),
        os.environ.get("MSI_PERKEYRGB_PATH", ""),
        os.path.expanduser("~/msi-perkeyrgb"),
        os.path.expanduser("~/Program/msi-lightbar-linux"),
    ]
    for p in candidates:
        if p and os.path.isdir(p) and p not in sys.path:
            sys.path.append(p)


_setup_paths()

from msi_lightbar import controller, device, profiles, protocol  # noqa: E402
from msi_perkeyrgb.hidapi_wrapping import (  # noqa: E402
    HIDLibraryError, HIDNotFoundError, HIDOpenError,
)
try:
    from msi_perkeyrgb.hidapi_wrapping import HIDSendError  # noqa: E402
except ImportError:  # pragma: no cover
    class HIDSendError(Exception):
        pass


DEFAULT_USB_ID = (0x1038, 0x1122)
DEFAULT_USB_ID_TEXT = "1038:1122"
USB_ID_ENV = "MSI_RGB_USB_ID"
USB_ID_TEXT = "%04x:%04x" % tuple(device.USB_ID)
_USB_ID_RE = re.compile(r"^([0-9a-fA-F]{4}):([0-9a-fA-F]{4})$")
_usb_id_source = "default"


def parse_usb_id(text: str) -> Tuple[int, int]:
    """Parse VVVV:PPPP into a (vendor, product) pair."""
    raw = (text or "").strip()
    match = _USB_ID_RE.fullmatch(raw)
    if not match:
        raise RGBError("USB ID must look like 1038:1122 (four hex digits, a colon, four hex digits).")
    return int(match.group(1), 16), int(match.group(2), 16)


def format_usb_id(pair: Tuple[int, int]) -> str:
    return "%04x:%04x" % (int(pair[0]), int(pair[1]))


def usb_id_source() -> str:
    return _usb_id_source


def saved_usb_id() -> Optional[str]:
    """Return the usb_id stored in state.json, or None if it is missing or invalid."""
    data = _read_json("state.json", None)
    if not isinstance(data, dict):
        return None
    raw = data.get("usb_id")
    if not raw:
        return None
    try:
        return format_usb_id(parse_usb_id(str(raw)))
    except RGBError:
        return None


def resolve_usb_id(cli: Optional[str] = None, env: Optional[str] = None,
                   saved: Optional[str] = None) -> Tuple[str, str]:
    """Pick the active USB ID. Precedence: CLI, then env, then config, then 1038:1122."""
    for source, value in (("cli", cli), ("env", env), ("config", saved)):
        if value is None or str(value).strip() == "":
            continue
        return format_usb_id(parse_usb_id(str(value))), source
    return DEFAULT_USB_ID_TEXT, "default"


def apply_usb_id(text: str, source: str = "config") -> str:
    """Point the HID backend at this USB ID for the current process."""
    global USB_ID_TEXT, _usb_id_source
    vid, pid = parse_usb_id(text)
    device.VENDOR_ID = vid
    device.PRODUCT_ID = pid
    device.USB_ID = (vid, pid)
    USB_ID_TEXT = format_usb_id((vid, pid))
    _usb_id_source = source
    return USB_ID_TEXT


def configure_usb_id(cli: Optional[str] = None) -> str:
    """Resolve and apply the USB ID from CLI, environment, saved config, or the default."""
    env = os.environ.get(USB_ID_ENV)
    chosen, source = resolve_usb_id(cli=cli, env=env, saved=saved_usb_id())
    return apply_usb_id(chosen, source)


def list_hidraw_devices() -> List[Dict]:
    """List hidraw nodes with vendor, product, and the HID product name."""
    found: List[Dict] = []
    for path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        uevent = os.path.join(path, "device", "uevent")
        try:
            with open(uevent, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        fields = {}
        for line in text.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                fields[key] = value
        hid_id = fields.get("HID_ID", "")
        parts = hid_id.split(":")
        if len(parts) != 3:
            continue
        try:
            vid = int(parts[1], 16)
            pid = int(parts[2], 16)
        except ValueError:
            continue
        name = fields.get("HID_NAME", "").strip() or "Unknown HID device"
        found.append({
            "node": "/dev/" + os.path.basename(path),
            "vendor": vid,
            "product": pid,
            "usb_id": format_usb_id((vid, pid)),
            "name": name,
            "steelseries": vid == 0x1038,
        })
    found.sort(key=lambda item: (not item["steelseries"], item["usb_id"], item["node"]))
    return found

PROFILE_LABELS = {
    "night": "Night",
    "amber": "Amber",
    "glow": "Glow (with light bar)",
    "red": "Red",
    "xmas": "Christmas",
    "matrix": "Matrix",
    "ocean": "Ocean",
    "lava": "Lava",
    "synthwave": "Synthwave",
    "grape": "Grape",
    "rainbow": "Rainbow",
    "off": "Off",
}

VENDOR_PRESET_LABELS = {
    "default": "Default (msi-perkeyrgb)",
    "aqua": "Aqua (msi-perkeyrgb)",
    "chakra": "Chakra (msi-perkeyrgb)",
    "disco": "Disco (msi-perkeyrgb)",
    "drain": "Drain (msi-perkeyrgb)",
    "freeway": "Freeway (msi-perkeyrgb)",
    "rainbow-split": "Rainbow split (msi-perkeyrgb)",
    "roulette": "Roulette (msi-perkeyrgb)",
}


def vendor_presets() -> List[str]:
    """Return available built-in presets from msi-perkeyrgb for the selected model."""
    from msi_perkeyrgb.msi_keyboard import MSI_Keyboard
    presets = MSI_Keyboard.get_model_presets(device.MODEL)
    ordered = [k for k in VENDOR_PRESET_LABELS if k in presets]
    for k in sorted(presets):
        if k not in ordered:
            ordered.append(k)
    return ordered

PHYSICAL_CODES: List[int] = keyboard_layout.all_physical_codes()


class RGBError(Exception):
    """Error with a user-friendly English message."""


# ------------------------------------------------------------------ config
def config_dir() -> str:
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    d = os.path.join(xdg, APP_DIR_NAME)
    os.makedirs(d, exist_ok=True)
    return d


def _read_json(name: str, default):
    try:
        with open(os.path.join(config_dir(), name), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(name: str, data) -> None:
    path = os.path.join(config_dir(), name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def norm_hex(h: str) -> str:
    h = (h or "").strip().lstrip("#").lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6 or any(c not in "0123456789abcdef" for c in h):
        raise RGBError("Invalid color code: %s (enter RRGGBB, e.g. ff8800)" % h)
    return h


def hex_to_rgb(h: str) -> Tuple[int, int, int]:
    h = norm_hex(h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def scale(rgb: Tuple[int, int, int], brightness: int) -> Tuple[int, int, int]:
    b = max(0, min(100, int(brightness)))
    return (
        int(round(rgb[0] * b / 100.0)),
        int(round(rgb[1] * b / 100.0)),
        int(round(rgb[2] * b / 100.0)),
    )


def effective_rgb(color: str, key_brightness: int, global_brightness: int) -> Tuple[int, int, int]:
    """Color scaled by both the key's own brightness and the global brightness."""
    return scale(scale(hex_to_rgb(color), key_brightness), global_brightness)


def key_brightness_of(state: Dict, code) -> int:
    kb = state.get("key_brightness") or {}
    try:
        return max(0, min(100, int(kb.get(str(code), kb.get(code, 100)))))
    except (TypeError, ValueError):
        return 100


def default_key_brightness() -> Dict[str, int]:
    return {str(code): 100 for code in PHYSICAL_CODES}


def default_keys(color: str = "4d1a00") -> Dict[str, str]:
    c = norm_hex(color)
    return {str(code): c for code in PHYSICAL_CODES}


def profile_keys(name: str) -> Tuple[Dict[str, str], str]:
    """Convert an msi-lightbar profile to (per-key map, bar_hex)."""
    if name not in profiles.PROFILES:
        raise RGBError("Unknown profile: %s" % name)
    prof = profiles.PROFILES[name]
    keys = default_keys(prof["base"])
    phys_set = set(PHYSICAL_CODES)
    for spec, color in prof.get("accents", {}).items():
        c = norm_hex(color)
        for code in protocol.parse_codes(spec):
            if code in phys_set:
                keys[str(code)] = c
    bar_hex = norm_hex(prof.get("bar", "000000"))
    return keys, bar_hex


def normalize_state(raw: Dict) -> Dict:
    """Ensure the state always has a complete unified structure."""
    st = dict(raw) if isinstance(raw, dict) else {}
    # Migration from v1 format (settings.json / old favorites)
    if "keys" not in st or not isinstance(st.get("keys"), dict):
        if st.get("kind") == "profile" and st.get("profile") in profiles.PROFILES:
            keys, bar_hex = profile_keys(st["profile"])
            st["keys"] = keys
            st.setdefault("logo", bar_hex)
            st.setdefault("lightbar", bar_hex)
            st["active_profile"] = st["profile"]
        else:
            kb_hex = st.get("keyboard") or "4d1a00"
            bar_hex = st.get("bar") or "000000"
            try:
                kb_hex = norm_hex(kb_hex)
            except RGBError:
                kb_hex = "4d1a00"
            try:
                bar_hex = norm_hex(bar_hex)
            except RGBError:
                bar_hex = "000000"
            st["keys"] = default_keys(kb_hex)
            st.setdefault("logo", bar_hex)
            st.setdefault("lightbar", bar_hex)
    else:
        base_fallback = "000000"
        cleaned: Dict[str, str] = {}
        for code in PHYSICAL_CODES:
            val = st["keys"].get(str(code), st["keys"].get(code, base_fallback))
            try:
                cleaned[str(code)] = norm_hex(val)
            except RGBError:
                cleaned[str(code)] = base_fallback
        st["keys"] = cleaned

    raw_kb = st.get("key_brightness") if isinstance(st.get("key_brightness"), dict) else {}
    kb_clean: Dict[str, int] = {}
    for code in PHYSICAL_CODES:
        val = raw_kb.get(str(code), raw_kb.get(code, 100))
        try:
            kb_clean[str(code)] = max(0, min(100, int(val)))
        except (TypeError, ValueError):
            kb_clean[str(code)] = 100
    st["key_brightness"] = kb_clean

    if "power" not in st or st.get("power") is None:
        st["power"] = st.get("lightbar", "000000")
    for field in ("logo", "lightbar", "power"):
        try:
            st[field] = norm_hex(st.get(field, "000000"))
        except RGBError:
            st[field] = "000000"

    try:
        st["brightness"] = max(0, min(100, int(st.get("brightness", 100))))
    except (TypeError, ValueError):
        st["brightness"] = 100
    try:
        st["power_brightness"] = max(0, min(100, int(st.get("power_brightness", 100))))
    except (TypeError, ValueError):
        st["power_brightness"] = 100
    st["live"] = bool(st.get("live", True))
    st.setdefault("active_profile", None)
    preset = st.get("active_vendor_preset")
    if preset not in (
        "default", "aqua", "chakra", "disco", "drain", "freeway", "rainbow-split", "roulette",
    ):
        preset = None
    st["active_vendor_preset"] = preset
    raw_overrides = st.get("preset_overrides") if isinstance(st.get("preset_overrides"), list) else []
    overrides: List[int] = []
    seen = set()
    if preset:
        for item in raw_overrides:
            try:
                code = int(item)
            except (TypeError, ValueError):
                continue
            if code in PHYSICAL_CODES and code not in seen:
                seen.add(code)
                overrides.append(code)
    st["preset_overrides"] = overrides
    layout = st.get("keyboard_layout")
    if layout not in ("auto", "us", "se", "se-nodeadkeys", "no", "dk", "fi", "de", "gb"):
        layout = "auto"
    st["keyboard_layout"] = layout
    raw_usb = st.get("usb_id")
    if raw_usb:
        try:
            st["usb_id"] = format_usb_id(parse_usb_id(str(raw_usb)))
        except RGBError:
            st.pop("usb_id", None)
    else:
        st.pop("usb_id", None)
    return st


def load_state() -> Dict:
    data = _read_json("state.json", None)
    if data is None:
        # Fall back to v1 settings.json if it exists
        old = _read_json("settings.json", None)
        if isinstance(old, dict) and old:
            return normalize_state(old)
        # Otherwise read msi-lightbar config.json only as a starting color
        z = current_lightbar_zones()
        return normalize_state({
            "keyboard": z.get("keyboard", "4d1a00"),
            "bar": z.get("bar", "000000"),
            "brightness": 100,
            "live": True,
        })
    return normalize_state(data)


def save_state(state: Dict) -> None:
    _write_json("state.json", normalize_state(state))


def load_favorites() -> List[Dict]:
    data = _read_json("favorites.json", [])
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        if isinstance(item, dict):
            n = normalize_state(item)
            n["name"] = str(item.get("name", "Untitled"))
            out.append(n)
    return out


def save_favorites(favs: List[Dict]) -> None:
    _write_json("favorites.json", favs)


def current_lightbar_zones() -> Dict[str, str]:
    try:
        from msi_lightbar import config as lb_config
        return lb_config.get_zones(lb_config.load_config())
    except Exception:  # noqa: BLE001
        return {"keyboard": "4d1a00", "bar": "000000"}


# --------------------------------------------------- logo / lightbar LED map
def all_chassis_codes() -> List[int]:
    """All non-keyboard codes in the KLC matrix (bar + logo + BAR_EXTRA_CODES)."""
    codes = protocol.dedupe(device.bar_codes())
    phys = set(PHYSICAL_CODES)
    return [c for c in codes if c not in phys]


def load_led_map() -> Dict[str, List[int]]:
    raw = _read_json("led_map.json", {})
    if not isinstance(raw, dict):
        raw = {}
    def _clean(lst) -> List[int]:
        if not isinstance(lst, list):
            return []
        out = []
        for x in lst:
            try:
                v = int(x)
                if 0 <= v <= 255 and v not in out:
                    out.append(v)
            except (TypeError, ValueError):
                pass
        return out
    return {
        "logo_codes": _clean(raw.get("logo_codes", [])),
        "lightbar_codes": _clean(raw.get("lightbar_codes", [])),
        "power_codes": _clean(raw.get("power_codes", [])),
    }


def save_led_map(logo_codes: Sequence[int], lightbar_codes: Sequence[int],
                 power_codes: Sequence[int] = ()) -> Dict[str, List[int]]:
    data = {
        "logo_codes": sorted({int(c) for c in logo_codes if 0 <= int(c) <= 255}),
        "lightbar_codes": sorted({int(c) for c in lightbar_codes if 0 <= int(c) <= 255}),
        "power_codes": sorted({int(c) for c in power_codes if 0 <= int(c) <= 255}),
    }
    _write_json("led_map.json", data)
    return data


def chassis_mapping() -> Dict:
    """Map logo, light bar, and power button against KLC chassis codes.

    * power_codes (if mapped) always belong to the power button and are removed from logo/light bar.
    * If logo or light bar has been mapped they are split as before (the one that was not
      mapped explicitly gets all remaining chassis codes).
    * If neither logo nor light bar has been mapped they share all chassis codes except the power button's.
    """
    all_codes = all_chassis_codes()
    m = load_led_map()
    power = list(m["power_codes"])
    pset = set(power)
    logo = [c for c in m["logo_codes"] if c not in pset]
    bar = [c for c in m["lightbar_codes"] if c not in pset]
    base = {"power_codes": power, "power_mapped": bool(power), "all_codes": all_codes}
    if logo and bar:
        return dict(base, separated=True, logo_codes=logo, lightbar_codes=bar)
    if logo:
        lset = set(logo)
        return dict(base, separated=True, logo_codes=logo,
                    lightbar_codes=[c for c in all_codes if c not in lset and c not in pset])
    if bar:
        bset = set(bar)
        return dict(base, separated=True, logo_codes=[c for c in all_codes if c not in bset and c not in pset],
                    lightbar_codes=bar)
    shared = [c for c in all_codes if c not in pset]
    return dict(base, separated=False, logo_codes=shared, lightbar_codes=shared)


def parse_hex_code_list(text: str) -> List[int]:
    """Parse e.g. '0x87, 88, 90-91' into a list of int codes (0..255)."""
    out: List[int] = []
    for tok in (text or "").replace(",", " ").split():
        t = tok.strip().lower()
        if not t:
            continue
        try:
            if "-" in t:
                a, b = t.split("-", 1)
                ia, ib = int(a, 16), int(b, 16)
                if ia > ib:
                    ia, ib = ib, ia
                for v in range(ia, ib + 1):
                    if 0 <= v <= 255 and v not in out:
                        out.append(v)
            else:
                v = int(t, 16)
                if 0 <= v <= 255 and v not in out:
                    out.append(v)
        except ValueError as e:
            raise RGBError("Invalid hex code: '%s' (use e.g. 87, 88 or 0x01)" % tok) from e
    return out


# --------------------------------------------------------------- HID layer
def find_hidraw() -> List[str]:
    vid, pid = device.USB_ID
    out = []
    for p in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(os.path.join(p, "device", "uevent")) as f:
                txt = f.read()
        except OSError:
            continue
        for line in txt.splitlines():
            if line.startswith("HID_ID="):
                parts = line.split("=")[1].split(":")
                if len(parts) == 3 and int(parts[1], 16) == vid and int(parts[2], 16) == pid:
                    out.append("/dev/" + os.path.basename(p))
    return out


def device_status() -> Dict:
    nodes = find_hidraw()
    writable = [n for n in nodes if os.access(n, os.R_OK | os.W_OK)]
    return {"usb_id": USB_ID_TEXT, "nodes": nodes, "writable": writable, "ok": bool(writable)}


def _translate(exc: Exception) -> RGBError:
    nodes = find_hidraw()
    if isinstance(exc, HIDLibraryError):
        return RGBError("Could not load the HID library (libhidapi-hidraw). "
                        "Install the hidapi package.")
    if isinstance(exc, HIDNotFoundError):
        return RGBError("RGB controller not found (USB %s). Is the keyboard connected?" % USB_ID_TEXT)
    if isinstance(exc, HIDOpenError):
        if nodes and not any(os.access(n, os.W_OK) for n in nodes):
            return RGBError("Access denied to %s. Missing permission – check the udev rule "
                            "for %s." % (", ".join(nodes), USB_ID_TEXT))
        return RGBError("Could not open the RGB controller (%s)." % USB_ID_TEXT)
    if isinstance(exc, HIDSendError):
        return RGBError("The RGB controller returned an error when the command was sent.")
    if isinstance(exc, PermissionError):
        return RGBError("Access denied: %s" % exc)
    if isinstance(exc, SystemExit):
        return RGBError(str(exc))
    return RGBError("%s: %s" % (type(exc).__name__, exc))


def _close(kb) -> None:
    try:
        dev = getattr(kb, "_device", None)
        hid = getattr(kb, "_hidapi", None)
        if dev and hid:
            hid.hid_close(dev)
    except Exception:  # noqa: BLE001
        pass


def _open(dry_run: bool):
    try:
        return controller.open_keyboard(dry_run)
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e


def _send_entries(kb, entries: Sequence[Tuple[int, Tuple[int, int, int]]]) -> int:
    """Send (code, (r, g, b)) pairs in safe 0x0e packets that avoid region-wipe values."""
    avoid = device.region_count_codes()
    # Keep the last color per code if a code happens to appear twice
    deduped: Dict[int, Tuple[int, int, int]] = {}
    for code, rgb in entries:
        deduped[int(code) & 0xFF] = rgb
    items = list(deduped.items())
    n = len(items)
    i = 0
    written = 0
    while i < n:
        size = min(protocol.MAXB, n - i)
        while size in avoid and size > 1:
            size -= 1
        batch = items[i:i + size]
        kb.send_feature_report(protocol.make_matrix_packet(batch))
        protocol.commit(kb)
        written += len(batch)
        i += size
    return written


def apply_keys(key_colors: Dict[int, str], brightness: int = 100, dry_run: bool = False,
               key_brightness: Optional[Dict] = None) -> str:
    """Send color ONLY to the given physical key codes (does not touch logo/light bar).

    key_brightness: optional map of code -> 0..100 (the key's own brightness).
    """
    kbmap = key_brightness or {}
    entries = []
    for code, hx in key_colors.items():
        kbr = kbmap.get(str(code), kbmap.get(code, kbmap.get(int(code), 100)))
        try:
            kbr = int(kbr)
        except (TypeError, ValueError):
            kbr = 100
        entries.append((int(code), effective_rgb(hx, kbr, brightness)))
    if not entries:
        return "no keys selected"
    kb = _open(dry_run)
    try:
        n = _send_entries(kb, entries)
        controller.disable_lock_leds()
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    return "%d keys updated (global brightness %d %%)" % (n, int(brightness))


def apply_logo(color: str, brightness: int = 100, dry_run: bool = False) -> str:
    """Send color ONLY to the logo codes (NEVER touches the keyboard)."""
    rgb = scale(hex_to_rgb(color), brightness)
    m = chassis_mapping()
    codes = m["logo_codes"]
    kb = _open(dry_run)
    try:
        n = _send_entries(kb, [(c, rgb) for c in codes])
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    if m["separated"]:
        return "logo #%02x%02x%02x (%d LED codes, brightness %d %%)" % (rgb + (n, int(brightness)))
    return "logo + light bar #%02x%02x%02x (unmapped, brightness %d %%)" % (rgb + (int(brightness),))


def apply_lightbar(color: str, brightness: int = 100, dry_run: bool = False) -> str:
    """Send color ONLY to the light bar codes (NEVER touches the keyboard)."""
    rgb = scale(hex_to_rgb(color), brightness)
    m = chassis_mapping()
    codes = m["lightbar_codes"]
    kb = _open(dry_run)
    try:
        n = _send_entries(kb, [(c, rgb) for c in codes])
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    if m["separated"]:
        return "light bar #%02x%02x%02x (%d LED codes, brightness %d %%)" % (rgb + (n, int(brightness)))
    return "light bar + logo #%02x%02x%02x (unmapped, brightness %d %%)" % (rgb + (int(brightness),))


def apply_power(color: str, brightness: int = 100, power_brightness: int = 100, dry_run: bool = False) -> str:
    """Send color to the power button (⏻).

    If the power button has its own mapped LED codes, only those are written.
    Otherwise the light bar/logo codes are controlled directly without an error.
    """
    m = chassis_mapping()
    rgb = effective_rgb(color, power_brightness, brightness)
    codes = m["power_codes"] if m["power_mapped"] else m["lightbar_codes"]
    kb = _open(dry_run)
    try:
        n = _send_entries(kb, [(c, rgb) for c in codes])
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    if m["power_mapped"]:
        return "power button #%02x%02x%02x (%d LED codes, brightness %d %% × %d %%)" % (
            rgb + (n, int(power_brightness), int(brightness)))
    if m["separated"]:
        return "light bar / ⏻ #%02x%02x%02x (%d LED codes, brightness %d %% × %d %%)" % (
            rgb + (n, int(power_brightness), int(brightness)))
    return "logo / light bar (⏻) #%02x%02x%02x (%d LED codes, brightness %d %% × %d %%)" % (
        rgb + (n, int(power_brightness), int(brightness)))


def _effect_bind_packet(codes: List[int], slot: int) -> bytearray:
    """Bind keys to an effect slot with a mode-0 0x0E table."""
    n = len(codes)
    packet = [0x0E, 0x00, n & 0xFF, 0x00]
    for code in codes:
        packet += [0, 0, 0, 0, 0, 0, 0, 0, slot & 0xFF, 0x00, 0x00, int(code) & 0xFF]
    packet += [0] * (12 * (42 - n))
    packet += [0] * 14 + [0x08, 0x39]
    if len(packet) != 524:
        raise RGBError("Drain key packet has the wrong length.")
    return bytearray(packet)


def _preset_reports(preset_name: str, reports: List[str]) -> List:
    """Return the packets to send for a preset.

    The bundled GE75 Drain capture programs only 11 keys. Keep its valid Drain
    effect packet, and bind every physical key to that effect. Empty effect
    frames are never sent.
    """
    if preset_name != "drain":
        return list(reports)
    effect_packets = []
    for hex_pkt in reports:
        packet = bytes.fromhex(hex_pkt)
        if packet and packet[0] == 0x0B and packet[0x96] >= 1 and (packet[0x98] | (packet[0x99] << 8)) >= 1:
            effect_packets.append(hex_pkt)
    if not effect_packets:
        raise RGBError("Drain preset has no safe effect packet.")
    codes = list(PHYSICAL_CODES)
    avoid = device.region_count_codes()
    tables = []
    i = 0
    while i < len(codes):
        size = min(40, len(codes) - i)
        while size in avoid and size > 1:
            size -= 1
        tables.append(_effect_bind_packet(codes[i:i + size], 0))
        i += size
    return effect_packets + tables


def apply_vendor_preset(preset_name: str, dry_run: bool = False,
                        overrides: Optional[Dict[int, str]] = None,
                        brightness: int = 100,
                        key_brightness: Optional[Dict] = None) -> str:
    """Send a built-in SteelSeries preset from msi-perkeyrgb (e.g. aqua, disco, roulette).

    The 0x0E region table can bind one key to an effect slot and another key to a
    steady colour in the same configuration. ``overrides`` maps key codes to static
    hex colours; those keys are rewritten as mode-1 static entries after the preset
    packets, and every other key keeps the preset effect.
    """
    from msi_perkeyrgb.msi_keyboard import MSI_Keyboard
    from msi_perkeyrgb.msiprotocol import make_refresh_packet
    presets = MSI_Keyboard.get_model_presets(device.MODEL)
    if preset_name not in presets:
        raise RGBError("Unknown msi-perkeyrgb preset: %s" % preset_name)
    reports = _preset_reports(preset_name, presets[preset_name])
    kb = _open(dry_run)
    try:
        for hex_pkt in reports:
            kb.send_feature_report(bytearray.fromhex(hex_pkt) if isinstance(hex_pkt, str) else bytearray(hex_pkt))
        kb.send_output_report(bytearray(make_refresh_packet()))
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    label = VENDOR_PRESET_LABELS.get(preset_name, preset_name)
    summary = "preset '%s' (%d packets)" % (label, len(reports))
    if overrides:
        apply_keys(overrides, brightness, dry_run=dry_run, key_brightness=key_brightness)
        summary += ", %d key override(s)" % len(overrides)
    return summary


def apply_all(state: Dict, dry_run: bool = False) -> str:
    """Send the entire unified state (all keys + logo + light bar)."""
    st = normalize_state(state)
    br = st["brightness"]
    key_entries = [(int(c), effective_rgb(hx, key_brightness_of(st, c), br)) for c, hx in st["keys"].items()]
    m = chassis_mapping()
    logo_rgb = scale(hex_to_rgb(st["logo"]), br)
    bar_rgb = effective_rgb(st["lightbar"], st["power_brightness"] if not m["power_mapped"] else 100, br)
    if not m["separated"] and not m["power_mapped"]:
        logo_rgb = effective_rgb(st["logo"], st["power_brightness"], br)
    if m["separated"]:
        chassis_entries = [(c, bar_rgb) for c in m["lightbar_codes"]] + [(c, logo_rgb) for c in m["logo_codes"]]
    else:
        # Unmapped mode: use the logo color (kept in sync with the light bar in the GUI)
        chassis_entries = [(c, logo_rgb) for c in m["logo_codes"]]
    if m["power_mapped"]:
        chassis_entries += [(c, effective_rgb(st["power"], st["power_brightness"], br)) for c in m["power_codes"]]

    kb = _open(dry_run)
    try:
        nk = _send_entries(kb, key_entries)
        _send_entries(kb, chassis_entries)
        controller.disable_lock_leds()
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    ptxt = ("power button #%s" % st["power"]) if m["power_mapped"] else "power button follows the light bar"
    return "%d keys, logo #%s, light bar #%s, %s (brightness %d %%)" % (
        nk, st["logo"], st["lightbar"], ptxt, br
    )


def test_chassis_codes(lit_codes: Iterable[int], off_codes: Iterable[int],
                       color: str = "00ff00", dry_run: bool = False) -> int:
    """For the LED mapper: light lit_codes in color and turn off off_codes without touching the keyboard."""
    rgb = hex_to_rgb(color)
    entries: List[Tuple[int, Tuple[int, int, int]]] = []
    lit_set = {int(c) for c in lit_codes}
    for c in off_codes:
        ci = int(c)
        if ci not in lit_set:
            entries.append((ci, (0, 0, 0)))
    for c in lit_codes:
        entries.append((int(c), rgb))
    kb = _open(dry_run)
    try:
        return _send_entries(kb, entries)
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
