"""Backend för MSI RGB-styrning (v2: per-tangent, separat logotyp/ljusramp, enhetligt tillstånd).

Bygger på de verktyg som finns på datorn och följer med i AppImage:n under vendor/:
  * msi-perkeyrgb  (SteelSeries KLC USB 1038:1122, HID feature/output reports)
  * msi-lightbar-linux (0x0e-matrisprotokoll, region-wipe-säker batchning, profiler)

All styrning använder riktade 0x0e-matrispaket med batch-storlekar som aldrig
kolliderar med firmware-region-id (0x0b, 0x18, 0x24, 0x2a). Det gör att:
  1. Ändring av logotyp eller ljusramp ALDRIG skriver över tangentbordet.
  2. Ändring av enskilda tangenter bara skickar de tangenter som ändrats.
  3. Alla fysiska tangenter + logotyp + ljusramp lagras i ett enda enhetligt tillstånd.
"""
from __future__ import annotations

import glob
import json
import os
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


USB_ID_TEXT = "%04x:%04x" % tuple(device.USB_ID)

PROFILE_LABELS = {
    "night": "Natt",
    "amber": "Bärnsten",
    "glow": "Glöd (med ljusramp)",
    "red": "Röd",
    "xmas": "Jul",
    "matrix": "Matrix",
    "ocean": "Hav",
    "lava": "Lava",
    "synthwave": "Synthwave",
    "grape": "Druva",
    "rainbow": "Regnbåge",
    "off": "Av",
}

VENDOR_PRESET_LABELS = {
    "default": "Standard (msi-perkeyrgb)",
    "aqua": "Aqua (msi-perkeyrgb)",
    "chakra": "Chakra (msi-perkeyrgb)",
    "disco": "Disco (msi-perkeyrgb)",
    "drain": "Drain (msi-perkeyrgb)",
    "freeway": "Freeway (msi-perkeyrgb)",
    "rainbow-split": "Regnbåge delad (msi-perkeyrgb)",
    "roulette": "Roulette (msi-perkeyrgb)",
}


def vendor_presets() -> List[str]:
    """Returnera tillgängliga inbyggda förval från msi-perkeyrgb för vald modell."""
    from msi_perkeyrgb.msi_keyboard import MSI_Keyboard
    presets = MSI_Keyboard.get_model_presets(device.MODEL)
    ordered = [k for k in VENDOR_PRESET_LABELS if k in presets]
    for k in sorted(presets):
        if k not in ordered:
            ordered.append(k)
    return ordered

PHYSICAL_CODES: List[int] = keyboard_layout.all_physical_codes()


class RGBError(Exception):
    """Fel med ett användarvänligt svenskt meddelande."""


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
        raise RGBError("Ogiltig färgkod: %s (ange RRGGBB, t.ex. ff8800)" % h)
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
    """Farg skalad med bade tangentens egen ljusstyrka och den globala ljusstyrkan."""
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
    """Konvertera en msi-lightbar-profil till (per-tangent-karta, bar_hex)."""
    if name not in profiles.PROFILES:
        raise RGBError("Okänd profil: %s" % name)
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
    """Se till att tillståndet alltid har komplett enhetlig struktur."""
    st = dict(raw) if isinstance(raw, dict) else {}
    # Migrering från v1-format (settings.json / gamla favoriter)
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
    return st


def load_state() -> Dict:
    data = _read_json("state.json", None)
    if data is None:
        # Fallback till v1 settings.json om den finns
        old = _read_json("settings.json", None)
        if isinstance(old, dict) and old:
            return normalize_state(old)
        # Annars läs msi-lightbar config.json enbart som startfärg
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
            n["name"] = str(item.get("name", "Namnlös"))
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
    """Alla icke-tangentbordskoder i KLC-matrisen (bar + logo + BAR_EXTRA_CODES)."""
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
    """Mappa logotyp, ljusramp och stromknapp mot KLC-chassikoder.

    * power_codes (om mappade) tillhor alltid stromknappen och tas bort fran logotyp/ljusramp.
    * Om logotyp eller ljusramp har mappats delas de upp som tidigare (den som inte
      mappats explicit far alla ovriga chassikoder).
    * Om varken logotyp eller ljusramp mappats delar de pa alla chassikoder utom stromknappens.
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
    """Tolka t.ex. '0x87, 88, 90-91' till en lista med int-koder (0..255)."""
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
            raise RGBError("Ogiltig hex-kod: '%s' (använd t.ex. 87, 88 eller 0x01)" % tok) from e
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
        return RGBError("Kunde inte ladda HID-biblioteket (libhidapi-hidraw). "
                        "Installera paketet hidapi.")
    if isinstance(exc, HIDNotFoundError):
        return RGBError("Hittade inte RGB-kontrollern (USB %s). Är tangentbordet anslutet?" % USB_ID_TEXT)
    if isinstance(exc, HIDOpenError):
        if nodes and not any(os.access(n, os.W_OK) for n in nodes):
            return RGBError("Åtkomst nekad till %s. Behörighet saknas – kontrollera udev-regeln "
                            "för %s." % (", ".join(nodes), USB_ID_TEXT))
        return RGBError("Kunde inte öppna RGB-kontrollern (%s)." % USB_ID_TEXT)
    if isinstance(exc, HIDSendError):
        return RGBError("RGB-kontrollern svarade med fel när kommandot skickades.")
    if isinstance(exc, PermissionError):
        return RGBError("Åtkomst nekad: %s" % exc)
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
    """Skicka (kod, (r, g, b))-par i säkra 0x0e-paket som undviker region-wipe-tal."""
    avoid = device.region_count_codes()
    # Behåll sista färgen per kod om en kod råkar förekomma två gånger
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
    """Skicka farg till ENBART de angivna fysiska tangentkoderna (ror inte logotyp/ljusramp).

    key_brightness: valfri karta kod -> 0..100 (tangentens egen ljusstyrka).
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
        return "inga tangenter valda"
    kb = _open(dry_run)
    try:
        n = _send_entries(kb, entries)
        controller.disable_lock_leds()
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    return "%d tangenter uppdaterade (global ljusstyrka %d %%)" % (n, int(brightness))


