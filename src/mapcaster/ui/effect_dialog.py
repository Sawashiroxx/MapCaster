"""Dialog: Rundenzähler an eine Figur hängen (Name und Runden)."""

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QWidget,
)

from mapcaster.domain.effects import MAX_EFFECT_NAME, MAX_EFFECT_ROUNDS

# Häufige Effekte zum Auswählen; eigene Namen lassen sich tippen.
SUGGESTIONS = ("Gift", "Konzentration", "Segen", "Verlangsamt", "Brennt", "Betäubt", "Unsichtbar")
DEFAULT_ROUNDS = 10


class EffectDialog(QDialog):
    """Name und Dauer in Runden; 1 Minute in D&D sind 10 Runden."""

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        """Baut den Dialog für eine Figur."""
        super().__init__(parent)
        self.setWindowTitle("Effekt")
        self.name_box = QComboBox()
        self.name_box.setEditable(True)
        self.name_box.addItems(SUGGESTIONS)
        line = self.name_box.lineEdit()
        if line is not None:
            line.setMaxLength(MAX_EFFECT_NAME)
        self.rounds_box = QSpinBox()
        self.rounds_box.setRange(1, MAX_EFFECT_ROUNDS)
        self.rounds_box.setValue(DEFAULT_ROUNDS)
        self.rounds_box.setSuffix(" Runden")
        self.rounds_box.setToolTip("1 Minute = 10 Runden")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow(QLabel(f"Effekt an {name}:"))
        form.addRow("Was", self.name_box)
        form.addRow("Dauer", self.rounds_box)
        form.addRow(buttons)

    def values(self) -> tuple[str, int]:
        """(Name, Runden)."""
        return self.name_box.currentText().strip(), self.rounds_box.value()
