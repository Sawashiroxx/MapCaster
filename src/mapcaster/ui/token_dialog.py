"""Dialog zum Ändern einer Figur auf der Karte: Name, Größe, Farbe, Sichtweite."""

from dataclasses import dataclass

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QWidget,
)

from mapcaster.domain.token import MAX_NAME_LENGTH, Token
from mapcaster.domain.units import Units
from mapcaster.ui.token_panel import (
    LIGHT_TOOLTIP,
    SIGHT_TOOLTIP,
    TOKEN_COLOR_CHOICES,
    TOKEN_SIZE_CHOICES,
    ReachBox,
    color_icon,
)


@dataclass(frozen=True, slots=True)
class TokenValues:
    """Was sich an einer Figur ändern lässt.

    Attributes:
        name: Anzeigename.
        size: Größe in Rasterfeldern.
        color: Farbe ``#rrggbb``.
        sight: Sichtweite in Feldern; 0 = lichtet keinen Nebel.
        light: Leuchtweite in Feldern; 0 = trägt kein Licht.
    """

    name: str
    size: float
    color: str
    sight: int = 0
    light: int = 0


class TokenDialog(QDialog):
    """Fragt Name, Größe, Farbe und Sichtweite ab, vorbelegt mit den jetzigen Werten."""

    def __init__(
        self, token: Token, parent: QWidget | None = None, units: Units = Units.METRIC
    ) -> None:
        """Baut den Dialog für eine Figur."""
        super().__init__(parent)
        self.setWindowTitle(f"{token.kind.label} ändern")
        self.name_edit = QLineEdit(token.name)
        self.name_edit.setMaxLength(MAX_NAME_LENGTH)
        self.name_edit.selectAll()
        self.size_box = QComboBox()
        for text, size in TOKEN_SIZE_CHOICES:
            self.size_box.addItem(text, size)
        self.size_box.setCurrentIndex(self.size_box.findData(token.size))
        self.color_box = QComboBox()
        for text, color in TOKEN_COLOR_CHOICES:
            self.color_box.addItem(color_icon(color), text, color)
        if self.color_box.findData(token.color) < 0:
            # Eigene Farbe aus einer Vorlage bleibt wählbar.
            self.color_box.addItem(color_icon(token.color), token.color, token.color)
        self.color_box.setCurrentIndex(self.color_box.findData(token.color))

        self.sight_box = ReachBox(token.sight, units, SIGHT_TOOLTIP)
        self.light_box = ReachBox(token.light, units, LIGHT_TOOLTIP)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.name_edit.textChanged.connect(self._check_name)
        form = QFormLayout(self)
        form.addRow("Name", self.name_edit)
        form.addRow("Größe", self.size_box)
        form.addRow("Farbe", self.color_box)
        form.addRow("Sicht", self.sight_box)
        form.addRow("Licht", self.light_box)
        form.addRow(self.buttons)

    def values(self) -> TokenValues:
        """Die eingestellten Werte."""
        return TokenValues(
            self.name_edit.text().strip(),
            float(self.size_box.currentData()),
            str(self.color_box.currentData()),
            self.sight_box.value(),
            self.light_box.value(),
        )

    def _check_name(self, text: str) -> None:
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(bool(text.strip()))
