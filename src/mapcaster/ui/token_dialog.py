"""Dialog zum Ändern einer Figur auf der Karte: Name, Größe, Farbe, Sichtweite."""

from dataclasses import dataclass

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QWidget,
)

from mapcaster.domain.token import (
    MAX_DC,
    MAX_NAME_LENGTH,
    TRAP_LENGTHS,
    Token,
    TokenIcon,
    TokenKind,
)
from mapcaster.domain.units import Units
from mapcaster.ui.token_panel import (
    LIGHT_TOOLTIP,
    SIGHT_TOOLTIP,
    TOKEN_COLOR_CHOICES,
    TOKEN_SIZE_CHOICES,
    ReachBox,
    color_icon,
    hp_box,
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
        icon: Bild im Objekt.
        hp: Aktuelle Trefferpunkte.
        hp_max: Höchste Trefferpunkte; 0 = ohne TP.
        dc: SG zum Entdecken; 0 = keiner.
        perception: Passive Wahrnehmung; 0 = keine.
        length: Länge der Fallenfläche in Feldern; 0 = wie die Größe.
    """

    name: str
    size: float
    color: str
    sight: int = 0
    light: int = 0
    icon: TokenIcon = TokenIcon.NONE
    hp: int = 0
    hp_max: int = 0
    dc: int = 0
    perception: int = 0
    length: float = 0.0


DC_TOOLTIP = "SG zum Entdecken, z. B. 15. Beim Suchen (I) zählt er; leer = keiner"
PERCEPTION_TOOLTIP = (
    "Passive Wahrnehmung, z. B. 13. Kommt die Figur einer versteckten Falle nahe,\n"
    "deren SG nicht höher ist, bekommst du am Laptop einen Hinweis; leer = aus"
)


def dc_box(value: int, tooltip: str) -> QSpinBox:
    """Eingabe für SG oder passive Wahrnehmung; 0 zeigt einen Strich (keiner)."""
    box = QSpinBox()
    box.setRange(0, MAX_DC)
    box.setSpecialValueText(chr(0x2013))
    box.setToolTip(tooltip)
    box.setValue(value)
    return box


def length_box(value: float) -> QComboBox:
    """Auswahl der Länge einer Fallenfläche ("wie die Größe" oder Felder)."""
    box = QComboBox()
    for length in TRAP_LENGTHS:
        box.addItem("wie die Größe" if not length else f"{length:g} Felder", length)
    box.setCurrentIndex(box.findData(value))
    box.setToolTip("Für Gänge: z. B. Größe 2 Felder, Länge 4 Felder")
    return box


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
        self.hp_max_box = hp_box(token.hp_max)
        self.hp_box = hp_box(token.hp)
        # Jetzt: 0 heißt "am Boden", kein Strich wie bei "ohne TP".
        self.hp_box.setSpecialValueText("")
        self._had_hp = token.hp_max > 0
        self.dc_box = dc_box(token.dc, DC_TOOLTIP)
        self.perception_box = dc_box(token.perception, PERCEPTION_TOOLTIP)
        self.length_box = length_box(token.length)
        self.icon_box = QComboBox()
        for icon in TokenIcon:
            self.icon_box.addItem(icon.label, icon.value)
        self.icon_box.setCurrentIndex(self.icon_box.findData(token.icon.value))
        self.icon_box.setToolTip("Bild im Zeichen, damit du am Tisch siehst, was es ist")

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
        form.addRow("TP höchstens", self.hp_max_box)
        form.addRow("TP jetzt", self.hp_box)
        # Bilder gibt es für Merkzeichen; Figuren und Monster tragen ihr Kürzel.
        if token.kind in {TokenKind.TRAP, TokenKind.PUZZLE}:
            form.addRow("Bild", self.icon_box)
            form.addRow("SG Entdecken", self.dc_box)
        if token.kind is TokenKind.TRAP:
            form.addRow("Länge", self.length_box)
        else:
            form.addRow("Passive Wahrnehmung", self.perception_box)
        form.addRow(self.buttons)

    def values(self) -> TokenValues:
        """Die eingestellten Werte."""
        return TokenValues(
            self.name_edit.text().strip(),
            float(self.size_box.currentData()),
            str(self.color_box.currentData()),
            self.sight_box.value(),
            self.light_box.value(),
            TokenIcon(str(self.icon_box.currentData())),
            self._current_hp(),
            self.hp_max_box.value(),
            self.dc_box.value(),
            self.perception_box.value(),
            float(self.length_box.currentData()),
        )

    def _current_hp(self) -> int:
        """Jetzt nie über dem Höchstwert.

        Bekommt ein Objekt erstmals TP und steht bei "jetzt" nichts, ist es
        voll. Hatte es schon TP, bleibt 0 eine 0: Ein totes Monster wird beim
        Umbenennen nicht wieder lebendig.
        """
        hp, hp_max = self.hp_box.value(), self.hp_max_box.value()
        if hp == 0 and not self._had_hp:
            return hp_max
        return min(hp, hp_max)

    def _check_name(self, text: str) -> None:
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(bool(text.strip()))
