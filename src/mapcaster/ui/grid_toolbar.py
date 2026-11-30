"""Werkzeugleiste "Raster" im DM-Fenster.

Raster ein/aus, Feldgröße und Versatz der Karte, echter Maßstab und der
Start der Beamer-Kalibrierung. Die Leiste entscheidet nichts selbst, sie
meldet alles per Signal.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QToolBar, QWidget

from mapcaster.application.table_view import DEFAULT_CELL_PX
from mapcaster.domain.grid import MAX_CELL_PX, MIN_CELL_PX

GRID_SHORTCUT = "G"
TRUE_SCALE_SHORTCUT = "M"
TRUE_SCALE_TOOLTIP = "1 Rasterfeld = 1 Zoll auf dem Tisch (Taste M)"
NOT_CALIBRATED_TOOLTIP = "Erst den Beamer kalibrieren"


class GridToolbar(QToolBar):
    """Werkzeugleiste für Raster, Maßstab und Kalibrierung.

    Signals:
        grid_visibility_toggled: Raster ein- (``True``) oder ausgeblendet.
        grid_changed: Feldgröße, Versatz x, Versatz y (Kartenpixel) geändert.
        true_scale_toggled: Echter Maßstab ein (``True``) oder aus.
        calibrate_requested: Der DM will den Beamer kalibrieren.
    """

    grid_visibility_toggled = Signal(bool)
    grid_changed = Signal(float, float, float)
    true_scale_toggled = Signal(bool)
    calibrate_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Leiste auf; echter Maßstab ist aus, bis kalibriert wurde."""
        super().__init__("Raster", parent)
        self.setObjectName("grid_toolbar")
        self.setMovable(False)

        self.grid_action = QAction("Raster", self)
        self.grid_action.setCheckable(True)
        self.grid_action.setShortcut(QKeySequence(GRID_SHORTCUT))
        self.grid_action.setToolTip(f"Raster ein-/ausblenden (Taste {GRID_SHORTCUT})")
        self.grid_action.toggled.connect(self.grid_visibility_toggled.emit)
        self.addAction(self.grid_action)

        self.addWidget(QLabel(" Feld "))
        self.cell_size = self._spin_box(
            "cell_size", MIN_CELL_PX, MAX_CELL_PX, DEFAULT_CELL_PX, " px"
        )
        self.cell_size.setToolTip("Kartenpixel pro Rasterfeld (steht oft beim Kartenbild)")
        self.addWidget(QLabel(" Versatz "))
        self.offset_x = self._spin_box("offset_x", 0, MAX_CELL_PX, 0, " px")
        self.offset_x.setPrefix("x ")
        self.offset_x.setToolTip("Raster nach rechts schieben")
        self.offset_y = self._spin_box("offset_y", 0, MAX_CELL_PX, 0, " px")
        self.offset_y.setPrefix("y ")
        self.offset_y.setToolTip("Raster nach unten schieben")

        self.addSeparator()
        self.true_scale_action = QAction("Echter Maßstab", self)
        self.true_scale_action.setCheckable(True)
        self.true_scale_action.setShortcut(QKeySequence(TRUE_SCALE_SHORTCUT))
        self.true_scale_action.toggled.connect(self.true_scale_toggled.emit)
        self.addAction(self.true_scale_action)

        calibrate = QAction("Beamer kalibrieren …", self)
        calibrate.setToolTip("Linie auf dem Tisch ausmessen, damit 1 Zoll stimmt")
        calibrate.triggered.connect(self.calibrate_requested.emit)
        self.addAction(calibrate)
        self.calibrate_action = calibrate

        self.set_true_scale_available(available=False)

    def _spin_box(
        self, name: str, minimum: float, maximum: float, value: float, suffix: str
    ) -> QDoubleSpinBox:
        box = QDoubleSpinBox(self)
        box.setObjectName(name)
        box.setDecimals(1)
        box.setRange(minimum, maximum)
        box.setValue(value)
        box.setSuffix(suffix)
        # Ohne Pfeile: tippen, Mausrad oder Pfeiltasten. Spart Platz in der Leiste
        # und das Theme muss keine Pfeil-Grafiken liefern.
        box.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        box.setFixedWidth(80)
        # Erst melden, wenn der Wert fertig eingetippt ist, nicht bei jeder Ziffer.
        box.setKeyboardTracking(False)
        box.valueChanged.connect(self._emit_grid)
        # Nur per Klick fokussieren und nach Enter wieder loslassen. Sonst
        # landen die Nebel-Tasten 1-4 als Ziffern im Feld statt beim Werkzeug.
        box.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        box.editingFinished.connect(box.clearFocus)
        self.addWidget(box)
        return box

    def _emit_grid(self) -> None:
        self.grid_changed.emit(self.cell_size.value(), self.offset_x.value(), self.offset_y.value())

    def set_true_scale_available(self, *, available: bool) -> None:
        """Schaltet "Echter Maßstab" frei (nach der Kalibrierung) oder sperrt ihn."""
        if not available:
            self.true_scale_action.setChecked(False)
        self.true_scale_action.setEnabled(available)
        self.true_scale_action.setToolTip(
            TRUE_SCALE_TOOLTIP if available else NOT_CALIBRATED_TOOLTIP
        )
