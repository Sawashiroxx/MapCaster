"""Dialog: schwarzer Rand am Tisch, je Seite in cm (bzw. Zoll)."""

from collections.abc import Sequence

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from mapcaster.application.display_profile import MAX_MARGIN_CM, NO_MARGINS
from mapcaster.domain.units import Units

SIDES = ("Oben", "Rechts", "Unten", "Links")
HINT_TEXT = (
    "Auf dem Tisch zeigt ein weißer Rahmen, wo das Bild endet. Außerhalb bleibt es "
    "schwarz, z. B. unter dem Tischrahmen. Das Bild wird nicht gestaucht: "
    "Die Kalibrierung bleibt gültig."
)


class MarginDialog(QDialog):
    """Rand je Seite; jede Änderung ist sofort auf dem Tisch zu sehen.

    Signals:
        changed: Neue Ränder in cm (oben, rechts, unten, links).
    """

    changed = Signal(tuple)

    def __init__(
        self, margins_cm: Sequence[float], units: Units, parent: QWidget | None = None
    ) -> None:
        """Baut den Dialog mit den jetzigen Rändern."""
        super().__init__(parent)
        self.setWindowTitle("Rand am Tisch")
        self._units = units
        hint = QLabel(HINT_TEXT)
        hint.setWordWrap(True)
        form = QFormLayout(self)
        form.addRow(hint)
        self.boxes: list[QDoubleSpinBox] = []
        for side, value in zip(SIDES, margins_cm, strict=True):
            box = QDoubleSpinBox()
            box.setDecimals(1)
            box.setSingleStep(0.5)
            box.setRange(0.0, units.from_cm(MAX_MARGIN_CM))
            box.setSuffix(f" {units.short_name}")
            box.setValue(units.from_cm(value))
            box.valueChanged.connect(self._emit)
            form.addRow(side, box)
            self.boxes.append(box)
        reset = QPushButton("Kein Rand")
        reset.clicked.connect(self._reset)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.addButton(reset, QDialogButtonBox.ButtonRole.ResetRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def margins_cm(self) -> tuple[float, float, float, float]:
        """Eingestellte Ränder in cm (oben, rechts, unten, links)."""
        top, right, bottom, left = (round(self._units.to_cm(b.value()), 2) for b in self.boxes)
        return top, right, bottom, left

    def _emit(self) -> None:
        self.changed.emit(self.margins_cm())

    def _reset(self) -> None:
        for box, value in zip(self.boxes, NO_MARGINS, strict=True):
            box.setValue(value)
