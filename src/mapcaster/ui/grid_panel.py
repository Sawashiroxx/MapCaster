"""Fläche "Raster" in der Seitenleiste des DM-Fensters.

Raster ein/aus, Feldgröße und Versatz der Karte, echter Maßstab und der
Start der Beamer-Kalibrierung. Die Fläche entscheidet nichts selbst, sie
meldet alles per Signal.
"""

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QWidget

from mapcaster.application.table_view import DEFAULT_CELL_PX
from mapcaster.domain.grid import MAX_CELL_PX, MIN_CELL_PX
from mapcaster.domain.units import Units
from mapcaster.ui.card import Card

GRID_SHORTCUT = "G"
TRUE_SCALE_SHORTCUT = "M"
NOT_CALIBRATED_TOOLTIP = "Erst den Beamer kalibrieren"
NOT_CALIBRATED_TEXT = "Beamer noch nicht kalibriert"
NEED_CALIBRATION_TEXT = (
    "Echter Maßstab braucht erst eine Kalibrierung: eine Linie auf dem Tisch "
    "ausmessen und die Länge eintragen. Dauert eine Minute.\n\nJetzt kalibrieren?"
)


class GridPanel(Card):
    """Raster, Maßstab und Kalibrierung.

    Signals:
        grid_visibility_toggled: Raster ein- (``True``) oder ausgeblendet.
        grid_changed: Feldgröße, Versatz x, Versatz y (Kartenpixel) geändert.
        true_scale_toggled: Echter Maßstab ein (``True``) oder aus.
        calibrate_requested: Der DM will den Beamer kalibrieren.
        calibration_needed: Echter Maßstab gewünscht, aber noch nicht kalibriert.
    """

    grid_visibility_toggled = Signal(bool)
    grid_changed = Signal(float, float, float)
    true_scale_toggled = Signal(bool)
    calibrate_requested = Signal()
    calibration_needed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; echter Maßstab ist gesperrt, bis kalibriert wurde."""
        super().__init__("Raster", parent)
        self._units = Units.METRIC
        self._pixels_per_inch: float | None = None

        self.grid_action = QAction("Raster anzeigen", self)
        self.grid_action.setCheckable(True)
        self.grid_action.setShortcut(QKeySequence(GRID_SHORTCUT))
        self.grid_action.setToolTip(f"Raster ein-/ausblenden (Taste {GRID_SHORTCUT})")
        self.grid_action.toggled.connect(self.grid_visibility_toggled.emit)
        self.body.addWidget(self.button_for(self.grid_action))

        form = QFormLayout()
        form.setSpacing(6)
        self.cell_size = self._spin_box("cell_size", MIN_CELL_PX, MAX_CELL_PX, DEFAULT_CELL_PX)
        self.cell_size.setToolTip("Kartenpixel pro Rasterfeld (steht oft beim Kartenbild)")
        form.addRow("Feldgröße", self.cell_size)
        self.offset_x = self._spin_box("offset_x", 0, MAX_CELL_PX, 0)
        self.offset_x.setPrefix("x ")
        self.offset_x.setToolTip("Raster nach rechts schieben")
        self.offset_y = self._spin_box("offset_y", 0, MAX_CELL_PX, 0)
        self.offset_y.setPrefix("y ")
        self.offset_y.setToolTip("Raster nach unten schieben")
        offsets = QHBoxLayout()
        offsets.setSpacing(6)
        offsets.addWidget(self.offset_x)
        offsets.addWidget(self.offset_y)
        form.addRow("Versatz", offsets)
        self.body.addLayout(form)

        self.true_scale_action = QAction("Echter Maßstab", self)
        self.true_scale_action.setCheckable(True)
        self.true_scale_action.setShortcut(QKeySequence(TRUE_SCALE_SHORTCUT))
        self.true_scale_action.toggled.connect(self.true_scale_toggled.emit)
        self.body.addWidget(self.button_for(self.true_scale_action))
        # Gleiche Taste, solange gesperrt: sonst passiert auf M einfach nichts.
        self.locked_scale_action = QAction("Echter Maßstab (gesperrt)", self)
        self.locked_scale_action.setShortcut(QKeySequence(TRUE_SCALE_SHORTCUT))
        self.locked_scale_action.triggered.connect(self.calibration_needed.emit)
        self.addAction(self.locked_scale_action)

        self.calibrate_action = QAction("Beamer kalibrieren …", self)
        self.calibrate_action.setToolTip(
            "Linie auf dem Tisch ausmessen, damit die Feldgröße stimmt"
        )
        self.calibrate_action.triggered.connect(self.calibrate_requested.emit)
        self.body.addWidget(self.button_for(self.calibrate_action))

        self.calibration_label = QLabel()
        self.calibration_label.setObjectName("cardHint")
        self.calibration_label.setWordWrap(True)
        self.body.addWidget(self.calibration_label)

        self.set_calibration(None)

    def _spin_box(self, name: str, minimum: float, maximum: float, value: float) -> QDoubleSpinBox:
        box = QDoubleSpinBox(self)
        box.setObjectName(name)
        box.setDecimals(1)
        box.setRange(minimum, maximum)
        box.setValue(value)
        box.setSuffix(" px")
        # Ohne Pfeile: tippen, Mausrad oder Pfeiltasten. Spart Platz und das
        # Theme muss keine Pfeil-Grafiken liefern.
        box.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        box.setMinimumWidth(80)
        # Erst melden, wenn der Wert fertig eingetippt ist, nicht bei jeder Ziffer.
        box.setKeyboardTracking(False)
        box.valueChanged.connect(self._emit_grid)
        # Nur per Klick fokussieren und nach Enter wieder loslassen. Sonst
        # landen die Nebel-Tasten 1-4 als Ziffern im Feld statt beim Werkzeug.
        box.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        box.editingFinished.connect(box.clearFocus)
        return box

    def _emit_grid(self) -> None:
        self.grid_changed.emit(self.cell_size.value(), self.offset_x.value(), self.offset_y.value())

    def show_state(
        self, cell_px: float, offset_x: float, offset_y: float, *, visible: bool, true_scale: bool
    ) -> None:
        """Zeigt Werte, die nicht vom Nutzer kamen (z. B. aus einer Szene).

        Meldet dabei nichts zurück, sonst würde jede Anzeige eine neue
        Änderung auslösen.
        """
        widgets = (
            self.cell_size,
            self.offset_x,
            self.offset_y,
            self.grid_action,
            self.true_scale_action,
        )
        for widget in widgets:
            widget.blockSignals(True)
        try:
            self.cell_size.setValue(cell_px)
            self.offset_x.setValue(offset_x)
            self.offset_y.setValue(offset_y)
            self.grid_action.setChecked(visible)
            self.true_scale_action.setChecked(true_scale)
        finally:
            for widget in widgets:
                widget.blockSignals(False)

    def set_calibration(self, pixels_per_inch: float | None) -> None:
        """Zeigt den Stand der Kalibrierung und sperrt oder öffnet "Echter Maßstab".

        Args:
            pixels_per_inch: Beamerpixel pro Zoll oder ``None`` (nicht kalibriert).
        """
        self._pixels_per_inch = pixels_per_inch
        available = pixels_per_inch is not None
        if not available:
            # Ohne Meldung: Der Wunsch bleibt gemerkt, bis wieder kalibriert ist.
            self.true_scale_action.blockSignals(True)
            self.true_scale_action.setChecked(False)
            self.true_scale_action.blockSignals(False)
        self.true_scale_action.setEnabled(available)
        self.locked_scale_action.setEnabled(not available)
        size = self._units.field_on_table
        scale_tooltip = f"1 Rasterfeld = {size} auf dem Tisch (Taste {TRUE_SCALE_SHORTCUT})"
        self.true_scale_action.setToolTip(scale_tooltip if available else NOT_CALIBRATED_TOOLTIP)
        if pixels_per_inch is None:
            self.calibration_label.setText(NOT_CALIBRATED_TEXT)
        else:
            # float(): aus settings.json kann auch eine ganze Zahl kommen.
            value = QLocale().toString(float(pixels_per_inch), "f", 1)
            self.calibration_label.setText(
                f"Kalibriert: 1 Feld ({self._units.field_on_table}) = {value} Beamerpixel"
            )

    def set_units(self, units: Units) -> None:
        """Zeigt die Kalibrierung in anderen Maßeinheiten."""
        self._units = units
        self.set_calibration(self._pixels_per_inch)