def apply_logo(color: str, brightness: int = 100, dry_run: bool = False) -> str:
    """Skicka färg till ENBART logotypens koder (rör ALDRIG tangentbordet)."""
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
        return "logotyp #%02x%02x%02x (%d LED-koder, ljusstyrka %d %%)" % (rgb + (n, int(brightness)))
    return "logotyp + ljusramp #%02x%02x%02x (omappad, ljusstyrka %d %%)" % (rgb + (int(brightness),))


def apply_lightbar(color: str, brightness: int = 100, dry_run: bool = False) -> str:
    """Skicka färg till ENBART ljusrampens koder (rör ALDRIG tangentbordet)."""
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
        return "ljusramp #%02x%02x%02x (%d LED-koder, ljusstyrka %d %%)" % (rgb + (n, int(brightness)))
    return "ljusramp + logotyp #%02x%02x%02x (omappad, ljusstyrka %d %%)" % (rgb + (int(brightness),))


def apply_power(color: str, brightness: int = 100, power_brightness: int = 100, dry_run: bool = False) -> str:
    """Skicka färg till strömknappen (⏻).

    Om strömknappen har egna mappade LED-koder skickas bara till dem.
    Annars styrs ljusramp/logotyp-koderna direkt utan felmeddelande.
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
        return "strömknapp #%02x%02x%02x (%d LED-koder, ljusstyrka %d %% × %d %%)" % (
            rgb + (n, int(power_brightness), int(brightness)))
    if m["separated"]:
        return "ljusramp / ⏻ #%02x%02x%02x (%d LED-koder, ljusstyrka %d %% × %d %%)" % (
            rgb + (n, int(power_brightness), int(brightness)))
    return "logotyp / ljusramp (⏻) #%02x%02x%02x (%d LED-koder, ljusstyrka %d %% × %d %%)" % (
        rgb + (n, int(power_brightness), int(brightness)))


def apply_vendor_preset(preset_name: str, dry_run: bool = False) -> str:
    """Skicka ett inbyggt SteelSeries-förval från msi-perkeyrgb (t.ex. aqua, disco, roulette)."""
    from msi_perkeyrgb.msi_keyboard import MSI_Keyboard
    from msi_perkeyrgb.msiprotocol import make_refresh_packet
    presets = MSI_Keyboard.get_model_presets(device.MODEL)
    if preset_name not in presets:
        raise RGBError("Okänt msi-perkeyrgb-förval: %s" % preset_name)
    reports = presets[preset_name]
    kb = _open(dry_run)
    try:
        for hex_pkt in reports:
            kb.send_feature_report(bytearray.fromhex(hex_pkt))
        kb.send_output_report(bytearray(make_refresh_packet()))
    except Exception as e:  # noqa: BLE001
        raise _translate(e) from e
    finally:
        _close(kb)
    label = VENDOR_PRESET_LABELS.get(preset_name, preset_name)
    return "förval '%s' (%d paket)" % (label, len(reports))


def apply_all(state: Dict, dry_run: bool = False) -> str:
    """Skicka hela det enhetliga tillståndet (alla tangenter + logotyp + ljusramp)."""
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
        # Omappat läge: använd logotypfärgen (som hålls synkad med ljusramp i GUI:t)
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
    ptxt = ("strömknapp #%s" % st["power"]) if m["power_mapped"] else "strömknapp följer ljusrampen"
    return "%d tangenter, logotyp #%s, ljusramp #%s, %s (ljusstyrka %d %%)" % (
        nk, st["logo"], st["lightbar"], ptxt, br
    )


def test_chassis_codes(lit_codes: Iterable[int], off_codes: Iterable[int],
                       color: str = "00ff00", dry_run: bool = False) -> int:
    """För LED-mapparen: tänd lit_codes i color och släck off_codes utan att röra tangentbordet."""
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
