"""MSI RGB-styrning v2 - svenskt GUI (PySide6) med per-tangent, logotyp, ljusramp & profiler."""
from __future__ import annotations

import os
import sys
from typing import Dict, List, Optional, Set, Tuple

from PySide6.QtCore import Qt, QTimer, QSize, Signal, QPoint
from PySide6.QtGui import QColor, QMouseEvent, QFontMetrics, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QSlider, QCheckBox, QLineEdit, QListWidget,
    QListWidgetItem, QColorDialog, QInputDialog, QFrame, QStatusBar, QScrollArea,
    QTabWidget, QDialog, QRadioButton, QButtonGroup, QSizePolicy, QComboBox,
)

import backend
import keyboard_layout

SWATCHES = [
    ("Röd", "ff0000"), ("Orange", "ff6600"), ("Bärnsten", "ffaa00"), ("Gul", "ffff00"),
    ("Lime", "88ff00"), ("Grön", "00ff00"), ("Turkos", "00ffaa"), ("Cyan", "00ffff"),
    ("Ljusblå", "00aaff"), ("Blå", "0000ff"), ("Lila", "8a2be2"), ("Magenta", "ff00ff"),
    ("Rosa", "ff1493"), ("Varmvit", "ff9944"), ("Vit", "ffffff"), ("Av", "000000"),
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


def _contrast_text(r: int, g: int, b: int) -> str:
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return "#101216" if lum > 155 else "#f4f6fb"


# ================================================== Interactive Keyboard
class KeyTile(QLabel):
    """En enskild klick-/dragbar tangent i tangentbordskartan."""

    def __init__(self, spec: Dict, parent=None):
        super().__init__(spec["label"], parent)
        self.spec = spec
        self.label_text = spec["label"]
        self.codes = list(spec["codes"])
        self.rgb_capable = bool(spec["codes"])
        self.hex_color = "000000"
        self.key_brightness = 100
        self.selected = False
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(False)
        if self.rgb_capable:
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.setToolTip("Strömknapp")
        self.is_power = bool(spec.get("power"))
        self.refresh_style(100)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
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
        r, g, b = backend.effective_rgb(self.hex_color, self.key_brightness, brightness)
        if self.hex_color == "000000":
            bg = "#14161c"
            fg = "#777e90"
        elif r == 0 and g == 0 and b == 0:
            # Nedtonad till 0 %: visa fargen mycket morkt sa tangenten anda gar att kanna igen
            r0, g0, b0 = backend.hex_to_rgb(self.hex_color)
            bg = "#%02x%02x%02x" % (r0 // 8, g0 // 8, b0 // 8)
            fg = "#8b91a1"
        else:
            # Lyft svagt sa aven nedtonade tangenter visar sin farg tydligt
            lift = 0.22
            f = max(r, g, b) / 255.0
            k = lift + (1.0 - lift) * (f ** 0.6) / max(f, 1e-6) if f > 0 else 1.0
            rr, gg, bb = (min(255, int(round(c * k))) for c in (r, g, b))
            bg = "#%02x%02x%02x" % (rr, gg, bb)
            fg = _contrast_text(rr, gg, bb)
        border = "2px solid #ffffff" if self.selected else "1px solid #353b4a"
        plain = self.label_text.replace("\n", " ")
        font_sz = 11
        avail = max(8, self.contentsRect().width() - 4)
        fm = self.fontMetrics()
        while font_sz > 6:
            f = self.font()
            f.setPixelSize(font_sz)
            f.setBold(True)
            fm = QFontMetrics(f)
            if all(fm.horizontalAdvance(line) <= avail for line in self.label_text.split("\n")):
                break
            font_sz -= 1
        self.setStyleSheet(
            "QLabel { background: %s; color: %s; border: %s; border-radius: 6px; "
            "font-size: %dpx; font-weight: 700; }" % (bg, fg, border, font_sz)
        )
        if getattr(self, "is_power", False):
            if getattr(self, "power_mapped", False):
                self.setToolTip("Strömknapp (⏻) – #%s, ljusstyrka %d %%" % (self.hex_color, self.key_brightness))
            elif getattr(self, "chassis_separated", False):
                self.setToolTip("Ljusramp / ⏻ – #%s, ljusstyrka %d %% (styr ljusrampen direkt)" % (self.hex_color, self.key_brightness))
            else:
                self.setToolTip("Logotyp / ljusramp (⏻) – #%s, ljusstyrka %d %% (styr logotyp och ljusramp direkt)" % (self.hex_color, self.key_brightness))
        else:
            self.setToolTip("%s – #%s, ljusstyrka %d %% (kod %s)" % (
                plain or "Mellanslag", self.hex_color, self.key_brightness,
                ", ".join("0x%02x" % c for c in self.codes)))


class KeyboardWidget(QWidget):
    """MSI Stealth A18 AI+-tangentbord med klick, Ctrl-klick och dra. Hoga tangenter (+, Enter) spanner tva rader."""

    selectionChanged = Signal(set)
    keysPainted = Signal(list)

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
        self.setMinimumHeight(300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        for spec in keyboard_layout.KEYS:
            tile = KeyTile(spec, self)
            self.tiles.append(tile)
            for c in spec["codes"]:
                self.code_to_tile[c] = tile

    def sizeHint(self):
        return QSize(1000, 330)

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
        """power = (farg, ljusstyrka, mappad, ljusrampens farg)"""
        self.brightness = brightness
        for tile in self.tiles:
            if not tile.codes:
                continue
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

    def mouseMoveEvent(self, ev: QMouseEvent):
        if not self._dragging or not (ev.buttons() & Qt.LeftButton):
            return
        tile = self._tile_at(ev.position().toPoint())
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
    """Guidad binärsökning (~7 klick) + manuell hex-inmatning för att separera logotyp & ljusramp."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mappa logotyp, ljusramp och strömknapp")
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
            "På MSI Stealth A18 AI+ (SteelSeries KLC 1038:1122) ligger logotypen, ljusrampen och "
            "strömknappen bland %d delade LED-koder i samma matris. Med snabbsökningen hittar du rätt kod(er) "
            "på cirka 7 klick utan att röra tangentbordet." % len(self.all_codes)
        )
        intro.setWordWrap(True)
        intro.setObjectName("hint")
        lay.addWidget(intro)

        # --- Snabbsökning
        c, cl = card()
        cl.addWidget(section("Snabb sökning (halveringsmetoden)"))
        trow = QHBoxLayout()
        trow.addWidget(QLabel("Jag vill hitta:"))
        self.rb_logo = QRadioButton("Logotyp")
        self.rb_logo.setChecked(True)
        self.rb_bar = QRadioButton("Ljusramp")
        self.rb_power = QRadioButton("Strömknapp")
        grp = QButtonGroup(self)
        grp.addButton(self.rb_logo)
        grp.addButton(self.rb_bar)
        grp.addButton(self.rb_power)
        trow.addWidget(self.rb_logo)
        trow.addWidget(self.rb_bar)
        trow.addWidget(self.rb_power)
        trow.addStretch()
        self.start_btn = QPushButton("Starta sökning")
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.start_search)
        trow.addWidget(self.start_btn)
        cl.addLayout(trow)

        self.step_label = QLabel("Klicka på 'Starta sökning' för att tända hälften av LED-koderna grönt.")
        self.step_label.setWordWrap(True)
        cl.addWidget(self.step_label)

        ans_row = QHBoxLayout()
        self.yes_btn = QPushButton("Ja, den lyser grönt")
        self.yes_btn.setObjectName("primary")
        self.yes_btn.setEnabled(False)
        self.yes_btn.clicked.connect(lambda: self.answer(True))
        self.no_btn = QPushButton("Nej, den är släckt")
        self.no_btn.setEnabled(False)
        self.no_btn.clicked.connect(lambda: self.answer(False))
        ans_row.addWidget(self.yes_btn)
        ans_row.addWidget(self.no_btn)
        ans_row.addStretch()
        cl.addLayout(ans_row)
        lay.addWidget(c)

        # --- Manuell mappning
        c, cl = card()
        cl.addWidget(section("Sparade LED-koder (hex, t.ex. 87, 88 eller 01-03)"))
        g = QGridLayout()
        g.setSpacing(8)
        g.addWidget(QLabel("Logotyp:"), 0, 0)
        self.logo_edit = QLineEdit()
        self.logo_edit.setPlaceholderText("t.ex. 01 eller 87, 88")
        g.addWidget(self.logo_edit, 0, 1)
        b_test_logo = QPushButton("Testa grönt")
        b_test_logo.clicked.connect(lambda: self.test_manual(self.logo_edit.text()))
        g.addWidget(b_test_logo, 0, 2)

        g.addWidget(QLabel("Ljusramp:"), 1, 0)
        self.bar_edit = QLineEdit()
        self.bar_edit.setPlaceholderText("lämna tomt = alla övriga chassi-LED:er")
        g.addWidget(self.bar_edit, 1, 1)
        b_test_bar = QPushButton("Testa grönt")
        b_test_bar.clicked.connect(lambda: self.test_manual(self.bar_edit.text()))
        g.addWidget(b_test_bar, 1, 2)

        g.addWidget(QLabel("Strömknapp:"), 2, 0)
        self.power_edit = QLineEdit()
        self.power_edit.setPlaceholderText("LED-koden för strömknappen uppe till höger")
        g.addWidget(self.power_edit, 2, 1)
        b_test_power = QPushButton("Testa grönt")
        b_test_power.clicked.connect(lambda: self.test_manual(self.power_edit.text()))
        g.addWidget(b_test_power, 2, 2)
        cl.addLayout(g)

        self.msg_label = QLabel("")
        self.msg_label.setObjectName("hint")
        self.msg_label.setWordWrap(True)
        cl.addWidget(self.msg_label)
        lay.addWidget(c)

        # --- Knappar
        brow = QHBoxLayout()
        reset_btn = QPushButton("Återställ (rensa mappning)")
        reset_btn.setObjectName("danger")
        reset_btn.clicked.connect(self.reset_map)
        brow.addWidget(reset_btn)
        brow.addStretch()
        cancel_btn = QPushButton("Avbryt")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Spara och stäng")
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
            return "logotypen"
        return "strömknappen" if self.rb_power.isChecked() else "ljusrampen"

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
                "Hittade kod 0x%02x för %s! Om %s har fler LED:er kan du klicka 'Starta sökning' igen."
                % (found, self._target_name(), self._target_name())
            )
            return

        mid = len(self._candidates) // 2
        self._half_a = self._candidates[:mid]
        self._half_b = self._candidates[mid:]
        try:
            backend.test_chassis_codes(self._half_a, self.all_codes, color="00ff00")
        except backend.RGBError as e:
            self.msg_label.setText("Fel: %s" % e)
            return
        self.yes_btn.setEnabled(True)
        self.no_btn.setEnabled(True)
        self.step_label.setText(
            "Testar %d av %d återstående koder (0x%02x–0x%02x). Lyser %s grönt nu?"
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
                self.msg_label.setText("Ange minst en hex-kod för att testa.")
                return
            backend.test_chassis_codes(codes, self.all_codes, color="00ff00")
            self.msg_label.setText("Tände %d kod(er) grönt: %s" % (len(codes), self._fmt(codes)))
        except backend.RGBError as e:
            self.msg_label.setText("Fel: %s" % e)

    def reset_map(self):
        self.logo_codes = []
        self.bar_codes = []
        self.power_codes = []
        self._refresh_summary()
        self.msg_label.setText("Mappningen rensad. Klicka 'Spara och stäng' för att återställa.")

    def save_and_close(self):
        try:
            logo = backend.parse_hex_code_list(self.logo_edit.text())
            bar = backend.parse_hex_code_list(self.bar_edit.text())
            power = backend.parse_hex_code_list(self.power_edit.text())
        except backend.RGBError as e:
            self.msg_label.setText("Fel: %s" % e)
            return
        backend.save_led_map(logo, bar, power)
        self.accept()


# =============================================== Reusable Zone Color Card
class ZoneColorCard(QFrame):
    """Kompakt färgkort för en separat zon (Logotyp eller Ljusramp)."""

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

        pick = QPushButton("Välj färg…")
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

        off_btn = QPushButton("Stäng av")
        off_btn.setObjectName("danger")
        off_btn.clicked.connect(lambda: self._set_and_emit("000000"))
        row.addWidget(off_btn)

        apply_btn = QPushButton("Använd")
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
        dlg.setWindowTitle("Välj färg")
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


# ============================================================ Main Window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MSI RGB-styrning")
        self.setMinimumSize(900, 560)

        self.state = backend.load_state()
        self.favorites = backend.load_favorites()
        self.active_key_color = self._guess_initial_brush()
        self.active_key_brightness = 100
        self._bright_key_debounce = None
        self._pending_keys: Dict[int, str] = {}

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
        self._sync_ui()
        self._show_device_status()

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
        t = QLabel("MSI RGB-styrning")
        t.setObjectName("title")
        s = QLabel("MSI Stealth A18 AI+ · SteelSeries KLC %s" % backend.USB_ID_TEXT)
        s.setObjectName("subtitle")
        titles.addWidget(t)
        titles.addWidget(s)
        head.addLayout(titles)
        head.addStretch()
        self.device_badge = QLabel("")
        self.device_badge.setObjectName("hint")
        head.addWidget(self.device_badge, alignment=Qt.AlignRight | Qt.AlignVCenter)
        outer.addLayout(head)

        # --- Global kontrollrad (ljusstyrka + direkt + allt av)
        gbar, gl = card((12, 8, 12, 8))
        grow = QHBoxLayout()
        grow.setSpacing(12)
        grow.addWidget(QLabel("Ljusstyrka:"))
        self.bright_slider = QSlider(Qt.Horizontal)
        self.bright_slider.setRange(0, 100)
        self.bright_slider.setValue(self.state["brightness"])
        self.bright_slider.valueChanged.connect(self.brightness_changed)
        grow.addWidget(self.bright_slider, 1)
        self.bright_label = QLabel("%d %%" % self.state["brightness"])
        self.bright_label.setFixedWidth(46)
        self.bright_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        grow.addWidget(self.bright_label)

        self.live_check = QCheckBox("Använd direkt")
        self.live_check.setChecked(self.state["live"])
        self.live_check.toggled.connect(self._live_toggled)
        grow.addWidget(self.live_check)

        apply_all_btn = QPushButton("Skicka allt")
        apply_all_btn.setObjectName("primary")
        apply_all_btn.setToolTip("Skicka alla tangentfärger, logotyp och ljusramp till datorn")
        apply_all_btn.clicked.connect(self.apply_full_state)
        grow.addWidget(apply_all_btn)

        all_off_btn = QPushButton("Allt av")
        all_off_btn.setObjectName("danger")
        all_off_btn.clicked.connect(self.all_off)
        grow.addWidget(all_off_btn)
        gl.addLayout(grow)
        outer.addWidget(gbar)

        # --- Flikar
        self.tabs = QTabWidget()
        self.tabs.addTab(self._scrollable(self._build_perkey_tab()), "Per tangent")
        self.tabs.addTab(self._scrollable(self._build_chassis_profiles_tab()), "Logotyp, ljusramp && profiler")
        self.tabs.addTab(self._scrollable(self._build_favorites_tab()), "Favoriter")
        outer.addWidget(self.tabs, 1)

        self.setCentralWidget(root)
        self._apply_startup_size()
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status_label = QLabel("Redo")
        self.status.addWidget(self.status_label, 1)

    @staticmethod
    def _scrollable(page: QWidget) -> QScrollArea:
        """Om fönstret görs mindre än innehållet visas rullningslister i stället för överlapp."""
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
        """Starta så stort att allt innehåll får plats (minst 1120x860), men inom skärmens yta."""
        self.ensurePolished()
        # Flikarnas innehåll ligger i rullningsytor, så mät sidornas egna storlekar
        # och lägg till utrymmet för rubrik, global rad, flikrad och statusrad.
        need_w, need_h = 0, 0
        for i in range(self.tabs.count()):
            page = self.tabs.widget(i).widget()
            page.ensurePolished()
            sh, mh = page.sizeHint(), page.minimumSizeHint()
            need_w = max(need_w, sh.width(), mh.width())
            need_h = max(need_h, sh.height(), mh.height())
        w = max(1120, need_w + 48)
        h = max(860, need_h + 240)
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

        # Tangentbordskarta
        c, cl = card((12, 10, 12, 12))
        top = QHBoxLayout()
        top.addWidget(section("Interaktivt tangentbord – MSI Stealth A18 AI+"))
        top.addStretch()
        self.sel_label = QLabel("0 tangenter markerade")
        self.sel_label.setObjectName("hint")
        top.addWidget(self.sel_label)
        cl.addLayout(top)

        self.kb_widget = KeyboardWidget()
        self.kb_widget.selectionChanged.connect(self._on_selection_changed)
        self.kb_widget.keysPainted.connect(self._on_keys_painted)
        cl.addWidget(self.kb_widget)

        # Snabbmarkering av grupper
        g_row = QHBoxLayout()
        g_row.setSpacing(6)
        g_row.addWidget(QLabel("Markera:"))
        groups = [
            ("Alla", "all"), ("WASD", "wasd"), ("Pilar", "arrows"),
            ("F-rad", "f_row"), ("Sifferrad", "num_row"), ("Bokstäver", "letters"),
            ("Modifierare", "mods"), ("Numpad", "numpad"),
        ]
        for label, key in groups:
            b = QPushButton(label)
            b.setObjectName("chip")
            b.clicked.connect(lambda _=False, k=key: self.select_group(k))
            g_row.addWidget(b)
        clear_btn = QPushButton("Rensa")
        clear_btn.setObjectName("chip")
        clear_btn.clicked.connect(lambda: self.kb_widget.set_selection(set()))
        g_row.addWidget(clear_btn)
        g_row.addStretch()
        cl.addLayout(g_row)

        # Förvalda färgprofiler för alla tangenter (msi-lightbar + msi-perkeyrgb)
        prow = QHBoxLayout()
        prow.setSpacing(8)
        prow.addWidget(QLabel("Förvald profil (alla tangenter):"))
        self.preset_combo = QComboBox()
        for name in PROFILE_ORDER:
            self.preset_combo.addItem(backend.PROFILE_LABELS.get(name, name), ("profile", name))
        for vp in backend.vendor_presets():
            self.preset_combo.addItem(backend.VENDOR_PRESET_LABELS.get(vp, vp), ("vendor", vp))
        prow.addWidget(self.preset_combo)
        b_apply_preset = QPushButton("Använd på alla tangenter")
        b_apply_preset.setObjectName("primary")
        b_apply_preset.clicked.connect(self.apply_selected_preset_to_keys)
        prow.addWidget(b_apply_preset)
        prow.addStretch()
        cl.addLayout(prow)
        lay.addWidget(c)

        # Färgväljare för tangenter
        c, cl = card((14, 10, 14, 12))
        crow = QHBoxLayout()
        crow.setSpacing(10)
        self.key_preview = QFrame()
        self.key_preview.setFixedSize(56, 36)
        crow.addWidget(self.key_preview)

        pick = QPushButton("Välj färg…")
        pick.clicked.connect(self.pick_key_color)
        crow.addWidget(pick)

        crow.addWidget(QLabel("Hex:"))
        self.key_hex = QLineEdit()
        self.key_hex.setMaxLength(7)
        self.key_hex.setFixedWidth(86)
        self.key_hex.returnPressed.connect(self._key_hex_entered)
        self.key_hex.editingFinished.connect(self._key_hex_entered)
        crow.addWidget(self.key_hex)

        self.paint_check = QCheckBox("Målarläge (klicka/dra för att måla direkt)")
        self.paint_check.toggled.connect(self._toggle_paint_mode)
        crow.addWidget(self.paint_check)
        crow.addStretch()

        b_sel = QPushButton("Färglägg markerade")
        b_sel.setObjectName("primary")
        b_sel.clicked.connect(self.paint_selected)
        crow.addWidget(b_sel)

        b_off = QPushButton("Släck markerade")
        b_off.setObjectName("danger")
        b_off.clicked.connect(self.turn_off_selected)
        crow.addWidget(b_off)

        b_all = QPushButton("Färglägg alla")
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
        brow.addWidget(QLabel("Ljusstyrka (markerade tangenter):"))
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
        self.key_bright_apply = QPushButton("Använd")
        self.key_bright_apply.clicked.connect(self.apply_selected_brightness)
        brow.addWidget(self.key_bright_apply)
        cl.addLayout(brow)

        hint = QLabel(
            "Tips: Klicka eller dra över tangenter för att markera (Ctrl+klick för fler), "
            "eller slå på Målarläge för att måla direkt med vald färg och ljusstyrka. Ändringar här rör inte logotyp eller ljusramp."
        )
        hint.setObjectName("hint")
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

        self.logo_card = ZoneColorCard("Logotyp (baksidan av locket)", self.state["logo"])
        self.logo_card.colorApplied.connect(self.on_logo_applied)
        left.addWidget(self.logo_card)

        self.bar_card = ZoneColorCard("Ljusramp (framkant)", self.state["lightbar"])
        self.bar_card.colorApplied.connect(self.on_lightbar_applied)
        left.addWidget(self.bar_card)

        # Mappningsbanner
        banner = QFrame()
        banner.setObjectName("banner")
        bl = QHBoxLayout(banner)
        bl.setContentsMargins(14, 10, 14, 10)
        bl.setSpacing(10)
        self.map_label = QLabel("")
        self.map_label.setWordWrap(True)
        self.map_label.setObjectName("hint")
        bl.addWidget(self.map_label, 1)
        map_btn = QPushButton("Mappa logotyp / ljusramp / strömknapp…")
        map_btn.clicked.connect(self.open_led_mapper)
        bl.addWidget(map_btn)
        left.addWidget(banner)
        left.addStretch()
        cols.addLayout(left, 3)

        # Profiler
        right = QVBoxLayout()
        c, cl = card()
        cl.addWidget(section("Färdiga profiler (msi-lightbar)"))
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
        cl.addWidget(section("Inbyggda förval (msi-perkeyrgb)"))
        vg = QGridLayout()
        vg.setSpacing(6)
        for i, vp in enumerate(backend.vendor_presets()):
            short = backend.VENDOR_PRESET_LABELS.get(vp, vp).replace(" (msi-perkeyrgb)", "")
            b = QPushButton(short)
            b.setObjectName("chip")
            b.setToolTip("Skickar SteelSeries hårdvaruförval '%s' via msi-perkeyrgb" % vp)
            b.clicked.connect(lambda _=False, n=vp: self.apply_vendor_preset(n))
            vg.addWidget(b, i // 2, i % 2)
        cl.addLayout(vg)

        hint = QLabel(
            "msi-lightbar-profiler fyller i alla tangenter i det gemensamma tillståndet. "
            "msi-perkeyrgb-förval skickar tangentbordets inbyggda SteelSeries-lägen direkt till kontrollern."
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
        cl.addWidget(section("Sparade favoriter (inkl. per-tangent, logotyp, ljusramp och ljusstyrka)"))
        self.fav_list = QListWidget()
        self.fav_list.itemDoubleClicked.connect(lambda _i: self.load_favorite())
        cl.addWidget(self.fav_list, 1)

        frow = QHBoxLayout()
        b_save = QPushButton("Spara nuvarande layout…")
        b_save.setObjectName("primary")
        b_save.clicked.connect(self.save_favorite)
        frow.addWidget(b_save)
        b_load = QPushButton("Ladda")
        b_load.clicked.connect(self.load_favorite)
        frow.addWidget(b_load)
        b_del = QPushButton("Ta bort")
        b_del.setObjectName("danger")
        b_del.clicked.connect(self.delete_favorite)
        frow.addWidget(b_del)
        frow.addStretch()
        cl.addLayout(frow)

        hint = QLabel("Sparas i ~/.config/msi-rgb-control/favorites.json")
        hint.setObjectName("hint")
        cl.addWidget(hint)
        lay.addWidget(c, 1)
        return w

    # ------------------------------------------------------------ sync UI
    def set_status(self, text: str, error: bool = False):
        self.status_label.setText(text)
        self.status_label.setStyleSheet("color: %s;" % ("#ff8a96" if error else "#b8bdca"))

    def _show_device_status(self):
        st = backend.device_status()
        if st["ok"]:
            self.device_badge.setText("● Kontroller %s redo (%s)" % (st["usb_id"], ", ".join(st["writable"])))
            self.device_badge.setStyleSheet("color: #6fdc8c;")
            self.set_status("Redo. Välj tangenter, färg eller profil.")
        elif st["nodes"]:
            self.device_badge.setText("● Ingen skrivbehörighet till %s" % ", ".join(st["nodes"]))
            self.device_badge.setStyleSheet("color: #ffb454;")
            self.set_status("Behörighet saknas till RGB-kontrollern (%s)." % ", ".join(st["nodes"]), error=True)
        else:
            self.device_badge.setText("● RGB-kontrollern %s hittades inte" % st["usb_id"])
            self.device_badge.setStyleSheet("color: #ff8a96;")
            self.set_status("RGB-kontrollern (USB %s) hittades inte." % st["usb_id"], error=True)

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

    def _refresh_key_brush(self):
        r, g, b = backend.scale(backend.hex_to_rgb(self.active_key_color), self.state["brightness"])
        self.key_preview.setStyleSheet(
            "background: #%02x%02x%02x; border: 2px solid #3a4050; border-radius: 8px;" % (r, g, b)
        )
        if not self.key_hex.hasFocus():
            self.key_hex.setText("#" + self.active_key_color)

    def _refresh_mapping_banner(self):
        m = backend.chassis_mapping()
        ptxt = (" Strömknapp: separat (%d LED-koder)." % len(m["power_codes"])) if m["power_mapped"] \
            else " Strömknapp: följer ljusrampen tills den mappas."
        if m["separated"]:
            self.map_label.setText(
                "Separat styrning aktiv: Logotyp (%d LED-koder) och Ljusramp (%d LED-koder) styrs helt oberoende."
                % (len(m["logo_codes"]), len(m["lightbar_codes"])) + ptxt
            )
            self.logo_card.info_label.setText("%d LED-koder" % len(m["logo_codes"]))
            self.bar_card.info_label.setText("%d LED-koder" % len(m["lightbar_codes"]))
        else:
            self.map_label.setText(
                "Logotyp och ljusramp delar just nu på %d omappade KLC-koder (samma som msi-lightbar). "
                "Kör 'Mappa logotyp / ljusramp / strömknapp…' (~7 klick) för att separera dem permanent på din dator."
                % len(m["all_codes"]) + ptxt
            )
            self.logo_card.info_label.setText("delad (omappad)")
            self.bar_card.info_label.setText("delad (omappad)")

    def _refresh_favorites(self):
        self.fav_list.clear()
        for fav in self.favorites:
            unique_cols = sorted(set(fav["keys"].values()))
            if len(unique_cols) == 1:
                kb_desc = "tangentbord #%s" % unique_cols[0]
            else:
                kb_desc = "per-tangent (%d färger)" % len(unique_cols)
            prof = fav.get("active_profile")
            if prof:
                kb_desc = "profil %s (%d färger)" % (backend.PROFILE_LABELS.get(prof, prof), len(unique_cols))
            txt = "%s   —   %s · logotyp #%s · ljusramp #%s · strömknapp #%s · %d %%" % (
                fav.get("name", "Namnlös"), kb_desc, fav["logo"], fav["lightbar"], fav.get("power", fav["lightbar"]), fav["brightness"]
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
            self.set_status("Fel: %s" % e, error=True)
            return False
        except Exception as e:  # noqa: BLE001
            self.set_status("Oväntat fel: %s: %s" % (type(e).__name__, e), error=True)
            return False
        finally:
            QApplication.restoreOverrideCursor()
        self.set_status("%s: %s" % (prefix, res))
        return True

    def _split_power(self, codes):
        codes = set(codes)
        return sorted(c for c in codes if c >= 0), keyboard_layout.POWER_ID in codes

    def _set_power_state(self, color: Optional[str] = None, brightness: Optional[int] = None):
        """Uppdatera ⏻ och håll logotyp/ljusramp i synk när ⏻ styr chassi-LED:erna."""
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
                                              self.state["power_brightness"]), "Uppdaterade")

    # ------------------------------------------------------- per-key ops
    def _on_selection_changed(self, codes: Set[int]):
        # Räkna synliga tangenter snarare än råa koder
        count = sum(1 for t in self.kb_widget.tiles if t.selected)
        self.sel_label.setText("%d %s markerade" % (count, "tangent" if count == 1 else "tangenter"))
        if codes:
            real = sorted(c for c in codes if c >= 0)
            if real:
                self._set_key_bright_slider(backend.key_brightness_of(self.state, real[0]))
            elif keyboard_layout.POWER_ID in codes:
                self._set_key_bright_slider(self.state["power_brightness"])
            if keyboard_layout.POWER_ID in codes:
                m = backend.chassis_mapping()
                if m["power_mapped"]:
                    self.set_status("Strömknappen (⏻) markerad – välj färg eller ljusstyrka nedan.")
                elif m["separated"]:
                    self.set_status("Ljusramp / ⏻ markerad – ändringar här styr ljusrampen direkt.")
                else:
                    self.set_status("Logotyp / ljusramp (⏻) markerad – ändringar här styr logotyp och ljusramp direkt.")
        self.key_bright_slider.setEnabled(bool(codes) or self.paint_check.isChecked())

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
        dlg.setWindowTitle("Välj tangentfärg")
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
        for c in real:
            self.state["keys"][str(c)] = self.active_key_color
            self.state["key_brightness"][str(c)] = self.active_key_brightness
            self._pending_keys[c] = self.active_key_color
        if has_power:
            self._set_power_state(self.active_key_color, self.active_key_brightness)
            self._power_pending = True
            self.logo_card.refresh(self.state["logo"], self.state["brightness"])
            self.bar_card.refresh(self.state["lightbar"], self.state["brightness"])
        self.state["active_profile"] = None
        self._persist()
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
        self._run(lambda: backend.apply_keys(batch, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Uppdaterade")

    def paint_selected(self):
        if not self.kb_widget.selected_codes:
            self.set_status("Markera minst en tangent först (eller slå på Målarläge).", error=True)
            return
        real, has_power = self._split_power(self.kb_widget.selected_codes)
        updates = {c: self.active_key_color for c in real}
        for c, hx in updates.items():
            self.state["keys"][str(c)] = hx
            self.state["key_brightness"][str(c)] = self.active_key_brightness
        if has_power:
            self._set_power_state(self.active_key_color, self.active_key_brightness)
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        if self.live_check.isChecked():
            if updates:
                self._run(lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Färglade")
            if has_power:
                self._send_power()

    def turn_off_selected(self):
        if not self.kb_widget.selected_codes:
            self.set_status("Markera minst en tangent först.", error=True)
            return
        real, has_power = self._split_power(self.kb_widget.selected_codes)
        updates = {c: "000000" for c in real}
        for c in updates:
            self.state["keys"][str(c)] = "000000"
        if has_power:
            self._set_power_state(color="000000")
        self._power_off_pending = has_power
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        if self.live_check.isChecked():
            if updates:
                self._run(lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Släckte")
            if getattr(self, "_power_off_pending", False):
                self._send_power()
        self._power_off_pending = False

    def paint_all_keys(self):
        updates = {c: self.active_key_color for c in backend.PHYSICAL_CODES}
        for c, hx in updates.items():
            self.state["keys"][str(c)] = hx
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        if self.live_check.isChecked():
            self._run(lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]), "Färglade alla tangenter")


    # ---------------------------------------------- per-key brightness
    def _reload_keyboard(self):
        pm = backend.chassis_mapping()
        self.kb_widget.load_state(self.state["keys"], self.state["key_brightness"], self.state["brightness"],
                                  (self.state["power"], self.state["power_brightness"],
                                   pm["power_mapped"], self.state["lightbar"], pm["separated"]))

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
                  "Ändrade ljusstyrka")

    def apply_selected_brightness(self):
        if not self.kb_widget.selected_codes:
            self.set_status("Markera minst en tangent först.", error=True)
            return
        v = self.key_bright_slider.value()
        real, has_power = self._split_power(self.kb_widget.selected_codes)
        if has_power:
            self._set_power_state(brightness=v)
        for c in real:
            self.state["key_brightness"][str(c)] = v
        self._persist()
        self._reload_keyboard()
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
        self._run(lambda: backend.apply_logo(hx, self.state["brightness"]), "Uppdaterade")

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
        self._run(lambda: backend.apply_lightbar(hx, self.state["brightness"]), "Uppdaterade")

    def open_led_mapper(self):
        dlg = LedMapperDialog(self)
        if dlg.exec():
            self._refresh_mapping_banner()
            self.apply_full_state()
        else:
            # Återställ hårdvaran till nuvarande tillstånd efter ev. testtändningar
            self.apply_full_state()

    def apply_profile(self, name: str):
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
        self._run(lambda: backend.apply_all(self.state), "Använde profil '%s'" % backend.PROFILE_LABELS.get(name, name))

    def apply_selected_preset_to_keys(self):
        data = self.preset_combo.currentData()
        if not data:
            return
        kind, name = data
        if kind == "vendor":
            self.apply_vendor_preset(name)
            return
        # msi-lightbar-profil på alla tangenter (rör inte logotyp/ljusramp om användaren inte vill)
        keys, _bar_hex = backend.profile_keys(name)
        self.state["keys"] = keys
        self.state["key_brightness"] = backend.default_key_brightness()
        self.state["active_profile"] = name
        self._persist()
        self._sync_ui()
        updates = {int(c): hx for c, hx in keys.items()}
        self._run(
            lambda: backend.apply_keys(updates, self.state["brightness"], key_brightness=self.state["key_brightness"]),
            "Använde '%s' på alla tangenter" % backend.PROFILE_LABELS.get(name, name),
        )

    def apply_vendor_preset(self, name: str):
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        self._run(
            lambda: backend.apply_vendor_preset(name),
            "Använde",
        )

    # ------------------------------------------------------- global & favs
    def _live_toggled(self, checked: bool):
        self.state["live"] = checked
        self._persist()

    def brightness_changed(self, v: int):
        self.state["brightness"] = int(v)
        self.bright_label.setText("%d %%" % v)
        self.kb_widget.set_brightness(v)
        self._refresh_key_brush()
        self.logo_card.refresh(self.state["logo"], v)
        self.bar_card.refresh(self.state["lightbar"], v)
        self._persist()
        if self.live_check.isChecked():
            self._bright_debounce.start()

    def apply_full_state(self):
        self._bright_debounce.stop()
        self._key_debounce.stop()
        self._pending_keys.clear()
        self._run(lambda: backend.apply_all(self.state), "Skickade")

    def all_off(self):
        self._bright_debounce.stop()
        self._key_debounce.stop()
        self._pending_keys.clear()
        self.state["keys"] = backend.default_keys("000000")
        self.state["logo"] = "000000"
        self.state["lightbar"] = "000000"
        self.state["power"] = "000000"
        self.state["active_profile"] = None
        self._persist()
        self._sync_ui()
        self._run(lambda: backend.apply_all(self.state), "Stängde av allt")

    def save_favorite(self):
        name, ok = QInputDialog.getText(self, "Spara favorit", "Namn på favoriten:")
        name = name.strip()
        if not ok or not name:
            return
        entry = backend.normalize_state(self.state)
        entry["name"] = name
        self.favorites = [f for f in self.favorites if f.get("name") != name] + [entry]
        try:
            backend.save_favorites(self.favorites)
        except OSError as e:
            self.set_status("Kunde inte spara favoriten: %s" % e, error=True)
            return
        self._refresh_favorites()
        self.set_status("Sparade favoriten '%s'." % name)

    def _selected_fav(self) -> Optional[Dict]:
        row = self.fav_list.currentRow()
        if row < 0 or row >= len(self.favorites):
            self.set_status("Välj en favorit i listan först.", error=True)
            return None
        return self.favorites[row]

    def load_favorite(self):
        fav = self._selected_fav()
        if fav is None:
            return
        self.state = backend.normalize_state(fav)
        self.bright_slider.blockSignals(True)
        self.bright_slider.setValue(self.state["brightness"])
        self.bright_slider.blockSignals(False)
        self._persist()
        self._sync_ui()
        self._run(lambda: backend.apply_all(self.state), "Laddade favorit '%s'" % fav.get("name"))

    def delete_favorite(self):
        fav = self._selected_fav()
        if fav is None:
            return
        self.favorites.remove(fav)
        backend.save_favorites(self.favorites)
        self._refresh_favorites()
        self.set_status("Tog bort favoriten '%s'." % fav.get("name"))

    def closeEvent(self, ev):
        self._persist()
        super().closeEvent(ev)


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(
            "MSI RGB-styrning v2.3 - GUI för per-tangent RGB, logotyp och ljusramp på MSI-laptops.\n"
            "Användning: MSI-RGB-Control.AppImage [--help] [--version] [--self-test] [--dry-run]\n"
            "  --self-test   kontrollera att gränssnitt och backend kan laddas, avsluta sedan\n"
            "  --dry-run     visa vad som skulle skickas utan att röra hårdvaran"
        )
        return 0
    if "--version" in argv:
        print("MSI RGB-styrning 2.3")
        return 0

    if "--dry-run" in argv:
        os.environ["MSI_LIGHTBAR_DRYRUN"] = "1"

    app = QApplication([a for a in argv if a not in ("--self-test", "--dry-run")])
    app.setApplicationName("MSI RGB-styrning")
    app.setDesktopFileName("msi-rgb-control")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    win = MainWindow()

    if "--self-test" in argv:
        win.ensurePolished()
        st = backend.device_status()
        r_keys = backend.apply_keys({0x1A: "00ff00", 0x04: "00ff00", 0x16: "00ff00", 0x07: "00ff00"}, 80, dry_run=True)
        r_logo = backend.apply_logo("00aaff", 100, dry_run=True)
        r_bar = backend.apply_lightbar("ff6600", 100, dry_run=True)
        r_pow = backend.apply_power("00aaff", 100, 60, dry_run=True)
        r_vp = backend.apply_vendor_preset("aqua", dry_run=True)
        r_all = backend.apply_all(win.state, dry_run=True)
        print(
            "self-test ok: Qt=%s, enhet=%s, skrivbara=%s, tangenter=%d"
            % (app.platformName(), st["usb_id"], st["writable"], len(backend.PHYSICAL_CODES))
        )
        print("  dry-run per-tangent:", r_keys)
        print("  dry-run logotyp:", r_logo)
        print("  dry-run ljusramp:", r_bar)
        print("  dry-run ⏻/logotyp/ljusramp:", r_pow)
        print("  dry-run msi-perkeyrgb förval:", r_vp)
        print("  dry-run allt:", r_all)
        return 0

    win.show()
    return app.exec()
