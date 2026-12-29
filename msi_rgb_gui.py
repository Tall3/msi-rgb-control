"""MSI RGB Control v2.14 - English GUI (PySide6) with per-key, logo, light bar & profiles."""
from __future__ import annotations

import os
import sys
from typing import Dict, List, Optional, Set, Tuple

from PySide6.QtCore import Qt, QTimer, QSize, Signal, QPoint
from PySide6.QtGui import QColor, QMouseEvent, QFontMetrics, QGuiApplication, QTextLayout, QTextOption
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QSlider, QCheckBox, QLineEdit, QListWidget,
    QListWidgetItem, QColorDialog, QInputDialog, QFrame, QStatusBar, QScrollArea,
    QTabWidget, QDialog, QRadioButton, QButtonGroup, QSizePolicy, QComboBox,
)

import backend
import keyboard_layout
import keymap_labels
import preset_preview
from version import APP_VERSION

SWATCHES = [
    ("Red", "ff0000"), ("Orange", "ff6600"), ("Amber", "ffaa00"), ("Yellow", "ffff00"),
    ("Lime", "88ff00"), ("Green", "00ff00"), ("Teal", "00ffaa"), ("Cyan", "00ffff"),
    ("Light blue", "00aaff"), ("Blue", "0000ff"), ("Purple", "8a2be2"), ("Magenta", "ff00ff"),
    ("Pink", "ff1493"), ("Warm white", "ff9944"), ("White", "ffffff"), ("Off", "000000"),
]

PROFILE_ORDER = [
    "night", "amber", "glow", "red", "xmas", "matrix",
    "ocean", "lava", "synthwave", "grape", "rainbow",
]

STYLE = """
QMainWindow, QWidget#root, QDialog { background: #15171c; }
QWidget { color: #e6e8ee; font-size: 13px; }
QFrame#card { background: #1d2027; border: 1px solid #2a2e38; border-radius: 12px; }
QFrame#banner { background: #232632; border: 1px solid #3a4054; border-radius: 10px; }
QLabel#title { font-size: 21px; font-weight: 700; color: #ffffff; }
QLabel#subtitle { color: #8b91a1; font-size: 12px; }
QLabel#section { font-size: 11px; font-weight: 700; color: #9aa1b2; letter-spacing: 1px; }
QLabel#hint { color: #8b91a1; font-size: 12px; }
QLabel#versionBadge {
    background: #232632; color: #c5cad6; border: 1px solid #3a4054;
    border-radius: 10px; padding: 3px 9px; font-size: 12px; font-weight: 600;
}
QTabWidget::pane { border: none; margin-top: 6px; }
QTabBar::tab {
    background: #1d2027; color: #9aa1b2; border: 1px solid #2a2e38;
    border-radius: 8px; padding: 8px 16px; margin-right: 6px; font-weight: 600;
}
QTabBar::tab:selected { background: #3d6df2; color: #ffffff; border-color: #5a84ff; }
QTabBar::tab:hover:!selected { background: #272b35; color: #e6e8ee; }
QPushButton { background: #272b35; border: 1px solid #343947; border-radius: 8px; padding: 6px 11px; }
QPushButton:hover { background: #303543; }
QPushButton:pressed { background: #3a4050; }
QPushButton:checked { background: #3d6df2; border-color: #5a84ff; color: white; font-weight: 600; }
QPushButton#primary { background: #3d6df2; border-color: #3d6df2; color: white; font-weight: 700; padding: 7px 15px; }
QPushButton#primary:hover { background: #527df5; }
QPushButton#danger { background: #3a2328; border-color: #5a3038; color: #ffb3bd; }
QPushButton#danger:hover { background: #4a2a31; }
QPushButton#chip { padding: 4px 10px; font-size: 12px; border-radius: 6px; }
QPushButton#swatch { border-radius: 6px; border: 2px solid #343947; padding: 0; }
QPushButton#swatch:hover { border-color: #ffffff; }
QLineEdit { background: #12141a; border: 1px solid #343947; border-radius: 8px; padding: 5px 8px; selection-background-color: #3d6df2; }
QLineEdit:focus { border-color: #5a84ff; }
QComboBox { background: #12141a; border: 1px solid #343947; border-radius: 8px; padding: 5px 10px; min-width: 210px; }
QComboBox:hover { border-color: #5a84ff; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #1d2027; color: #e6e8ee; border: 1px solid #343947; selection-background-color: #3d6df2; }
QSlider::groove:horizontal { height: 6px; background: #2c303b; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #3d6df2; border-radius: 3px; }
QSlider::handle:horizontal { background: #ffffff; width: 16px; margin: -5px 0; border-radius: 8px; }
QCheckBox { spacing: 7px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #4a5060; background: #12141a; }
QCheckBox::indicator:checked { background: #3d6df2; border-color: #5a84ff; }
QListWidget { background: #12141a; border: 1px solid #2a2e38; border-radius: 8px; padding: 4px; }
QListWidget::item { padding: 8px; border-radius: 6px; }
QListWidget::item:selected { background: #2d3f73; }
QStatusBar { background: #101216; color: #b8bdca; border-top: 1px solid #2a2e38; }
QStatusBar QLabel { color: #b8bdca; }
QToolTip { background: #272b35; color: #e6e8ee; border: 1px solid #343947; }
"""


def card(pad: Tuple[int, int, int, int] = (14, 12, 14, 12)) -> Tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(*pad)
    lay.setSpacing(9)
    return f, lay


def section(text: str) -> QLabel:
    l = QLabel(text.upper())
    l.setObjectName("section")
    return l


