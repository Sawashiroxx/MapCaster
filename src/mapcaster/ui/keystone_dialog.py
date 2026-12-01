"""Dialog für die 4-Ecken-Entzerrung: Ecke wählen, mit den Pfeiltasten schieben."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from mapcaster.domain.keystone import Corner, Keystone

# Schrittweite als Anteil des Bildschirms: fein etwa 2 Pixel bei Full-HD, grob 20.
FINE_STEP = 0.001
COARSE_STEP = 0.01
HINT_TEXT = (
    "Auf dem Tisch ist ein Gitter zu sehen. Wähle eine Ecke und schiebe sie mit den\n"
    "Pfeiltasten, bis das Gitter auf dem Tisch rechteckig ist. Mit Umschalt geht es schneller.\n"
    "Danach den Tisch neu kalibrieren."
)
DIRECTIONS = {
    Qt.Key.Key_Left: (-1, 0),
    Qt.Key.Key_Right: (1, 0),
    Qt.Key.Key_Up: (0, -1),
    Qt.Key.Key_Down: (0, 1),
}
# Wo die Knöpfe der Ecken liegen (Zeile, Spalte).
PLACES = {
    Corner.TOP_LEFT: (0, 0),
    Corner.TOP_RIGHT: (0, 1),
    Corner.BOTTOM_RIGHT: (1, 1),
    Corner.BOTTOM_LEFT: (1, 0),
}


class KeystoneDialog(QDialog):
    """Schiebt die Ecken; das Bild auf dem Tisch folgt sofort.

    Signals:
        changed: Neue Lage der Ecken (:class:`Keystone`).
    """

    changed = Signal(object)

    def __init__(self, keystone: Keystone, parent: QWidget | None = None) -> None:
        """Startet mit der gespeicherten Lage."""
        super().__init__(parent)
        self.setWindowTitle("Ecken anpassen")
        self._keystone = keystone
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(HINT_TEXT))
        grid = QGridLayout()
        self._group = QButtonGroup(self)
        self.corner_buttons: dict[Corner, QPushButton] = {}
        for corner, (row, column) in PLACES.items():
            button = QPushButton(corner.label)
            button.setCheckable(True)
            # Sonst wanderten die Pfeiltasten durch die Knöpfe.
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setAutoDefault(False)
            self._group.addButton(button, int(corner))
            self.corner_buttons[corner] = button
            grid.addWidget(button, row, column)
        self.corner_buttons[Corner.TOP_LEFT].setChecked(True)
        layout.addLayout(grid)
        self.reset_button = QPushButton("Zurücksetzen")
        self.reset_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.reset_button.setAutoDefault(False)
        self.reset_button.clicked.connect(lambda: self._set(Keystone()))
        layout.addWidget(self.reset_button)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        for dialog_button in buttons.buttons():
            dialog_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def keystone(self) -> Keystone:
        """Die eingestellte Lage."""
        return self._keystone

    @property
    def corner(self) -> Corner:
        """Die gewählte Ecke."""
        return Corner(self._group.checkedId())

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Name von Qt
        """Pfeiltasten schieben die gewählte Ecke."""
        direction = DIRECTIONS.get(Qt.Key(event.key()))
        if direction is None:
            super().keyPressEvent(event)
            return
        fast = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        step = COARSE_STEP if fast else FINE_STEP
        self._set(self._keystone.moved(self.corner, direction[0] * step, direction[1] * step))

    def _set(self, keystone: Keystone) -> None:
        if keystone != self._keystone:
            self._keystone = keystone
            self.changed.emit(keystone)