class KeyReadoutLabel(QLabel):
    """Fixed three-line key readout. Longer text is elided; the tooltip keeps the full string."""

    LINES = 3

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self._full_text = ""
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.set_readout(text)

    def full_text(self) -> str:
        return self._full_text

    def reserved_height(self) -> int:
        self.ensurePolished()
        metrics = QFontMetrics(self.font())
        margins = self.contentsMargins()
        return metrics.lineSpacing() * self.LINES + margins.top() + margins.bottom() + self.margin() * 2

    def set_readout(self, text: str):
        self._full_text = text or ""
        self.setToolTip(self._full_text)
        self._lock_height()
        fitted = self._fitted_text()
        if self.text() != fitted:
            super().setText(fitted)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._lock_height()
        fitted = self._fitted_text()
        if self.text() != fitted:
            super().setText(fitted)

    def showEvent(self, ev):
        super().showEvent(ev)
        self._lock_height()
        fitted = self._fitted_text()
        if self.text() != fitted:
            super().setText(fitted)

    def _lock_height(self):
        height = self.reserved_height()
        if self.minimumHeight() != height or self.maximumHeight() != height:
            self.setFixedHeight(height)

    def _wrap_width(self) -> int:
        return max(0, self.contentsRect().width())

    def _wrapped_spans(self, text: str, width: int) -> List[Tuple[int, int]]:
        layout = QTextLayout(text, self.font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        spans: List[Tuple[int, int]] = []
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(float(width))
            spans.append((line.textStart(), line.textLength()))
        layout.endLayout()
        return spans

    def _fitted_text(self) -> str:
        text = self._full_text
        width = self._wrap_width()
        if not text or width < 16:
            return text
        spans = self._wrapped_spans(text, width)
        if len(spans) <= self.LINES:
            return text
        third_start = spans[self.LINES - 1][0]
        prefix = text[:third_start]
        metrics = QFontMetrics(self.font())
        tail = metrics.elidedText(text[third_start:].replace("\n", " "), Qt.ElideRight, width)
        return prefix + tail


def _contrast_text(r: int, g: int, b: int) -> str:
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return "#101216" if lum > 155 else "#f4f6fb"


# ================================================== Interactive Keyboard
class KeyTile(QLabel):
    """A single clickable/draggable key in the keyboard map."""

    def __init__(self, spec: Dict, parent=None):
        super().__init__(spec["label"], parent)
        self.spec = spec
        self.label_text = spec["label"]
        self.default_label = spec["label"]
        self.codes = list(spec["codes"])
        self.rgb_capable = bool(spec["codes"])
        self.hex_color = "000000"
        self.key_brightness = 100
        self.preview_rgb: Optional[Tuple[int, int, int]] = None
        self.selected = False
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(False)
        self.setMouseTracking(True)
        if self.rgb_capable:
            self.setCursor(Qt.PointingHandCursor)
        self.is_power = bool(spec.get("power"))
        self.refresh_style(100)

    def enterEvent(self, ev):
        super().enterEvent(ev)
        parent = self.parent()
        if isinstance(parent, KeyboardWidget):
            parent.set_hover_tile(self)

    def leaveEvent(self, ev):
        super().leaveEvent(ev)
        parent = self.parent()
        if isinstance(parent, KeyboardWidget):
            parent.clear_hover_tile(self)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if hasattr(self, "brightness_cache"):
            self.refresh_style(self.brightness_cache)

    def set_legend(self, label: str):
        self.label_text = label
        self.setText(label)
        if hasattr(self, "brightness_cache"):
            self.refresh_style(self.brightness_cache)

    def refresh_style(self, brightness: int):
        self.brightness_cache = brightness
        if not self.rgb_capable:
            self.setStyleSheet(
                "QLabel { background: #1a1d24; color: #5d6475; border: 1px dashed #353b4a; "
                "border-radius: 6px; font-size: 15px; }"
            )
            return
        if self.preview_rgb is not None:
            r, g, b = backend.scale(self.preview_rgb, brightness)
            src_hex = "%02x%02x%02x" % self.preview_rgb
        else:
            r, g, b = backend.effective_rgb(self.hex_color, self.key_brightness, brightness)
            src_hex = self.hex_color
        if src_hex == "000000":
            bg = "#14161c"
            fg = "#777e90"
        elif r == 0 and g == 0 and b == 0:
            # Dimmed to 0%: show the color very dark so the key is still recognizable
            r0, g0, b0 = backend.hex_to_rgb(src_hex)
            bg = "#%02x%02x%02x" % (r0 // 8, g0 // 8, b0 // 8)
            fg = "#8b91a1"
        else:
            # Lift slightly so dimmed keys still show their color clearly
            lift = 0.22
            f = max(r, g, b) / 255.0
            k = lift + (1.0 - lift) * (f ** 0.6) / max(f, 1e-6) if f > 0 else 1.0
            rr, gg, bb = (min(255, int(round(c * k))) for c in (r, g, b))
            bg = "#%02x%02x%02x" % (rr, gg, bb)
            fg = _contrast_text(rr, gg, bb)
        border = "2px solid #ffffff" if self.selected else "1px solid #353b4a"
        font_sz = 11
        avail_w = max(8, self.contentsRect().width() - 4)
        avail_h = max(8, self.contentsRect().height() - 2)
        lines = self.label_text.split("\n") or [""]
        while font_sz > 6:
            f = self.font()
            f.setPixelSize(font_sz)
            f.setBold(True)
            fm = QFontMetrics(f)
            fits_width = all(fm.horizontalAdvance(line) <= avail_w for line in lines)
            fits_height = fm.lineSpacing() * len(lines) <= avail_h
            if fits_width and fits_height:
                break
            font_sz -= 1
        self.setStyleSheet(
            "QLabel { background: %s; color: %s; border: %s; border-radius: 6px; "
            "font-size: %dpx; font-weight: 700; }" % (bg, fg, border, font_sz)
        )


class KeyboardWidget(QWidget):
    """Keyboard map with click, Ctrl-click, drag, and hover. Tall keys (+, Enter) span two rows."""

    selectionChanged = Signal(set)
    keysPainted = Signal(list)
    keyHovered = Signal(object)

    PAD = 4
    GAPX = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tiles: List[KeyTile] = []
        self.code_to_tile: Dict[int, KeyTile] = {}
        self.selected_codes: Set[int] = set()
        self.paint_mode = False
        self.active_color = "ff0000"
        self.active_brightness = 100
        self.brightness = 100
        self._dragging = False
        self._drag_painted: Set[int] = set()
        self._hover_tile: Optional[KeyTile] = None
        self.setMouseTracking(True)
        self.setMinimumHeight(280)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        for spec in keyboard_layout.KEYS:
            tile = KeyTile(spec, self)
            self.tiles.append(tile)
            for c in spec["codes"]:
                self.code_to_tile[c] = tile

    def sizeHint(self):
        return QSize(1000, 300)

    def _unit(self) -> Tuple[float, float]:
        w = (self.width() - 2 * self.PAD) / keyboard_layout.TOTAL_W
        h = (self.height() - 2 * self.PAD) / keyboard_layout.TOTAL_H
        return w, h

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        uw, uh = self._unit()
        g = self.GAPX
        for tile in self.tiles:
            sp = tile.spec
            x = self.PAD + sp["x"] * uw
            y = self.PAD + sp["y"] * uh
            w = sp["w"] * uw
            h = sp["h"] * uh
            tile.setGeometry(int(round(x + g / 2)), int(round(y + g / 2)),
                             max(4, int(round(w - g))), max(4, int(round(h - g))))

    def load_state(self, keys: Dict[str, str], key_brightness: Dict[str, int], brightness: int,
                   power: Optional[Tuple[str, int, bool, str]] = None):
        """power = (color, brightness, mapped, light bar color)"""
        self.brightness = brightness
        for tile in self.tiles:
            if not tile.codes:
                continue
            tile.preview_rgb = None
            if getattr(tile, "is_power", False):
                if power is None:
                    continue
                pcol, pbr, mapped, barcol, separated = power
                tile.hex_color = pcol if mapped else barcol
                tile.key_brightness = int(pbr)
                tile.power_mapped = mapped
                tile.chassis_separated = separated
                tile.refresh_style(brightness)
                continue
            c0 = str(tile.codes[0])
            tile.hex_color = keys.get(c0, "000000")
            try:
                tile.key_brightness = int(key_brightness.get(c0, 100))
            except (TypeError, ValueError):
                tile.key_brightness = 100
            tile.refresh_style(brightness)

    def apply_preview_colors(self, colors: Dict[int, Tuple[int, int, int]], brightness: int):
        """Paint firmware-preset preview colours without changing saved key hex values."""
        self.brightness = brightness
        for tile in self.tiles:
            if not tile.codes:
                continue
            rgb = None
            for c in tile.codes:
                if c in colors:
                    rgb = colors[c]
                    break
            if getattr(tile, "is_power", False):
                tile.preview_rgb = None
                tile.refresh_style(brightness)
                continue
            tile.preview_rgb = rgb
            tile.refresh_style(brightness)

    def clear_preview(self):
        for tile in self.tiles:
            if tile.preview_rgb is None:
                continue
            tile.preview_rgb = None
            tile.refresh_style(self.brightness)

    def preview_snapshot(self) -> Tuple[Tuple[int, int, int], ...]:
        out = []
        for tile in self.tiles:
            if tile.preview_rgb is not None:
                out.append(tile.preview_rgb)
            elif tile.rgb_capable:
                out.append(backend.hex_to_rgb(tile.hex_color))
        return tuple(out)

    def set_brightness(self, brightness: int):
        self.brightness = brightness
        for tile in self.tiles:
            tile.refresh_style(brightness)

    def set_selection(self, codes: Set[int]):
        self.selected_codes = set(codes)
        for tile in self.tiles:
            tile.selected = bool(tile.codes) and any(c in self.selected_codes for c in tile.codes)
            tile.refresh_style(self.brightness)
        self.selectionChanged.emit(set(self.selected_codes))

    def _tile_at(self, pos: QPoint) -> Optional[KeyTile]:
        w = self.childAt(pos)
        if isinstance(w, KeyTile) and w.rgb_capable:
            return w
        return None

    def _paint_tile(self, tile: KeyTile):
        tile.hex_color = self.active_color
        tile.key_brightness = self.active_brightness
        tile.refresh_style(self.brightness)
        for c in tile.codes:
            self._drag_painted.add(c)

    def mousePressEvent(self, ev: QMouseEvent):
        if ev.button() != Qt.LeftButton:
            return
        tile = self._tile_at(ev.position().toPoint())
        if tile is None:
            return
        self._dragging = True
        self._drag_painted = set()

        if self.paint_mode:
            self._paint_tile(tile)
            self.keysPainted.emit(list(tile.codes))
            return

        mods = ev.modifiers()
        if mods & Qt.ControlModifier:
            new_sel = set(self.selected_codes)
            if any(c in new_sel for c in tile.codes):
                new_sel.difference_update(tile.codes)
            else:
                new_sel.update(tile.codes)
            self.set_selection(new_sel)
        elif mods & Qt.ShiftModifier:
            new_sel = set(self.selected_codes)
            new_sel.update(tile.codes)
            self.set_selection(new_sel)
        else:
            self.set_selection(set(tile.codes))

    def set_hover_tile(self, tile: Optional[KeyTile]):
        if tile is self._hover_tile:
            return
        self._hover_tile = tile
        self.keyHovered.emit(tile)

    def clear_hover_tile(self, tile: KeyTile):
        if self._hover_tile is tile:
            self.set_hover_tile(None)

    def hover_tile(self) -> Optional[KeyTile]:
        return self._hover_tile

    def tile_for_codes(self, codes: Set[int]) -> Optional[KeyTile]:
        for tile in self.tiles:
            if tile.codes and any(c in codes for c in tile.codes):
                return tile
        return None

    def mouseMoveEvent(self, ev: QMouseEvent):
        hover = self._tile_at(ev.position().toPoint())
        if hover is not None:
            self.set_hover_tile(hover)
        if not self._dragging or not (ev.buttons() & Qt.LeftButton):
            return
        tile = hover
        if tile is None:
            return
        if self.paint_mode:
            if not all(c in self._drag_painted for c in tile.codes):
                self._paint_tile(tile)
                self.keysPainted.emit(list(tile.codes))
        else:
            if not all(c in self.selected_codes for c in tile.codes):
                new_sel = set(self.selected_codes)
                new_sel.update(tile.codes)
                self.set_selection(new_sel)

    def mouseReleaseEvent(self, ev: QMouseEvent):
        self._dragging = False
        self._drag_painted = set()


# ============================================ Built-in LED Mapper Dialog
class LedMapperDialog(QDialog):
    """Guided binary search (~7 clicks) + manual hex entry to separate logo & light bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Map logo, light bar, and power button")
        self.resize(560, 460)
        self.setModal(True)

        self.all_codes = backend.all_chassis_codes()
        m = backend.load_led_map()
        self.logo_codes: List[int] = list(m["logo_codes"])
        self.bar_codes: List[int] = list(m["lightbar_codes"])
        self.power_codes: List[int] = list(m["power_codes"])

        self._candidates: List[int] = []
        self._half_a: List[int] = []
        self._half_b: List[int] = []
        self._searching = False

        self._build()
        self._refresh_summary()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        intro = QLabel(
            "On this SteelSeries KLC controller (%s), the logo, light bar, and "
            "power button sit among %d shared LED codes in the same matrix. Quick search finds the right code(s) "
            "in about 7 clicks without touching the keyboard." % (backend.USB_ID_TEXT, len(self.all_codes))
        )
        intro.setWordWrap(True)
        intro.setObjectName("hint")
        lay.addWidget(intro)

        # --- Quick search
        c, cl = card()
        cl.addWidget(section("Quick search (binary search)"))
        trow = QHBoxLayout()
        trow.addWidget(QLabel("I want to find:"))
        self.rb_logo = QRadioButton("Logo")
        self.rb_logo.setChecked(True)
        self.rb_bar = QRadioButton("Light bar")
        self.rb_power = QRadioButton("Power button")
        grp = QButtonGroup(self)
        grp.addButton(self.rb_logo)
        grp.addButton(self.rb_bar)
        grp.addButton(self.rb_power)
        trow.addWidget(self.rb_logo)
        trow.addWidget(self.rb_bar)
        trow.addWidget(self.rb_power)
        trow.addStretch()
        self.start_btn = QPushButton("Start search")
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.start_search)
        trow.addWidget(self.start_btn)
        cl.addLayout(trow)

        self.step_label = QLabel("Click 'Start search' to light half of the LED codes green.")
        self.step_label.setWordWrap(True)
        cl.addWidget(self.step_label)

        ans_row = QHBoxLayout()
        self.yes_btn = QPushButton("Yes, it is lit green")
        self.yes_btn.setObjectName("primary")
        self.yes_btn.setEnabled(False)
        self.yes_btn.clicked.connect(lambda: self.answer(True))
        self.no_btn = QPushButton("No, it is off")
        self.no_btn.setEnabled(False)
        self.no_btn.clicked.connect(lambda: self.answer(False))
        ans_row.addWidget(self.yes_btn)
        ans_row.addWidget(self.no_btn)
        ans_row.addStretch()
        cl.addLayout(ans_row)
        lay.addWidget(c)

        # --- Manual mapping
        c, cl = card()
        cl.addWidget(section("Saved LED codes (hex, e.g. 87, 88 or 01-03)"))
        g = QGridLayout()
        g.setSpacing(8)
        g.addWidget(QLabel("Logo:"), 0, 0)
        self.logo_edit = QLineEdit()
        self.logo_edit.setPlaceholderText("e.g. 01 or 87, 88")
        g.addWidget(self.logo_edit, 0, 1)
        b_test_logo = QPushButton("Test green")
        b_test_logo.clicked.connect(lambda: self.test_manual(self.logo_edit.text()))
        g.addWidget(b_test_logo, 0, 2)

        g.addWidget(QLabel("Light bar:"), 1, 0)
        self.bar_edit = QLineEdit()
        self.bar_edit.setPlaceholderText("leave empty = all remaining chassis LEDs")
        g.addWidget(self.bar_edit, 1, 1)
        b_test_bar = QPushButton("Test green")
        b_test_bar.clicked.connect(lambda: self.test_manual(self.bar_edit.text()))
        g.addWidget(b_test_bar, 1, 2)

        g.addWidget(QLabel("Power button:"), 2, 0)
        self.power_edit = QLineEdit()
        self.power_edit.setPlaceholderText("LED code for the power button in the top-right corner")
        g.addWidget(self.power_edit, 2, 1)
        b_test_power = QPushButton("Test green")
        b_test_power.clicked.connect(lambda: self.test_manual(self.power_edit.text()))
        g.addWidget(b_test_power, 2, 2)
        cl.addLayout(g)

        self.msg_label = QLabel("")
        self.msg_label.setObjectName("hint")
        self.msg_label.setWordWrap(True)
        cl.addWidget(self.msg_label)
        lay.addWidget(c)

        # --- Buttons
        brow = QHBoxLayout()
        reset_btn = QPushButton("Reset (clear mapping)")
        reset_btn.setObjectName("danger")
        reset_btn.clicked.connect(self.reset_map)
        brow.addWidget(reset_btn)
        brow.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Save and close")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self.save_and_close)
        brow.addWidget(cancel_btn)
        brow.addWidget(save_btn)
        lay.addLayout(brow)

    def _fmt(self, codes: List[int]) -> str:
        return ", ".join("%02x" % c for c in sorted(set(codes)))

    def _refresh_summary(self):
        self.logo_edit.setText(self._fmt(self.logo_codes))
        self.bar_edit.setText(self._fmt(self.bar_codes))
        self.power_edit.setText(self._fmt(self.power_codes))

    def _target_name(self) -> str:
        if self.rb_logo.isChecked():
            return "the logo"
        return "the power button" if self.rb_power.isChecked() else "the light bar"

    def start_search(self):
        already = set(self.logo_codes) | set(self.bar_codes) | set(self.power_codes)
        pool = [c for c in self.all_codes if c not in already]
        if not pool:
            pool = list(self.all_codes)
        self._candidates = pool
        self._searching = True
        self._present_split()

    def _present_split(self):
        if len(self._candidates) == 1:
            found = self._candidates[0]
            if self.rb_logo.isChecked():
                target = self.logo_codes
            elif self.rb_power.isChecked():
                target = self.power_codes
            else:
                target = self.bar_codes
            if found not in target:
                target.append(found)
            self._refresh_summary()
            self.yes_btn.setEnabled(False)
            self.no_btn.setEnabled(False)
            self._searching = False
            self.step_label.setText(
                "Found code 0x%02x for %s! If %s has more LEDs, click 'Start search' again."
                % (found, self._target_name(), self._target_name())
            )
            return

        mid = len(self._candidates) // 2
        self._half_a = self._candidates[:mid]
        self._half_b = self._candidates[mid:]
        try:
            backend.test_chassis_codes(self._half_a, self.all_codes, color="00ff00")
        except backend.RGBError as e:
            self.msg_label.setText("Error: %s" % e)
            return
        self.yes_btn.setEnabled(True)
        self.no_btn.setEnabled(True)
        self.step_label.setText(
            "Testing %d of %d remaining codes (0x%02x–0x%02x). Is %s lit green now?"
            % (len(self._half_a), len(self._candidates), self._half_a[0], self._half_a[-1], self._target_name())
        )

    def answer(self, lit: bool):
        if not self._searching:
            return
        self._candidates = self._half_a if lit else self._half_b
        self._present_split()

    def test_manual(self, text: str):
        try:
            codes = backend.parse_hex_code_list(text)
            if not codes:
                self.msg_label.setText("Enter at least one hex code to test.")
                return
            backend.test_chassis_codes(codes, self.all_codes, color="00ff00")
            self.msg_label.setText("Lit %d code(s) green: %s" % (len(codes), self._fmt(codes)))
        except backend.RGBError as e:
            self.msg_label.setText("Error: %s" % e)

    def reset_map(self):
        self.logo_codes = []
        self.bar_codes = []
        self.power_codes = []
        self._refresh_summary()
        self.msg_label.setText("Mapping cleared. Click 'Save and close' to apply.")

    def save_and_close(self):
        try:
            logo = backend.parse_hex_code_list(self.logo_edit.text())
            bar = backend.parse_hex_code_list(self.bar_edit.text())
            power = backend.parse_hex_code_list(self.power_edit.text())
        except backend.RGBError as e:
            self.msg_label.setText("Error: %s" % e)
            return
        backend.save_led_map(logo, bar, power)
        self.accept()


# =============================================== Reusable Zone Color Card
class ZoneColorCard(QFrame):
    """Compact color card for a separate zone (Logo or Light bar)."""

    colorApplied = Signal(str)

    def __init__(self, title: str, initial_hex: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.hex_color = initial_hex
        self.brightness = 100

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(9)

        head = QHBoxLayout()
        head.addWidget(section(title))
        head.addStretch()
        self.info_label = QLabel("")
        self.info_label.setObjectName("hint")
        head.addWidget(self.info_label)
        lay.addLayout(head)

        row = QHBoxLayout()
        self.preview = QFrame()
        self.preview.setFixedSize(56, 36)
        row.addWidget(self.preview)

        pick = QPushButton("Pick color…")
        pick.clicked.connect(self._pick)
        row.addWidget(pick)

        row.addWidget(QLabel("Hex:"))
        self.hex_edit = QLineEdit()
        self.hex_edit.setMaxLength(7)
        self.hex_edit.setFixedWidth(84)
        self.hex_edit.returnPressed.connect(self._hex_entered)
        self.hex_edit.editingFinished.connect(self._hex_entered)
        row.addWidget(self.hex_edit)
        row.addStretch()

        off_btn = QPushButton("Turn off")
        off_btn.setObjectName("danger")
        off_btn.clicked.connect(lambda: self._set_and_emit("000000"))
        row.addWidget(off_btn)

        apply_btn = QPushButton("Apply")
        apply_btn.setObjectName("primary")
        apply_btn.clicked.connect(lambda: self.colorApplied.emit(self.hex_color))
        row.addWidget(apply_btn)
        lay.addLayout(row)

        grid = QHBoxLayout()
        grid.setSpacing(5)
        for name, hx in SWATCHES:
            b = QPushButton()
            b.setObjectName("swatch")
            b.setFixedSize(QSize(26, 22))
            b.setToolTip("%s (#%s)" % (name, hx))
            border = "#555b6b" if hx == "000000" else "#343947"
            b.setStyleSheet(
                "QPushButton#swatch { background: #%s; border: 2px solid %s; border-radius: 5px; }"
                "QPushButton#swatch:hover { border-color: #ffffff; }" % (hx, border)
            )
            b.clicked.connect(lambda _=False, h=hx: self._set_and_emit(h))
            grid.addWidget(b)
        grid.addStretch()
        lay.addLayout(grid)

        self.refresh(self.hex_color, 100)

    def refresh(self, hx: str, brightness: int):
        self.hex_color = hx
        self.brightness = brightness
        r, g, b = backend.scale(backend.hex_to_rgb(hx), brightness)
        self.preview.setStyleSheet(
            "background: #%02x%02x%02x; border: 2px solid #3a4050; border-radius: 8px;" % (r, g, b)
        )
        if not self.hex_edit.hasFocus():
            self.hex_edit.setText("#" + hx)

    def _set_and_emit(self, hx: str):
        self.refresh(hx, self.brightness)
        self.colorApplied.emit(hx)

    def _pick(self):
        dlg = QColorDialog(QColor("#" + self.hex_color), self)
        dlg.setWindowTitle("Pick color")
        dlg.setOption(QColorDialog.DontUseNativeDialog, True)
        if dlg.exec():
            self._set_and_emit(dlg.currentColor().name().lstrip("#"))

    def _hex_entered(self):
        txt = self.hex_edit.text().strip()
        if not txt or txt.lstrip("#").lower() == self.hex_color:
            return
        try:
            hx = backend.norm_hex(txt)
        except backend.RGBError:
            self.hex_edit.setText("#" + self.hex_color)
            return
        self._set_and_emit(hx)


class ControllerDialog(QDialog):
    """Pick a detected HID controller or type a custom USB ID."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Controller")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        warn = QLabel(
            "The default controller is 1038:1122. A different USB ID may use a different "
            "protocol or LED map. Only KLC-compatible controllers will work. After changing "
            "the ID, update the udev rule to the same idVendor and idProduct."
        )
        warn.setWordWrap(True)
        warn.setObjectName("hint")
        lay.addWidget(warn)

        source = backend.usb_id_source()
        active = QLabel("Active controller: %s (%s)" % (backend.USB_ID_TEXT, source))
        lay.addWidget(active)

        self.show_all = QCheckBox("Show all hidraw devices")
        self.show_all.toggled.connect(self._reload_devices)
        lay.addWidget(self.show_all)

        self.device_list = QListWidget()
        self.device_list.itemClicked.connect(self._pick_device)
        lay.addWidget(self.device_list, 1)

        row = QHBoxLayout()
        row.addWidget(QLabel("USB ID:"))
        self.id_edit = QLineEdit(backend.USB_ID_TEXT)
        self.id_edit.setPlaceholderText("1038:1122")
        self.id_edit.setMaxLength(9)
        row.addWidget(self.id_edit, 1)
        lay.addLayout(row)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save and reconnect")
        save.setObjectName("primary")
        save.clicked.connect(self._accept_if_valid)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        lay.addLayout(buttons)
        self._reload_devices()

    def selected_usb_id(self) -> str:
        return self.id_edit.text().strip().lower()

    def _reload_devices(self):
        self.device_list.clear()
        devices = backend.list_hidraw_devices()
        if not self.show_all.isChecked():
            devices = [item for item in devices if item["steelseries"]]
        if not devices:
            self.device_list.addItem("No matching HID devices detected")
            return
        for item in devices:
            label = "%s  %s  %s" % (item["usb_id"], item["name"], item["node"])
            row = QListWidgetItem(label)
            row.setData(Qt.UserRole, item["usb_id"])
            self.device_list.addItem(row)

    def _pick_device(self, item: QListWidgetItem):
        usb_id = item.data(Qt.UserRole)
        if usb_id:
            self.id_edit.setText(str(usb_id))

    def _accept_if_valid(self):
        try:
            backend.parse_usb_id(self.selected_usb_id())
        except backend.RGBError as e:
            self.id_edit.setFocus()
            self.id_edit.selectAll()
            parent = self.parent()
            if isinstance(parent, MainWindow):
                parent.set_status(str(e), error=True)
            return
        self.accept()


# ============================================================ Main Window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.active_vendor_preset: Optional[str] = None
        self._preview_time = 0.0
        self.setWindowTitle("MSI RGB Control v%s" % APP_VERSION)
        self.setMinimumSize(900, 560)

        self.state = backend.load_state()
        self.favorites = backend.load_favorites()
        self.active_key_color = self._guess_initial_brush()
        self.active_key_brightness = 100
        self._bright_key_debounce = None
        self._pending_keys: Dict[int, str] = {}
        self._preview_timer = QTimer(self)
        self._preview_timer.setInterval(45)
        self._preview_timer.timeout.connect(self._on_preview_tick)

        self._key_debounce = QTimer(self)
        self._key_debounce.setSingleShot(True)
        self._key_debounce.setInterval(120)
        self._key_debounce.timeout.connect(self._flush_pending_keys)

        self._key_bright_debounce = QTimer(self)
        self._key_bright_debounce.setSingleShot(True)
        self._key_bright_debounce.setInterval(150)
        self._key_bright_debounce.timeout.connect(self._send_selected_brightness)

        self._bright_debounce = QTimer(self)
        self._bright_debounce.setSingleShot(True)
        self._bright_debounce.setInterval(180)
        self._bright_debounce.timeout.connect(self.apply_full_state)

        self._build()
        self._apply_keyboard_layout()
        self._sync_ui()
        self._restore_saved_preset_preview()
        self._show_device_status()

    def _layout_choice_changed(self, _index: int = 0):
        if not hasattr(self, "layout_combo"):
            return
        choice = self.layout_combo.currentData() or "auto"
        self.state["keyboard_layout"] = choice
        self._apply_keyboard_layout()
        self._persist()
        self._refresh_key_readout()

    def _apply_keyboard_layout(self):
        choice = self.state.get("keyboard_layout") or "auto"
        resolved = keymap_labels.resolve_layout(choice)
        if hasattr(self, "layout_combo"):
            self.layout_combo.blockSignals(True)
            index = self.layout_combo.findData(choice)
            self.layout_combo.setCurrentIndex(index if index >= 0 else 0)
            self.layout_combo.blockSignals(False)
        if hasattr(self, "layout_status"):
            if choice == "auto":
                self.layout_status.setText("Detected: %s" % keymap_labels.choice_label(resolved))
            else:
                self.layout_status.setText("")
        if not hasattr(self, "kb_widget"):
            return
        for tile in self.kb_widget.tiles:
            tile.set_legend(keymap_labels.label_for_codes(resolved, tile.codes, tile.default_label))

    def _guess_initial_brush(self) -> str:
        vals = list(self.state["keys"].values())
        for v in vals:
            if v != "000000":
                return v
        return "00aaff"

    # ------------------------------------------------------------ UI build
    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(18, 14, 18, 10)
        outer.setSpacing(10)

        # --- Header
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        t = QLabel("MSI RGB Control")
        t.setObjectName("title")
        self.subtitle_label = QLabel("Keyboard · Controller %s" % backend.USB_ID_TEXT)
        self.subtitle_label.setObjectName("subtitle")
        titles.addWidget(t)
        titles.addWidget(self.subtitle_label)
        head.addLayout(titles)
        head.addStretch()
        self.device_badge = QLabel("")
        self.device_badge.setObjectName("hint")
        head.addWidget(self.device_badge, alignment=Qt.AlignRight | Qt.AlignVCenter)
        self.controller_btn = QPushButton("Controller…")
        self.controller_btn.setToolTip("Choose the USB controller ID")
        self.controller_btn.clicked.connect(self.open_controller_dialog)
        head.addSpacing(8)
        head.addWidget(self.controller_btn, alignment=Qt.AlignRight | Qt.AlignVCenter)
        self.version_badge = QLabel("v%s" % APP_VERSION)
        self.version_badge.setObjectName("versionBadge")
        self.version_badge.setToolTip("MSI RGB Control %s" % APP_VERSION)
        head.addSpacing(10)
        head.addWidget(self.version_badge, alignment=Qt.AlignRight | Qt.AlignVCenter)
        outer.addLayout(head)

        # --- Global control row (brightness + live + all off)
        gbar, gl = card((12, 8, 12, 8))
        grow = QHBoxLayout()
        grow.setSpacing(12)
        grow.addWidget(QLabel("Brightness:"))
        self.bright_slider = QSlider(Qt.Horizontal)
        self.bright_slider.setRange(0, 100)
        self.bright_slider.setValue(self.state["brightness"])
        self.bright_slider.valueChanged.connect(self.brightness_changed)
        grow.addWidget(self.bright_slider, 1)
        self.bright_label = QLabel("%d %%" % self.state["brightness"])
        self.bright_label.setFixedWidth(46)
        self.bright_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        grow.addWidget(self.bright_label)

        self.live_check = QCheckBox("Apply immediately")
        self.live_check.setChecked(self.state["live"])
        self.live_check.toggled.connect(self._live_toggled)
        grow.addWidget(self.live_check)

        apply_all_btn = QPushButton("Send all")
        apply_all_btn.setObjectName("primary")
        apply_all_btn.setToolTip("Send all key colors, the logo, and the light bar to the computer")
        apply_all_btn.clicked.connect(self.apply_full_state)
        grow.addWidget(apply_all_btn)

        all_off_btn = QPushButton("All off")
        all_off_btn.setObjectName("danger")
        all_off_btn.clicked.connect(self.all_off)
        grow.addWidget(all_off_btn)
        gl.addLayout(grow)
        outer.addWidget(gbar)

        # --- Tabs
        self.tabs = QTabWidget()
        self.tabs.addTab(self._scrollable(self._build_perkey_tab()), "Per Key")
        self.tabs.addTab(self._scrollable(self._build_chassis_profiles_tab()), "Logo, Light Bar && Profiles")
        self.tabs.addTab(self._scrollable(self._build_favorites_tab()), "Favorites")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        outer.addWidget(self.tabs, 1)

        self.setCentralWidget(root)
        self._apply_startup_size()
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status_label = QLabel("Ready")
        self.status.addWidget(self.status_label, 1)

    @staticmethod
    def _scrollable(page: QWidget) -> QScrollArea:
        """If the window is smaller than the content, scroll bars appear instead of overlap."""
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setStyleSheet("QScrollArea { background: #15171c; border: none; }")
        sc.viewport().setStyleSheet("background: #15171c;")
        page.setStyleSheet("background: #15171c;")
        page.setAutoFillBackground(False)
        sc.setWidget(page)
        sc.viewport().setAutoFillBackground(False)
        return sc

    def _apply_startup_size(self):
        """Start large enough for all content (at least 1120x860), but within the screen area."""
        self.ensurePolished()
        # Tab contents live in scroll areas, so measure each page's own size
        # and add room for the header, global row, tab bar, and status bar.
        need_w, need_h = 0, 0
        for i in range(self.tabs.count()):
            page = self.tabs.widget(i).widget()
            page.ensurePolished()
            sh, mh = page.sizeHint(), page.minimumSizeHint()
            need_w = max(need_w, sh.width(), mh.width())
            need_h = max(need_h, sh.height(), mh.height())
        w = max(1120, need_w + 48)
        h = max(875, need_h + 240)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            ag = screen.availableGeometry()
            w = min(w, max(640, ag.width() - 24))
            h = min(h, max(480, ag.height() - 48))
        self.resize(w, h)

    def _build_perkey_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)

        # Keyboard map
        c, cl = card((12, 10, 12, 12))
        top = QHBoxLayout()
        top.addWidget(section("Interactive keyboard"))
        top.addStretch()
        self.preview_label = QLabel("")
        self.preview_label.setObjectName("hint")
        top.addWidget(self.preview_label)
        self.sel_label = QLabel("0 keys selected")
        self.sel_label.setObjectName("hint")
        top.addWidget(self.sel_label)
        cl.addLayout(top)

        layout_row = QHBoxLayout()
        layout_row.setSpacing(8)
        layout_row.addWidget(QLabel("Keyboard layout:"))
        self.layout_combo = QComboBox()
        for layout_id, label, _xkb, _variant in keymap_labels.LAYOUT_CHOICES:
            self.layout_combo.addItem(label, layout_id)
        self.layout_combo.currentIndexChanged.connect(self._layout_choice_changed)
        layout_row.addWidget(self.layout_combo)
        self.layout_status = QLabel("")
        self.layout_status.setObjectName("hint")
        layout_row.addWidget(self.layout_status, 1)
        cl.addLayout(layout_row)

        self.kb_widget = KeyboardWidget()
        self.kb_widget.selectionChanged.connect(self._on_selection_changed)
        self.kb_widget.keysPainted.connect(self._on_keys_painted)
        self.kb_widget.keyHovered.connect(self._on_key_hovered)
        cl.addWidget(self.kb_widget)

        self.key_info_label = KeyReadoutLabel("Hover or select a key to see what it is set to do.")
        self.key_info_label.setObjectName("hint")
        cl.addWidget(self.key_info_label)

        # Quick-select groups
        g_row = QHBoxLayout()
        g_row.setSpacing(6)
        g_row.addWidget(QLabel("Select:"))
        groups = [
            ("All", "all"), ("WASD", "wasd"), ("Arrows", "arrows"),
            ("F-row", "f_row"), ("Number row", "num_row"), ("Letters", "letters"),
            ("Modifiers", "mods"), ("Numpad", "numpad"),
        ]
        for label, key in groups:
            b = QPushButton(label)
            b.setObjectName("chip")
            b.clicked.connect(lambda _=False, k=key: self.select_group(k))
            g_row.addWidget(b)
        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("chip")
        clear_btn.clicked.connect(lambda: self.kb_widget.set_selection(set()))
        g_row.addWidget(clear_btn)
        g_row.addStretch()
        cl.addLayout(g_row)

        # Built-in color profiles for all keys (msi-lightbar + msi-perkeyrgb)
        prow = QHBoxLayout()
        prow.setSpacing(8)
        prow.addWidget(QLabel("Preset profile (all keys):"))
        self.preset_combo = QComboBox()
        for name in PROFILE_ORDER:
            self.preset_combo.addItem(backend.PROFILE_LABELS.get(name, name), ("profile", name))
        for vp in backend.vendor_presets():
            self.preset_combo.addItem(backend.VENDOR_PRESET_LABELS.get(vp, vp), ("vendor", vp))
        prow.addWidget(self.preset_combo)
        b_apply_preset = QPushButton("Apply to all keys")
        b_apply_preset.setObjectName("primary")
        b_apply_preset.clicked.connect(self.apply_selected_preset_to_keys)
        prow.addWidget(b_apply_preset)
        prow.addStretch()
        cl.addLayout(prow)
        lay.addWidget(c)

        # Color picker for keys
        c, cl = card((14, 10, 14, 12))
        crow = QHBoxLayout()
        crow.setSpacing(10)
        self.key_preview = QFrame()
        self.key_preview.setFixedSize(56, 36)
        crow.addWidget(self.key_preview)

        pick = QPushButton("Pick color…")
        pick.clicked.connect(self.pick_key_color)
        crow.addWidget(pick)

        crow.addWidget(QLabel("Hex:"))
        self.key_hex = QLineEdit()
        self.key_hex.setMaxLength(7)
        self.key_hex.setFixedWidth(86)
        self.key_hex.returnPressed.connect(self._key_hex_entered)
        self.key_hex.editingFinished.connect(self._key_hex_entered)
        crow.addWidget(self.key_hex)

        self.paint_check = QCheckBox("Paint mode (click/drag to paint immediately)")
        self.paint_check.toggled.connect(self._toggle_paint_mode)
        crow.addWidget(self.paint_check)
        crow.addStretch()

        b_sel = QPushButton("Color selected")
        b_sel.setObjectName("primary")
        b_sel.clicked.connect(self.paint_selected)
        crow.addWidget(b_sel)

        b_off = QPushButton("Turn selected off")
        b_off.setObjectName("danger")
        b_off.clicked.connect(self.turn_off_selected)
        crow.addWidget(b_off)

        b_all = QPushButton("Color all")
        b_all.clicked.connect(self.paint_all_keys)
        crow.addWidget(b_all)
        cl.addLayout(crow)

        srow = QHBoxLayout()
        srow.setSpacing(6)
        for name, hx in SWATCHES:
            b = QPushButton()
            b.setObjectName("swatch")
            b.setFixedSize(QSize(32, 24))
            b.setToolTip("%s (#%s)" % (name, hx))
            border = "#555b6b" if hx == "000000" else "#343947"
            b.setStyleSheet(
                "QPushButton#swatch { background: #%s; border: 2px solid %s; border-radius: 6px; }"
                "QPushButton#swatch:hover { border-color: #ffffff; }" % (hx, border)
            )
            b.clicked.connect(lambda _=False, h=hx: self.choose_key_swatch(h))
            srow.addWidget(b)
        srow.addStretch()
        cl.addLayout(srow)

        brow = QHBoxLayout()
        brow.setSpacing(10)
        brow.addWidget(QLabel("Brightness (selected keys):"))
        self.key_bright_slider = QSlider(Qt.Horizontal)
        self.key_bright_slider.setRange(0, 100)
        self.key_bright_slider.setValue(100)
        self.key_bright_slider.valueChanged.connect(self.key_brightness_changed)
        self.key_bright_slider.sliderReleased.connect(self.key_brightness_released)
        brow.addWidget(self.key_bright_slider, 1)
        self.key_bright_label = QLabel("100 %")
        self.key_bright_label.setFixedWidth(48)
        self.key_bright_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        brow.addWidget(self.key_bright_label)
        self.key_bright_apply = QPushButton("Apply")
        self.key_bright_apply.clicked.connect(self.apply_selected_brightness)
        brow.addWidget(self.key_bright_apply)
        cl.addLayout(brow)

        hint = QLabel(
            "Tip: Click or drag across keys to select them (Ctrl+click for more), "
            "or turn on Paint mode to paint immediately with the selected color and brightness. Changes here do not affect the logo or light bar."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        cl.addWidget(hint)
        lay.addWidget(c)
        lay.addStretch()
        return w

    def _build_chassis_profiles_tab(self) -> QWidget:
        w = QWidget()
        cols = QHBoxLayout(w)
        cols.setContentsMargins(0, 4, 0, 0)
        cols.setSpacing(12)

        left = QVBoxLayout()
        left.setSpacing(10)

        self.logo_card = ZoneColorCard("Logo (back of the lid)", self.state["logo"])
        self.logo_card.colorApplied.connect(self.on_logo_applied)
        left.addWidget(self.logo_card)

        self.bar_card = ZoneColorCard("Light bar (front edge)", self.state["lightbar"])
        self.bar_card.colorApplied.connect(self.on_lightbar_applied)
        left.addWidget(self.bar_card)

        # Mapping banner
        banner = QFrame()
        banner.setObjectName("banner")
        bl = QHBoxLayout(banner)
        bl.setContentsMargins(14, 10, 14, 10)
        bl.setSpacing(10)
        self.map_label = QLabel("")
        self.map_label.setWordWrap(True)
        self.map_label.setObjectName("hint")
        bl.addWidget(self.map_label, 1)
        map_btn = QPushButton("Map logo / light bar / power button…")
        map_btn.clicked.connect(self.open_led_mapper)
        bl.addWidget(map_btn)
        left.addWidget(banner)
        left.addStretch()
        cols.addLayout(left, 3)

        # Profiles
        right = QVBoxLayout()
        c, cl = card()
        cl.addWidget(section("Built-in profiles (msi-lightbar)"))
        pg = QGridLayout()
        pg.setSpacing(8)
        self.profile_buttons: Dict[str, QPushButton] = {}
        for i, name in enumerate(PROFILE_ORDER):
            b = QPushButton(backend.PROFILE_LABELS.get(name, name))
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=name: self.apply_profile(n))
            self.profile_buttons[name] = b
            pg.addWidget(b, i // 2, i % 2)
        cl.addLayout(pg)
        cl.addWidget(section("Built-in presets (msi-perkeyrgb)"))
        vg = QGridLayout()
        vg.setSpacing(6)
        for i, vp in enumerate(backend.vendor_presets()):
            short = backend.VENDOR_PRESET_LABELS.get(vp, vp).replace(" (msi-perkeyrgb)", "")
            b = QPushButton(short)
            b.setObjectName("chip")
            b.setToolTip("Sends the SteelSeries hardware preset '%s' via msi-perkeyrgb" % vp)
            b.clicked.connect(lambda _=False, n=vp: self.apply_vendor_preset(n))
            vg.addWidget(b, i // 2, i % 2)
        cl.addLayout(vg)

        hint = QLabel(
            "msi-lightbar profiles fill every key in the shared state. "
            "msi-perkeyrgb presets send the keyboard's built-in SteelSeries modes straight to the controller."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        cl.addWidget(hint)
        cl.addStretch()
        right.addWidget(c, 1)
        cols.addLayout(right, 2)
        return w

    def _build_favorites_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 4, 0, 0)
        c, cl = card()
        cl.addWidget(section("Saved favorites (including per-key, logo, light bar, and brightness)"))
        self.fav_list = QListWidget()
        self.fav_list.itemDoubleClicked.connect(lambda _i: self.load_favorite())
        cl.addWidget(self.fav_list, 1)

        frow = QHBoxLayout()
        b_save = QPushButton("Save current layout…")
        b_save.setObjectName("primary")
        b_save.clicked.connect(self.save_favorite)
        frow.addWidget(b_save)
        b_load = QPushButton("Load")
        b_load.clicked.connect(self.load_favorite)
        frow.addWidget(b_load)
        b_del = QPushButton("Delete")
        b_del.setObjectName("danger")
        b_del.clicked.connect(self.delete_favorite)
        frow.addWidget(b_del)
        frow.addStretch()
        cl.addLayout(frow)

        hint = QLabel("Saved in ~/.config/msi-rgb-control/favorites.json")
        hint.setObjectName("hint")
        cl.addWidget(hint)
        lay.addWidget(c, 1)
        return w

    # ------------------------------------------------------------ sync UI
    def set_status(self, text: str, error: bool = False):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s;" % ("#ff8a96" if error else "#b8bdca"))

    def open_controller_dialog(self):
        dlg = ControllerDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        chosen = dlg.selected_usb_id()
        try:
            backend.parse_usb_id(chosen)
        except backend.RGBError as e:
            self.set_status(str(e), error=True)
            return
        self.state["usb_id"] = chosen
        backend.apply_usb_id(chosen, "config")
        self._persist()
        self.subtitle_label.setText("Keyboard · Controller %s" % backend.USB_ID_TEXT)
        self._show_device_status()
        self.set_status("Controller set to %s. Reconnected." % backend.USB_ID_TEXT)

    def _show_device_status(self):
        st = backend.device_status()
        if st["ok"]:
            self.device_badge.setText("● Controller %s ready (%s)" % (st["usb_id"], ", ".join(st["writable"])))
            self.device_badge.setStyleSheet("color: #6fdc8c;")
            self.set_status("Ready. Select keys, a color, or a profile.")
        elif st["nodes"]:
            self.device_badge.setText("● No write permission for %s" % ", ".join(st["nodes"]))
            self.device_badge.setStyleSheet("color: #ffb454;")
            self.set_status("Missing permission for the RGB controller (%s)." % ", ".join(st["nodes"]), error=True)
        else:
            self.device_badge.setText("● RGB controller %s not found" % st["usb_id"])
            self.device_badge.setStyleSheet("color: #ff8a96;")
            self.set_status("RGB controller (USB %s) not found." % st["usb_id"], error=True)

    def _sync_ui(self):
        br = self.state["brightness"]
        self.bright_label.setText("%d %%" % br)
        self.kb_widget.active_color = self.active_key_color
        self.kb_widget.active_brightness = self.active_key_brightness
        pm = backend.chassis_mapping()
        self.kb_widget.load_state(self.state["keys"], self.state["key_brightness"], br,
                                  (self.state["power"], self.state["power_brightness"],
                                   pm["power_mapped"], self.state["lightbar"], pm["separated"]))
        self._refresh_key_brush()
        self.logo_card.refresh(self.state["logo"], br)
        self.bar_card.refresh(self.state["lightbar"], br)
        self._refresh_mapping_banner()
        active_p = self.state.get("active_profile")
        for name, b in self.profile_buttons.items():
            b.setChecked(active_p == name)
        self._refresh_favorites()
        if self.active_vendor_preset:
            self._paint_preset_preview()
        self._refresh_key_readout()

    def _tile_label(self, tile: "KeyTile") -> str:
        if getattr(tile, "is_power", False):
            return "⏻"
        plain = tile.label_text.replace("\n", " ").strip()
        return plain or "Space"

    def _effective_percent(self, key_brightness: int, global_brightness: int) -> int:
        return int(round(max(0, min(100, key_brightness)) * max(0, min(100, global_brightness)) / 100.0))

    def describe_tile(self, tile: "KeyTile") -> str:
        """Human-readable current setting for one preview key."""
        br = int(self.state.get("brightness", 100))
        if getattr(tile, "is_power", False):
            m = backend.chassis_mapping()
            if m["power_mapped"]:
                codes = ", ".join("0x%02x" % c for c in m["power_codes"]) or "none"
                pbr = int(self.state.get("power_brightness", 100))
                color = self.state.get("power", tile.hex_color)
                if color == "000000" or pbr == 0 or br == 0:
                    return "⏻ — Mapped KLC %s · Off" % codes
                return (
                    "⏻ — Mapped KLC %s · #%s · Key brightness %d%% · Global %d%% (effective %d%%)"
                    % (codes, color, pbr, br, self._effective_percent(pbr, br))
                )
            linked = self.state.get("lightbar", tile.hex_color)
            if not m["separated"]:
                linked = self.state.get("logo", linked)
            return "⏻ — Linked to Logo / Light Bar (#%s)" % linked

        codes = [c for c in tile.codes if c >= 0]
        code_txt = "0x%02x" % codes[0] if codes else "?"
        name = self._tile_label(tile)
        if self.active_vendor_preset:
            label = preset_preview.preset_label(self.active_vendor_preset)
            if self._codes_overridden(codes):
                color = self.state["keys"].get(str(codes[0]), tile.hex_color)
                kbr = int(self.state["key_brightness"].get(str(codes[0]), tile.key_brightness))
                if color == "000000" or kbr == 0 or br == 0:
                    detail = 'Off · override on preset "%s"' % label
                else:
                    detail = (
                        'Static #%s · Key brightness %d%% · Global %d%% (effective %d%%) · override on preset "%s"'
                        % (color, kbr, br, self._effective_percent(kbr, br), label)
                    )
                return "%s (%s) — %s" % (name, code_txt, detail)
            live = tile.preview_rgb
            if live is None:
                live = backend.effective_rgb(tile.hex_color, tile.key_brightness, br)
            detail = preset_preview.describe_preset_key(
                self.active_vendor_preset, codes, self._preview_time, live
            )
            return "%s (%s) — follows preset · %s" % (name, code_txt, detail)

        color = tile.hex_color
        kbr = int(tile.key_brightness)
        if color == "000000" or kbr == 0 or br == 0:
            return "%s (%s) — Off" % (name, code_txt)
        return (
            "%s (%s) — Static #%s · Key brightness %d%% · Global %d%% (effective %d%%)"
            % (name, code_txt, color, kbr, br, self._effective_percent(kbr, br))
        )

    def _inspected_tile(self) -> Optional["KeyTile"]:
        hover = self.kb_widget.hover_tile()
        if hover is not None:
            return hover
        if self.kb_widget.selected_codes:
            return self.kb_widget.tile_for_codes(self.kb_widget.selected_codes)
        return None

    def _refresh_key_readout(self):
        if not hasattr(self, "kb_widget"):
            return
        for tile in self.kb_widget.tiles:
            if tile.rgb_capable and tile.toolTip():
                tile.setToolTip("")
        tile = self._inspected_tile()
        if hasattr(self, "key_info_label"):
            if tile is None:
                self.key_info_label.set_readout("Hover or select a key to see what it is set to do.")
            else:
                self.key_info_label.set_readout(self.describe_tile(tile))

    def _on_key_hovered(self, _tile):
        self._refresh_key_readout()

    def _refresh_key_brush(self):
        r, g, b = backend.scale(backend.hex_to_rgb(self.active_key_color), self.state["brightness"])
        self.key_preview.setStyleSheet(
            "background: #%02x%02x%02x; border: 2px solid #3a4050; border-radius: 8px;" % (r, g, b)
        )
        if not self.key_hex.hasFocus():
            self.key_hex.setText("#" + self.active_key_color)

    def _refresh_mapping_banner(self):
        m = backend.chassis_mapping()
        ptxt = (" Power button: separate (%d LED codes)." % len(m["power_codes"])) if m["power_mapped"] \
            else " Power button: follows the light bar until it is mapped."
        if m["separated"]:
            self.map_label.setText(
                "Separate control active: Logo (%d LED codes) and Light bar (%d LED codes) are fully independent."
                % (len(m["logo_codes"]), len(m["lightbar_codes"])) + ptxt
            )
            self.logo_card.info_label.setText("%d LED codes" % len(m["logo_codes"]))
            self.bar_card.info_label.setText("%d LED codes" % len(m["lightbar_codes"]))
        else:
            self.map_label.setText(
                "Logo and light bar currently share %d unmapped KLC codes (same as msi-lightbar). "
                "Run 'Map logo / light bar / power button…' (~7 clicks) to separate them permanently on this computer."
                % len(m["all_codes"]) + ptxt
            )
            self.logo_card.info_label.setText("shared (unmapped)")
            self.bar_card.info_label.setText("shared (unmapped)")

    def _refresh_favorites(self):
        self.fav_list.clear()
        for fav in self.favorites:
            unique_cols = sorted(set(fav["keys"].values()))
            if len(unique_cols) == 1:
                kb_desc = "keyboard #%s" % unique_cols[0]
            else:
                kb_desc = "per-key (%d colors)" % len(unique_cols)
            prof = fav.get("active_profile")
            if prof:
                kb_desc = "profile %s (%d colors)" % (backend.PROFILE_LABELS.get(prof, prof), len(unique_cols))
            txt = "%s   —   %s · logo #%s · light bar #%s · power button #%s · %d %%" % (
                fav.get("name", "Untitled"), kb_desc, fav["logo"], fav["lightbar"], fav.get("power", fav["lightbar"]), fav["brightness"]
            )
            self.fav_list.addItem(QListWidgetItem(txt))

    def _persist(self):
        try:
            backend.save_state(self.state)
        except OSError:
            pass

    def _run(self, fn, prefix: str) -> bool:
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = fn()
        except backend.RGBError as e:
            self.set_status("Error: %s" % e, error=True)
            return False
        except Exception as e:  # noqa: BLE001
            self.set_status("Unexpected error: %s: %s" % (type(e).__name__, e), error=True)
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.set_status("%s: %s" % (prefix, res))
        return True

    def _split_power(self, codes):
        codes = set(codes)
        return sorted(c for c in codes if c >= 0), keyboard_layout.POWER_ID in codes

    def _set_power_state(self, color: Optional[str] = None, brightness: Optional[int] = None):
        """Update ⏻ and keep logo/light bar in sync when ⏻ controls the chassis LEDs."""
        m = backend.chassis_mapping()
        if color is not None:
            self.state["power"] = color
            if not m["power_mapped"]:
                self.state["lightbar"] = color
                if not m["separated"]:
                    self.state["logo"] = color
        if brightness is not None:
            self.state["power_brightness"] = int(brightness)

    def _send_power(self):
        self._run(lambda: backend.apply_power(self.state["power"], self.state["brightness"],
                                              self.state["power_brightness"]), "Updated")

    # ------------------------------------------------------- per-key ops
    def _on_selection_changed(self, codes: Set[int]):
        # Count visible keys rather than raw codes
        count = sum(1 for t in self.kb_widget.tiles if t.selected)
        self.sel_label.setText("%d %s selected" % (count, "key" if count == 1 else "keys"))
        if codes:
            real = sorted(c for c in codes if c >= 0)
            if real:
                self._set_key_bright_slider(backend.key_brightness_of(self.state, real[0]))
            elif keyboard_layout.POWER_ID in codes:
                self._set_key_bright_slider(self.state["power_brightness"])
            if keyboard_layout.POWER_ID in codes:
                m = backend.chassis_mapping()
                if m["power_mapped"]:
                    self.set_status("Power button (⏻) selected – choose a color or brightness below.")
                elif m["separated"]:
                    self.set_status("Light bar / ⏻ selected – changes here control the light bar directly.")
                else:
                    self.set_status("Logo / light bar (⏻) selected – changes here control the logo and light bar directly.")
        self.key_bright_slider.setEnabled(bool(codes) or self.paint_check.isChecked())
        self._refresh_key_readout()

    def select_group(self, group: str):
        self.kb_widget.set_selection(keyboard_layout.codes_for_group(group))

    def _toggle_paint_mode(self, enabled: bool):
        self.kb_widget.paint_mode = enabled
        self.kb_widget.active_color = self.active_key_color
        self.kb_widget.active_brightness = self.active_key_brightness
        self.key_bright_slider.setEnabled(enabled or bool(self.kb_widget.selected_codes))

    def choose_key_swatch(self, hx: str):
        self.active_key_color = hx
        self.kb_widget.active_color = hx
        self._refresh_key_brush()
        if self.kb_widget.selected_codes and not self.paint_check.isChecked():
            self.paint_selected()

    def pick_key_color(self):
        dlg = QColorDialog(QColor("#" + self.active_key_color), self)
        dlg.setWindowTitle("Pick key color")
        dlg.setOption(QColorDialog.DontUseNativeDialog, True)
        if dlg.exec():
            self.choose_key_swatch(dlg.currentColor().name().lstrip("#"))

    def _key_hex_entered(self):
        txt = self.key_hex.text().strip()
        if not txt or txt.lstrip("#").lower() == self.active_key_color:
            return
        try:
            hx = backend.norm_hex(txt)
        except backend.RGBError as e:
            self.set_status(str(e), error=True)
            self.key_hex.setText("#" + self.active_key_color)
            return
        self.choose_key_swatch(hx)

    def _on_keys_painted(self, codes: List[int]):
        real, has_power = self._split_power(codes)
        if not self.active_vendor_preset:
            self._stop_hardware_preview(reload_keys=False)
        for c in real:
            self.state["keys"][str(c)] = self.active_key_color
            self.state["key_brightness"][str(c)] = self.active_key_brightness
            self._pending_keys[c] = self.active_key_color
        if has_power:
            self._set_power_state(self.active_key_color, self.active_key_brightness)
            self._power_pending = True
            self.logo_card.refresh(self.state["logo"], self.state["brightness"])
            self.bar_card.refresh(self.state["lightbar"], self.state["brightness"])
        self._mark_preset_overrides(real)
        self.state["active_profile"] = None
        self._persist()
        if self.active_vendor_preset:
            self._paint_preset_preview()
        else:
            self._refresh_key_readout()
        if self.live_check.isChecked():
            self._key_debounce.start()

    def _flush_pending_keys(self):
        if getattr(self, "_power_pending", False):
            self._power_pending = False
            self._send_power()
        if not self._pending_keys:
            return
        batch = dict(self._pending_keys)
        self._pending_keys.clear()
        self._run(lambda: backend.apply_keys(batch, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Updated")

    def paint_selected(self):
        if not self.kb_widget.selected_codes:
            self.set_status("Select at least one key first (or turn on Paint mode).", error=True)
            return
        if not self.active_vendor_preset:
            self._stop_hardware_preview()
        real, has_power = self._split_power(self.kb_widget.selected_codes)
        updates = {c: self.active_key_color for c in real}
        for c, hx in updates.items():
            self.state["keys"][str(c)] = hx
            self.state["key_brightness"][str(c)] = self.active_key_brightness
        if has_power:
            self._set_power_state(self.active_key_color, self.active_key_brightness)
        self._mark_preset_overrides(real)
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        if self.live_check.isChecked():
            if updates:
                self._run(lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Colored")
            if has_power:
                self._send_power()

    def turn_off_selected(self):
        if not self.kb_widget.selected_codes:
            self.set_status("Select at least one key first.", error=True)
            return
        if not self.active_vendor_preset:
            self._stop_hardware_preview()
        real, has_power = self._split_power(self.kb_widget.selected_codes)
        updates = {c: "000000" for c in real}
        for c in updates:
            self.state["keys"][str(c)] = "000000"
        if has_power:
            self._set_power_state(color="000000")
        self._power_off_pending = has_power
        self._mark_preset_overrides(real)
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        if self.live_check.isChecked():
            if updates:
                self._run(lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Turned off")
            if getattr(self, "_power_off_pending", False):
                self._send_power()
        self._power_off_pending = False

    def paint_all_keys(self):
        self._stop_hardware_preview()
        self.state["active_vendor_preset"] = None
        self.state["preset_overrides"] = []
        updates = {c: self.active_key_color for c in backend.PHYSICAL_CODES}
        for c, hx in updates.items():
            self.state["keys"][str(c)] = hx
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        if self.live_check.isChecked():
            self._run(lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Colored all keys")


    # ---------------------------------------------- per-key brightness
    def _reload_keyboard(self):
        pm = backend.chassis_mapping()
        self.kb_widget.load_state(self.state["keys"], self.state["key_brightness"], self.state["brightness"],
                                  (self.state["power"], self.state["power_brightness"],
                                   pm["power_mapped"], self.state["lightbar"], pm["separated"]))
        self._refresh_key_readout()

    def _set_key_bright_slider(self, v: int):
        self.key_bright_slider.blockSignals(True)
        self.key_bright_slider.setValue(int(v))
        self.key_bright_slider.blockSignals(False)
        self.key_bright_label.setText("%d %%" % int(v))

    def key_brightness_changed(self, v: int):
        v = int(v)
        self.key_bright_label.setText("%d %%" % v)
        self.active_key_brightness = v
        self.kb_widget.active_brightness = v
        if self.paint_check.isChecked() and not self.kb_widget.selected_codes:
            return
        codes, has_power = self._split_power(self.kb_widget.selected_codes)
        if has_power:
            self._set_power_state(brightness=v)
        if not codes and not has_power:
            return
        for c in codes:
            self.state["key_brightness"][str(c)] = v
        self.state["active_profile"] = None
        if self.active_vendor_preset:
            self._mark_preset_overrides(codes)
            self._reload_keyboard()
            self._paint_preset_preview()
        else:
            self._stop_hardware_preview(reload_keys=False)
            self._reload_keyboard()
        self._persist()
        if self.live_check.isChecked():
            self._key_bright_debounce.start()

    def key_brightness_released(self):
        if not self.live_check.isChecked() or not self.kb_widget.selected_codes:
            return
        self._key_bright_debounce.stop()
        self._send_selected_brightness()

    def _send_selected_brightness(self):
        codes, has_power = self._split_power(self.kb_widget.selected_codes)
        if has_power:
            self._send_power()
        if not codes:
            return
        updates = {c: self.state["keys"].get(str(c), "000000") for c in codes}
        self._run(lambda: backend.apply_keys(updates, self.state["brightness"],
                                             key_brightness=self.state["key_brightness"]),
                  "Changed brightness")

    def apply_selected_brightness(self):
        if not self.kb_widget.selected_codes:
            self.set_status("Select at least one key first.", error=True)
            return
        if not self.active_vendor_preset:
            self._stop_hardware_preview()
        v = self.key_bright_slider.value()
        real, has_power = self._split_power(self.kb_widget.selected_codes)
        if has_power:
            self._set_power_state(brightness=v)
        for c in real:
            self.state["key_brightness"][str(c)] = v
        self._mark_preset_overrides(real)
        self._persist()
        self._reload_keyboard()
        if self.active_vendor_preset:
            self._paint_preset_preview()
        self._send_selected_brightness()

    # ---------------------------------------------- logo / bar / profiles
    def on_logo_applied(self, hx: str):
        m = backend.chassis_mapping()
        self.state["logo"] = hx
        if not m["separated"]:
            self.state["lightbar"] = hx
            self.bar_card.refresh(hx, self.state["brightness"])
            if not m["power_mapped"]:
                self.state["power"] = hx
                self.state["power_brightness"] = 100
        self._persist()
        self._reload_keyboard()
        self._run(lambda: backend.apply_logo(hx, self.state["brightness"]), "Updated")

    def on_lightbar_applied(self, hx: str):
        m = backend.chassis_mapping()
        self.state["lightbar"] = hx
        if not m["power_mapped"]:
            self.state["power"] = hx
            self.state["power_brightness"] = 100
        if not m["separated"]:
            self.state["logo"] = hx
            self.logo_card.refresh(hx, self.state["brightness"])
        self._persist()
        self._reload_keyboard()
        self._run(lambda: backend.apply_lightbar(hx, self.state["brightness"]), "Updated")

    def open_led_mapper(self):
        dlg = LedMapperDialog(self)
        if dlg.exec():
            self._refresh_mapping_banner()
            self.apply_full_state()
        else:
            # Restore hardware to the current state after any test lighting
            self.apply_full_state()

    def apply_profile(self, name: str):
        self._stop_hardware_preview(reload_keys=False)
        keys, bar_hex = backend.profile_keys(name)
        self.state["keys"] = keys
        self.state["key_brightness"] = backend.default_key_brightness()
        self.state["power"] = bar_hex
        self.state["power_brightness"] = 100
        self.state["logo"] = bar_hex
        self.state["lightbar"] = bar_hex
        self.state["active_profile"] = name
        self._persist()
        self._sync_ui()
        self._run(lambda: backend.apply_all(self.state), "Applied profile '%s'" % backend.PROFILE_LABELS.get(name, name))

    def apply_selected_preset_to_keys(self):
        data = self.preset_combo.currentData()
        if not data:
            return
        kind, name = data
        if kind == "vendor":
            self.apply_vendor_preset(name)
            return
        # msi-lightbar profile on all keys (does not touch logo/light bar unless the user wants that)
        self._stop_hardware_preview(reload_keys=False)
        keys, _bar_hex = backend.profile_keys(name)
        self.state["keys"] = keys
        self.state["key_brightness"] = backend.default_key_brightness()
        self.state["active_profile"] = name
        self._persist()
        self._sync_ui()
        updates = {int(c): hx for c, hx in keys.items()}
        self._run(
            lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]),
            "Applied '%s' to all keys" % backend.PROFILE_LABELS.get(name, name),
        )

    def apply_vendor_preset(self, name: str):
        self.state["active_profile"] = None
        self.state["active_vendor_preset"] = name
        self.state["preset_overrides"] = []
        self._persist()
        self._sync_ui()
        ok = self._run(
            lambda: backend.apply_vendor_preset(
                name,
                overrides=self._override_color_map(),
                brightness=self.state["brightness"],
                key_brightness=self.state["key_brightness"],
            ),
            "Applied",
        )
        if ok:
            self._start_hardware_preview(name)

    # ------------------------------------------------------- global & favs
    def _live_toggled(self, checked: bool):
        self.state["live"] = checked
        self._persist()

    def brightness_changed(self, v: int):
        self.state["brightness"] = int(v)
        self.bright_label.setText("%d %%" % v)
        if self.active_vendor_preset:
            self._paint_preset_preview()
        else:
            self.kb_widget.set_brightness(v)
        self._refresh_key_brush()
        self._refresh_key_readout()
        self.logo_card.refresh(self.state["logo"], v)
        self.bar_card.refresh(self.state["lightbar"], v)
        self._persist()
        if self.live_check.isChecked():
            self._bright_debounce.start()

    def apply_full_state(self):
        self._bright_debounce.stop()
        self._key_debounce.stop()
        self._pending_keys.clear()
        if self.active_vendor_preset:
            self._resend_active_preset("Sent")
            return
        self._stop_hardware_preview()
        self._run(lambda: backend.apply_all(self.state), "Sent")

    def all_off(self):
        self._bright_debounce.stop()
        self._key_debounce.stop()
        self._pending_keys.clear()
        self._stop_hardware_preview(reload_keys=False)
        self.state["keys"] = backend.default_keys("000000")
        self.state["logo"] = "000000"
        self.state["lightbar"] = "000000"
        self.state["power"] = "000000"
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        self._run(lambda: backend.apply_all(self.state), "Turned everything off")

    def save_favorite(self):
        name, ok = QInputDialog.getText(self, "Save favorite", "Favorite name:")
        name = name.strip()
        if not ok or not name:
            return
        entry = backend.normalize_state(self.state)
        entry.pop("usb_id", None)
        entry["name"] = name
        self.favorites = [f for f in self.favorites if f.get("name") != name] + [entry]
        try:
            backend.save_favorites(self.favorites)
        except OSError as e:
            self.set_status("Could not save the favorite: %s" % e, error=True)
            return
        self._refresh_favorites()
        self.set_status("Saved favorite '%s'." % name)

    def _selected_fav(self) -> Optional[Dict]:
        row = self.fav_list.currentRow()
        if row < 0 or row >= len(self.favorites):
            self.set_status("Select a favorite in the list first.", error=True)
            return None
        return self.favorites[row]

    def load_favorite(self):
        fav = self._selected_fav()
        if fav is None:
            return
        self._preview_timer.stop()
        self.active_vendor_preset = None
        self.kb_widget.clear_preview()
        saved_usb = self.state.get("usb_id")
        self.state = backend.normalize_state(fav)
        if saved_usb:
            self.state["usb_id"] = saved_usb
        elif "usb_id" in self.state:
            self.state.pop("usb_id", None)
        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(self.state["brightness"])
        self.bright_slider.blockSignals(False)
        self._persist()
        self._sync_ui()
        preset = self.state.get("active_vendor_preset")
        if preset:
            self._start_hardware_preview(preset)
            self._resend_active_preset("Loaded favorite '%s'" % fav.get("name"))
        else:
            self._update_preview_status()
            self._run(lambda: backend.apply_all(self.state), "Loaded favorite '%s'" % fav.get("name"))

    def delete_favorite(self):
        fav = self._selected_fav()
        if fav is None:
            return
        self.favorites.remove(fav)
        backend.save_favorites(self.favorites)
        self._refresh_favorites()
        self.set_status("Deleted favorite '%s'." % fav.get("name"))

    def closeEvent(self, ev):
        self._preview_timer.stop()
        self._persist()
        super().closeEvent(ev)

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if getattr(self, "active_vendor_preset", None) and hasattr(self, "kb_widget") and not self.isMinimized():
            self._paint_preset_preview()

    # ------------------------------------------------ hardware preset preview
    def _preview_should_paint(self) -> bool:
        if not self.active_vendor_preset:
            return False
        if self.isMinimized():
            return False
        if hasattr(self, "tabs") and self.tabs.currentIndex() != 0:
            return False
        return True

    def _update_preview_status(self):
        if not hasattr(self, "preview_label"):
            return
        if self.active_vendor_preset:
            text = preset_preview.preview_status_text(self.active_vendor_preset)
            n = len(self._override_codes())
            if n:
                text += " · %d key override%s" % (n, "" if n == 1 else "s")
            self.preview_label.setText(text)
            self.preview_label.setStyleSheet("color: #8ec8ff;")
        else:
            self.preview_label.setText("")
            self.preview_label.setStyleSheet("")

    def _paint_preset_preview(self):
        if not self.active_vendor_preset:
            return
        colors = preset_preview.frame_for_preset(self.active_vendor_preset, self._preview_time)
        for code in self._override_codes():
            hx = self.state["keys"].get(str(code), "000000")
            kbr = self.state["key_brightness"].get(str(code), 100)
            colors[int(code)] = backend.scale(backend.hex_to_rgb(hx), kbr)
        self.kb_widget.apply_preview_colors(colors, self.state["brightness"])
        self._update_preview_status()
        self._refresh_key_readout()

    def _on_preview_tick(self):
        if not self.active_vendor_preset:
            self._preview_timer.stop()
            return
        self._preview_time += self._preview_timer.interval() / 1000.0
        if self._preview_should_paint():
            self._paint_preset_preview()

    def advance_preview(self, dt: float):
        """Advance the live preview clock (used by the headless self-test)."""
        if not self.active_vendor_preset:
            return
        self._preview_time += float(dt)
        self._paint_preset_preview()

    def _restore_saved_preset_preview(self):
        name = self.state.get("active_vendor_preset")
        if name:
            self._start_hardware_preview(name)

    def _override_codes(self) -> List[int]:
        if not self.active_vendor_preset:
            return []
        return [int(c) for c in (self.state.get("preset_overrides") or [])]

    def _codes_overridden(self, codes: List[int]) -> bool:
        overridden = set(self._override_codes())
        return any(int(c) in overridden for c in codes)

    def _override_color_map(self) -> Dict[int, str]:
        return {int(c): self.state["keys"].get(str(c), "000000") for c in self._override_codes()}

    def _mark_preset_overrides(self, codes: List[int]):
        if not self.active_vendor_preset or not codes:
            return
        overridden = set(self._override_codes())
        physical = set(backend.PHYSICAL_CODES)
        for code in codes:
            if int(code) in physical:
                overridden.add(int(code))
        self.state["active_vendor_preset"] = self.active_vendor_preset
        self.state["preset_overrides"] = sorted(overridden)

    def _resend_active_preset(self, prefix: str):
        name = self.active_vendor_preset
        if not name:
            return
        overrides = self._override_color_map()
        brightness = self.state["brightness"]
        key_brightness = dict(self.state["key_brightness"])
        logo = self.state["logo"]
        lightbar = self.state["lightbar"]
        power = self.state["power"]
        power_brightness = self.state["power_brightness"]

        def send():
            backend.apply_vendor_preset(
                name,
                overrides=overrides,
                brightness=brightness,
                key_brightness=key_brightness,
            )
            backend.apply_logo(logo, brightness)
            backend.apply_lightbar(lightbar, brightness)
            if backend.chassis_mapping()["power_mapped"]:
                backend.apply_power(power, brightness, power_brightness)
            return preset_preview.preview_status_text(name)

        self._run(send, prefix)

    def _start_hardware_preview(self, name: str):
        self.active_vendor_preset = name
        self.state["active_vendor_preset"] = name
        self.state.setdefault("preset_overrides", [])
        self._preview_time = 0.0
        self._update_preview_status()
        self._paint_preset_preview()
        if not self._preview_timer.isActive():
            self._preview_timer.start()
        if hasattr(self, "status_label"):
            self.set_status(preset_preview.preview_status_text(name))

    def _stop_hardware_preview(self, reload_keys: bool = True):
        was_active = bool(self.active_vendor_preset)
        self.active_vendor_preset = None
        self.state["active_vendor_preset"] = None
        self.state["preset_overrides"] = []
        self._preview_timer.stop()
        self._preview_time = 0.0
        self._update_preview_status()
        if was_active:
            self.kb_widget.clear_preview()
            if reload_keys:
                self._reload_keyboard()
        self._refresh_key_readout()

    def _on_tab_changed(self, index: int):
        if index == 0 and self.active_vendor_preset:
            self._paint_preset_preview()
            if not self._preview_timer.isActive():
                self._preview_timer.start()


def _cli_usb_id(argv: List[str]) -> Optional[str]:
    if "--usb-id" in argv:
        index = argv.index("--usb-id")
        if index + 1 >= len(argv) or argv[index + 1].startswith("-"):
            raise SystemExit("Error: --usb-id needs a value like 1038:1122")
        return argv[index + 1]
    for arg in argv:
        if arg.startswith("--usb-id="):
            return arg.split("=", 1)[1]
    return None


def _qt_argv(argv: List[str]) -> List[str]:
    skip = {"--self-test", "--dry-run", "--usb-id"}
    out = []
    skip_next = False
    for arg in argv:
        if skip_next:
            skip_next = False
            continue
        if arg == "--usb-id":
            skip_next = True
            continue
        if arg in skip or arg.startswith("--usb-id="):
            continue
        out.append(arg)
    return out


def _self_test_usb_id() -> None:
    """USB ID parsing, precedence, and old state files."""
    if backend.parse_usb_id("1038:1122") != (0x1038, 0x1122):
        raise SystemExit("default USB ID did not parse")
    if backend.parse_usb_id("1038:ABCD") != (0x1038, 0xABCD):
        raise SystemExit("hex USB ID did not parse")
    for bad in ("", "1038", "1038-1122", "10381122", "xyz:1122", "1038:112"):
        try:
            backend.parse_usb_id(bad)
        except backend.RGBError:
            continue
        raise SystemExit("invalid USB ID was accepted: %r" % bad)

    chosen, source = backend.resolve_usb_id()
    if (chosen, source) != ("1038:1122", "default"):
        raise SystemExit("missing USB ID sources must fall back to 1038:1122")
    chosen, source = backend.resolve_usb_id(saved="1038:1167")
    if (chosen, source) != ("1038:1167", "config"):
        raise SystemExit("saved USB ID was not used")
    chosen, source = backend.resolve_usb_id(env="1038:1161", saved="1038:1167")
    if (chosen, source) != ("1038:1161", "env"):
        raise SystemExit("environment USB ID did not override the saved setting")
    chosen, source = backend.resolve_usb_id(cli="1038:1122", env="1038:1161", saved="1038:1167")
    if (chosen, source) != ("1038:1122", "cli"):
        raise SystemExit("CLI USB ID did not take precedence")

    old = backend.normalize_state({"keys": {"26": "112233"}, "brightness": 70})
    if "usb_id" in old:
        raise SystemExit("old state files must load without a saved USB ID")
    kept = backend.normalize_state({"keys": {"26": "112233"}, "usb_id": "1038:1167"})
    if kept.get("usb_id") != "1038:1167":
        raise SystemExit("saved USB ID was dropped from state")
    print("  usb id: parsing, precedence, and old state files ok")


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(
            (
                "MSI RGB Control v%s - GUI for per-key RGB, logo, and light bar on MSI laptops.\n"
                "Usage: MSI-RGB-Control.AppImage [--help] [--version] [--self-test] [--dry-run] [--usb-id VVVV:PPPP]\n"
                "  --self-test   check that the interface and backend can load, then exit\n"
                "  --dry-run     show what would be sent without touching the hardware\n"
                "  --usb-id      controller USB ID, overriding MSI_RGB_USB_ID and the saved setting"
            )
            % APP_VERSION
        )
        return 0
    if "--version" in argv:
        print("MSI RGB Control %s" % APP_VERSION)
        return 0

    if "--dry-run" in argv:
        os.environ["MSI_LIGHTBAR_DRYRUN"] = "1"

    cli_usb_id = _cli_usb_id(argv)
    try:
        backend.configure_usb_id(cli_usb_id)
    except backend.RGBError as e:
        print("Error: %s" % e, file=sys.stderr)
        return 2

    app = QApplication(_qt_argv(argv))
    app.setApplicationName("MSI RGB Control")
    app.setDesktopFileName("msi-rgb-control")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    win = MainWindow()

    if "--self-test" in argv:
        win.ensurePolished()
        _self_test_usb_id()
        st = backend.device_status()
        r_keys = backend.apply_keys({0x1A: "00ff00", 0x04: "00ff00", 0x16: "00ff00", 0x07: "00ff00"}, 80, dry_run=True)
        r_logo = backend.apply_logo("00aaff", 100, dry_run=True)
        r_bar = backend.apply_lightbar("ff6600", 100, dry_run=True)
        r_pow = backend.apply_power("00aaff", 100, 60, dry_run=True)
        r_vp = backend.apply_vendor_preset("aqua", dry_run=True)
        r_mix = backend.apply_vendor_preset(
            "aqua", dry_run=True, overrides={0x1A: "ff0000"}, brightness=100,
            key_brightness={"26": 100},
        )
        r_all = backend.apply_all(win.state, dry_run=True)
        print(
            "self-test ok: Qt=%s, device=%s, writable=%s, keys=%d"
            % (app.platformName(), st["usb_id"], st["writable"], len(backend.PHYSICAL_CODES))
        )
        print("  dry-run per-key:", r_keys)
        print("  dry-run logo:", r_logo)
        print("  dry-run light bar:", r_bar)
        print("  dry-run ⏻/logo/light bar:", r_pow)
        print("  dry-run msi-perkeyrgb preset:", r_vp)
        print("  dry-run preset with key override:", r_mix)
        print("  dry-run all:", r_all)
        _self_test_live_preview(win)
        return 0

    win.show()
    return app.exec()


def _self_test_live_preview(win: "MainWindow") -> None:
    """Headless check: preset direction, decoded timing, and per-key overrides."""
    os.environ["MSI_LIGHTBAR_DRYRUN"] = "1"
    win._stop_hardware_preview(reload_keys=False)
    original_state = backend.normalize_state(win.state)
    original_live = win.live_check.isChecked()
    win.live_check.setChecked(False)
    saved_keys = dict(win.state["keys"])
    win.tabs.setCurrentIndex(0)

    old = backend.normalize_state({"keys": {"26": "112233"}, "brightness": 70})
    if old.get("active_vendor_preset") is not None or old.get("preset_overrides") != []:
        raise SystemExit("old state files must load without a saved hardware preset")

    for name in preset_preview.ANIMATED_PRESETS:
        win.apply_vendor_preset(name)
        if win.active_vendor_preset != name:
            raise SystemExit("preview did not start for preset %s" % name)
        if not win._preview_timer.isActive():
            raise SystemExit("preview timer is not running for preset %s" % name)
        before = win.kb_widget.preview_snapshot()
        win.advance_preview(0.35)
        after = win.kb_widget.preview_snapshot()
        if before == after:
            raise SystemExit("preview colours did not change for preset %s" % name)
        if win.state["keys"] != saved_keys:
            raise SystemExit("preview overwrote saved per-key colours for preset %s" % name)
        status = win.preview_label.text()
        if "live preview" not in status.lower():
            raise SystemExit("missing live preview status for preset %s: %r" % (name, status))
        period = preset_preview.preset_period_seconds(name)
        scene = preset_preview.decode_preset(name)
        animated = [effect for effect in scene.effects.values() if effect.animated]
        rate = preset_preview.PREVIEW_RATE.get(name, 1.0)
        expected = max(effect.total for effect in animated) * preset_preview.TIME_UNIT / rate if animated else 0.0
        if not animated or abs(period - expected) > 1e-9:
            raise SystemExit("preset %s period %.4fs does not match decoded tick totals" % (name, period))
        sample = next(
            code for code, binding in scene.keys.items()
            if binding.mode == 0 and scene.effects.get(binding.effect) and scene.effects[binding.effect].animated
        )
        slot_period = preset_preview.effect_period_seconds(scene.effects[scene.keys[sample].effect], name)
        loop_a = preset_preview.color_for_key(name, 0.4, [sample])
        loop_b = preset_preview.color_for_key(name, 0.4 + slot_period, [sample])
        if loop_a != loop_b:
            raise SystemExit(
                "preset %s key 0x%02x did not repeat after its decoded period %.2fs"
                % (name, sample, slot_period)
            )

        # Switching away and back to Tab 1 must keep the animation available.
        win.tabs.setCurrentIndex(1)
        win.tabs.setCurrentIndex(0)
        if win.active_vendor_preset != name:
            raise SystemExit("preview stopped after returning to Tab 1 for preset %s" % name)

    def _lum(rgb):
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

    win.apply_vendor_preset("default")
    scene = preset_preview.decode_preset("default")
    if not scene.effects[0].outward or scene.effects[0].origin_x < 1400 or scene.effects[0].origin_x > 2200:
        raise SystemExit("Default packet origin/direction is not a centre outward wave")
    win.advance_preview(0.40)
    near = win.kb_widget.code_to_tile[0x0E].preview_rgb
    far = win.kb_widget.code_to_tile[0x4E].preview_rgb
    if near is None or far is None or _lum(near) < _lum(far) + 40:
        raise SystemExit("Default wave did not start at the centre: near=%r far=%r" % (near, far))
    win.advance_preview(1.10)
    near = win.kb_widget.code_to_tile[0x0E].preview_rgb
    far = win.kb_widget.code_to_tile[0x4E].preview_rgb
    if near is None or far is None or _lum(far) < _lum(near) + 40:
        raise SystemExit("Default wave did not travel outward: near=%r far=%r" % (near, far))

    win.apply_profile("night")
    if win.active_vendor_preset or win._preview_timer.isActive():
        raise SystemExit("static profile did not stop the hardware preview")
    if any(tile.preview_rgb is not None for tile in win.kb_widget.tiles):
        raise SystemExit("static profile left preview colours on the keyboard map")

    win.apply_vendor_preset("aqua")
    win.active_key_color = "ff0000"
    win.active_key_brightness = 100
    win.kb_widget.set_selection({0x1A, 0x04})
    win.paint_selected()
    if win.active_vendor_preset != "aqua" or not win._preview_timer.isActive():
        raise SystemExit("painting keys stopped the Aqua preset preview")
    if set(win.state.get("preset_overrides") or []) != {0x1A, 0x04}:
        raise SystemExit("painted keys were not recorded as preset overrides: %r" % win.state.get("preset_overrides"))
    overridden = win.kb_widget.code_to_tile[0x1A].preview_rgb
    other_before = win.kb_widget.code_to_tile[0x16].preview_rgb
    win.advance_preview(0.40)
    if win.kb_widget.code_to_tile[0x1A].preview_rgb != overridden or overridden != (255, 0, 0):
        raise SystemExit("overridden Aqua key did not stay static: %r" % (win.kb_widget.code_to_tile[0x1A].preview_rgb,))
    if win.kb_widget.code_to_tile[0x16].preview_rgb == other_before:
        raise SystemExit("untouched Aqua key stopped animating after a per-key override")
    win.kb_widget.set_selection({0x1A})
    if "override on preset" not in win.key_info_label.full_text().lower():
        raise SystemExit("override inspector mismatch: %r" % win.key_info_label.full_text())
    win.kb_widget.set_selection({0x16})
    if "follows preset" not in win.key_info_label.full_text().lower():
        raise SystemExit("preset-following inspector mismatch: %r" % win.key_info_label.full_text())

    win.apply_vendor_preset("disco")
    if win.state.get("preset_overrides"):
        raise SystemExit("selecting a new preset did not clear old overrides")
    win.apply_full_state()
    if win.active_vendor_preset != "disco" or not win._preview_timer.isActive():
        raise SystemExit("Send all did not keep the active hardware preset")

    win.apply_vendor_preset("aqua")
    win.all_off()
    if win.active_vendor_preset or win._preview_timer.isActive():
        raise SystemExit("All off did not stop the hardware preview")

    win.apply_vendor_preset("roulette")
    fav = backend.normalize_state(original_state)
    fav["name"] = "self-test-fav"
    win.favorites = [fav]
    win._refresh_favorites()
    win.fav_list.setCurrentRow(0)
    win.load_favorite()
    if win.active_vendor_preset or win._preview_timer.isActive():
        raise SystemExit("Loading a favorite did not stop the hardware preview")

    win.state = original_state
    win.live_check.setChecked(original_live)
    win._persist()
    win._sync_ui()
    win._restore_saved_preset_preview()
    print("  live preview: outward Default wave, decoded timing, and Aqua key overrides ok")
    _self_test_key_readout(win)


def _self_test_key_readout(win: "MainWindow") -> None:
    """Headless check: decoded presets, static readout, power link, and generic branding."""
    import pathlib

    scenes = preset_preview.decode_all_presets()
    if set(scenes) != set(preset_preview.ANIMATED_PRESETS):
        raise SystemExit("failed to decode all 8 hardware presets")
    for name, scene in scenes.items():
        if not scene.keys:
            raise SystemExit("preset %s decoded no key bindings" % name)
        if not scene.effects:
            raise SystemExit("preset %s decoded no effect slots" % name)

    win.tabs.setCurrentIndex(0)
    win.state["keys"]["26"] = "00d4ff"
    win.state["key_brightness"]["26"] = 80
    win.state["brightness"] = 100
    win.state["lightbar"] = "ff6600"
    win.state["logo"] = "ff6600"
    win.state["power"] = "ff6600"
    win._sync_ui()
    win.kb_widget.set_selection({0x1A})
    info = win.key_info_label.full_text()
    if "W (0x1a)" not in info or "Static #00d4ff" not in info or "Key brightness 80%" not in info:
        raise SystemExit("static key inspector mismatch: %r" % info)
    w_tile = win.kb_widget.code_to_tile[0x1A]
    if w_tile.toolTip():
        raise SystemExit("per-key preview tooltip should be empty, got %r" % w_tile.toolTip())
    if win.key_info_label.toolTip() != info:
        raise SystemExit("readout tooltip does not match inspector: %r vs %r" % (win.key_info_label.toolTip(), info))

    win.state["keys"]["26"] = "000000"
    win._sync_ui()
    win.kb_widget.set_selection({0x1A})
    if "Off" not in win.key_info_label.full_text():
        raise SystemExit("off key inspector mismatch: %r" % win.key_info_label.full_text())

    win.kb_widget.set_selection({keyboard_layout.POWER_ID})
    pinfo = win.key_info_label.full_text()
    if "Linked to Logo / Light Bar" not in pinfo or "#ff6600" not in pinfo:
        raise SystemExit("power inspector mismatch: %r" % pinfo)

    win.apply_vendor_preset("rainbow-split")
    win.kb_widget.set_selection({0x1A})
    pinfo = win.key_info_label.full_text()
    if 'Hardware preset "Rainbow Split"' not in pinfo or "live color #" not in pinfo:
        raise SystemExit("preset key inspector mismatch: %r" % pinfo)
    win.advance_preview(0.35)
    if win.key_info_label.full_text() == pinfo and "live color #" not in win.key_info_label.full_text():
        raise SystemExit("preset inspector did not stay live")

    win.apply_vendor_preset("drain")
    win.kb_widget.set_selection({0x28})
    dinfo = win.key_info_label.full_text()
    if 'Hardware preset "Drain"' not in dinfo:
        raise SystemExit("drain inspector mismatch: %r" % dinfo)
    drain_before = win.kb_widget.preview_snapshot()
    lit = sum(1 for tile in win.kb_widget.tiles if tile.preview_rgb and sum(tile.preview_rgb) > 20)
    if lit < 40:
        raise SystemExit("drain preview lit only %d keys" % lit)
    win.advance_preview(0.45)
    if win.kb_widget.preview_snapshot() == drain_before:
        raise SystemExit("drain preview did not animate")

    win.apply_vendor_preset("rainbow-split")
    # Centre-out mirror: a key beside the centre changes before the outer keys,
    # and the left and right halves move apart together.
    center = win.kb_widget.code_to_tile[0x0E].preview_rgb
    left = win.kb_widget.code_to_tile[0x04].preview_rgb
    right = win.kb_widget.code_to_tile[0x0F].preview_rgb
    win.advance_preview(0.20)
    center_later = win.kb_widget.code_to_tile[0x0E].preview_rgb
    if center == center_later and left == win.kb_widget.code_to_tile[0x04].preview_rgb:
        raise SystemExit("rainbow split preview did not animate")
    delay_left = preset_preview._wave_delay_ticks(
        preset_preview.decode_preset("rainbow-split").effects[
            preset_preview.decode_preset("rainbow-split").keys[0x04].effect
        ],
        0x04,
        "rainbow-split",
    )
    delay_center = preset_preview._wave_delay_ticks(
        preset_preview.decode_preset("rainbow-split").effects[
            preset_preview.decode_preset("rainbow-split").keys[0x0E].effect
        ],
        0x0E,
        "rainbow-split",
    )
    delay_right = preset_preview._wave_delay_ticks(
        preset_preview.decode_preset("rainbow-split").effects[
            preset_preview.decode_preset("rainbow-split").keys[0x0F].effect
        ],
        0x0F,
        "rainbow-split",
    )
    if not (delay_center < delay_left and delay_center < delay_right):
        raise SystemExit(
            "rainbow split does not leave the centre: center=%.1f left=%.1f right=%.1f"
            % (delay_center, delay_left, delay_right)
        )

    disco_period = preset_preview.preset_period_seconds("disco")
    aqua_period = preset_preview.preset_period_seconds("aqua")
    if disco_period < 3.5:
        raise SystemExit("disco preview was not slowed: period %.2fs" % disco_period)
    disco_now = preset_preview.frame_for_preset("disco", 0.35)
    disco_again = preset_preview.frame_for_preset("disco", 0.35)
    if disco_again != disco_now:
        raise SystemExit("disco preview colours changed within the same session")
    disco_later = preset_preview.frame_for_preset("disco", 0.70)
    if disco_later == disco_now:
        raise SystemExit("disco preview did not keep animating")
    if disco_now.get(0x04) == disco_now.get(0x16) == disco_now.get(0x07):
        raise SystemExit("disco preview colours are still uniform across neighbouring keys")
    rainbow_now = preset_preview.frame_for_preset("rainbow-split", 0.0)
    if rainbow_now.get(0x0B) != rainbow_now.get(0x11):
        raise SystemExit("rainbow split preview colours changed")
    if aqua_period < 3.6:
        raise SystemExit("aqua preview was not slowed slightly: period %.2fs" % aqua_period)

    saved_layout = win.state.get("keyboard_layout")
    win.state["keyboard_layout"] = "se-nodeadkeys"
    win._apply_keyboard_layout()
    grave = win.kb_widget.code_to_tile[0x35].label_text
    aa = win.kb_widget.code_to_tile[0x2F].label_text
    oo = win.kb_widget.code_to_tile[0x33].label_text
    if "§" not in grave or "Å" not in aa or "Ö" not in oo:
        raise SystemExit("Swedish legends missing: %r %r %r" % (grave, aa, oo))
    old_state = backend.normalize_state({"keys": {"26": "112233"}})
    if old_state.get("keyboard_layout") != "auto":
        raise SystemExit("old state files must default keyboard layout to auto")
    detected = keymap_labels.detect_layout()
    if detected not in keymap_labels.LAYOUT_IDS or detected == "auto":
        raise SystemExit("layout auto-detect returned %r" % detected)
    win.state["keyboard_layout"] = saved_layout or "auto"
    win._apply_keyboard_layout()

    _self_test_readout_layout(win)

    forbidden = (
        "Stealth" + " A18",
        "A18" + " AI+",
        "MS-" + "183K",
    )
    # Source files are not present inside a frozen AppImage, so only scan them
    # when running from the source tree.
    if not getattr(sys, "frozen", False):
        root = pathlib.Path(__file__).resolve().parent
        for rel in ("msi_rgb_gui.py", "keyboard_layout.py", "backend.py", "main.py", "build-appimage.sh"):
            path = root / rel
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            for needle in forbidden:
                if needle.lower() in text.lower():
                    raise SystemExit("%s still contains %r" % (rel, needle))
    widgets = [win] + win.findChildren(QWidget)
    for widget in widgets:
        blob = " ".join(
            str(x) for x in (
                widget.windowTitle() if hasattr(widget, "windowTitle") else "",
                widget.text() if hasattr(widget, "text") else "",
                widget.toolTip() if hasattr(widget, "toolTip") else "",
            )
        )
        for needle in forbidden:
            if needle.lower() in blob.lower():
                raise SystemExit("GUI still shows %r on %s" % (needle, type(widget).__name__))

    win._stop_hardware_preview()
    _self_test_keyboard_geometry()
    print("  per-key readout: decoded presets, static/power inspector, tooltips, and fixed 3-line layout ok")


def _self_test_keyboard_geometry() -> None:
    """Preview geometry: Down under Up, numpad flush, no overlapping keys, codes unchanged."""
    keys = keyboard_layout.KEYS
    up = next(k for k in keys if k["label"] == "\u2191")
    down = next(k for k in keys if k["label"] == "\u2193")
    right = next(k for k in keys if k["label"] == "\u2192")
    one = next(k for k in keys if k["codes"] == [0x59])
    two = next(k for k in keys if k["codes"] == [0x5A])
    zero = next(k for k in keys if k["codes"] == [0x62])
    backspace = next(k for k in keys if k["codes"] == [0x2A])
    enter = next(k for k in keys if k["codes"] == [0x28])
    star = next(k for k in keys if 0x31 in k["codes"])
    if abs((up["x"] + up["w"] / 2) - (down["x"] + down["w"] / 2)) > 1e-6:
        raise SystemExit("Down arrow is not centred under Up")
    if abs((right["x"] + right["w"] / 2) - (one["x"] + one["w"] / 2)) > 1e-6:
        raise SystemExit("Right arrow is not centred under numpad 1")
    if abs((zero["x"] + zero["w"] / 2) - (two["x"] + two["w"] / 2)) > 1e-6:
        raise SystemExit("numpad 0 is not centred under numpad 2")
    if abs(backspace["w"] - 2.0) > 1e-6 or abs(enter["w"] - 2.25) > 1e-6 or abs(star["w"] - 1.5) > 1e-6:
        raise SystemExit("Enter, Backspace, or the right-edge * key was not narrowed")
    top = [k for k in keys if abs(k["y"]) < 0.01]
    if len(top) != 20 or any(abs(k["h"] - keyboard_layout.TOP_H) > 1e-6 for k in top):
        raise SystemExit("top row from Esc through power has the wrong height")
    if not (0.6 <= keyboard_layout.TOP_H < 1.0):
        raise SystemExit("top row height should stay shorter than a normal key")
    if abs(min(k["x"] for k in top)) > 1e-6 or abs(max(k["x"] + k["w"] for k in top) - keyboard_layout.TOTAL_W) > 1e-6:
        raise SystemExit("top row does not span the keyboard width")
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if (a["x"] < b["x"] + b["w"] - 1e-6 and b["x"] < a["x"] + a["w"] - 1e-6
                    and a["y"] < b["y"] + b["h"] - 1e-6 and b["y"] < a["y"] + a["h"] - 1e-6):
                raise SystemExit("preview keys overlap: %r and %r" % (a["label"], b["label"]))
    for y in keyboard_layout.ROW_Y:
        main = [k for k in keys if abs(k["y"] - y) < 0.01 and k["x"] < keyboard_layout.NUM_X - 0.01]
        num = [k for k in keys if k["x"] >= keyboard_layout.NUM_X - 0.01 and k["y"] < y + 1.0 - 1e-6 and k["y"] + k["h"] > y + 1e-6]
        if not main or not num:
            continue
        # The bottom row's right arrow sits in the first numpad column.
        main_right = max(k["x"] + k["w"] for k in main if k["codes"] != [0x4F])
        if abs(main_right - keyboard_layout.NUM_X) > 1e-6:
            raise SystemExit("numpad is not flush with the main block on row %.1f" % y)
    if len(keyboard_layout.all_physical_codes()) != 104:
        raise SystemExit("physical key codes changed")
    swedish = keymap_labels.label_for_codes("se-nodeadkeys", [0x35], "")
    if "§" not in swedish:
        raise SystemExit("Swedish legend missing after geometry change")


def _self_test_readout_layout(win: "MainWindow") -> None:
    """The key readout stays three lines tall and does not move neighbouring widgets."""
    win._stop_hardware_preview()
    win.tabs.setCurrentIndex(0)
    win.resize(1120, 875)
    win.show()
    QApplication.processEvents()

    label = win.key_info_label
    expected = label.reserved_height()
    metrics = QFontMetrics(label.font())
    margins = label.contentsMargins()
    formula = metrics.lineSpacing() * 3 + margins.top() + margins.bottom() + label.margin() * 2
    if expected != formula:
        raise SystemExit("readout height %d does not match font metrics %d" % (expected, formula))
    if label.height() != expected or label.minimumHeight() != expected or label.maximumHeight() != expected:
        raise SystemExit(
            "readout is not locked to 3 lines: height=%d min=%d max=%d expected=%d"
            % (label.height(), label.minimumHeight(), label.maximumHeight(), expected)
        )
    if label.sizePolicy().verticalPolicy() != QSizePolicy.Fixed:
        raise SystemExit("readout size policy can still grow or shrink")

    def snapshot():
        QApplication.processEvents()
        below = label.parentWidget()
        return (
            label.height(),
            label.y(),
            win.kb_widget.y(),
            win.kb_widget.height(),
            below.height() if below is not None else 0,
        )

    win.apply_vendor_preset("rainbow-split")
    win.kb_widget.set_selection(set())
    win.kb_widget.set_hover_tile(None)
    win._refresh_key_readout()
    baseline = snapshot()

    samples = [
        win.kb_widget.code_to_tile[0x1A],
        win.kb_widget.code_to_tile[0x29],
    ]
    power = next((tile for tile in win.kb_widget.tiles if getattr(tile, "is_power", False)), None)
    if power is not None:
        samples.append(power)
    for tile in samples:
        win.kb_widget.set_hover_tile(tile)
        win._refresh_key_readout()
        now = snapshot()
        if now != baseline:
            raise SystemExit("hovering %r moved the preview layout: %r vs %r" % (tile.label_text, now, baseline))
        if tile.toolTip():
            raise SystemExit("hovering %r still shows a per-key tooltip" % tile.label_text)
        if label.toolTip() != label.full_text():
            raise SystemExit("readout tooltip lost the full key text")
        shown = label.text()
        if shown != label.full_text() and not shown.endswith("…") and "…" not in shown:
            raise SystemExit("long readout was not elided: %r" % shown)

    # Force a readout longer than three lines and confirm the reserved height holds.
    label.set_readout(("Long key readout wraps across several lines. " * 40).strip())
    forced = snapshot()
    if forced[0] != baseline[0] or forced[1] != baseline[1] or forced[2] != baseline[2]:
        raise SystemExit("a long readout changed the reserved layout: %r vs %r" % (forced, baseline))
    if label.text() == label.full_text():
        raise SystemExit("forced long readout was not truncated")
    if label.toolTip() != label.full_text():
        raise SystemExit("truncated readout tooltip is not the full text")
    win.hide()

