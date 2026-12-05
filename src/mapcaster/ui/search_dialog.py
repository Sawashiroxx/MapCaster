"""Dialoge zum Suchen: Wurf und Radius abfragen, Gefundenes zum Aufdecken anbieten."""

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from mapcaster.application.settings import MAX_SEARCH_RADIUS

# Würfe: W20 plus Bonus; mehr als 50 kommt nicht vor.
MAX_ROLL = 50
DEFAULT_ROLL = 10


class SearchDialog(QDialog):
    """Fragt Wurf und Suchradius ab."""

    def __init__(self, name: str, radius: int, parent: QWidget | None = None) -> None:
        """Baut den Dialog; ``radius`` ist der zuletzt benutzte Radius in Feldern."""
        super().__init__(parent)
        self.setWindowTitle("Suchen")
        self.roll_box = QSpinBox()
        self.roll_box.setRange(1, MAX_ROLL)
        self.roll_box.setValue(DEFAULT_ROLL)
        self.roll_box.setToolTip("Gewürfelte Wahrnehmung oder Nachforschung, z. B. 15")
        self.radius_box = QSpinBox()
        self.radius_box.setRange(1, MAX_SEARCH_RADIUS)
        self.radius_box.setValue(radius)
        self.radius_box.setSuffix(" Felder")
        self.radius_box.setToolTip("So weit um die Figur wird gesucht; gilt auch für passive")
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout(self)
        form.addRow(QLabel(f"{name} sucht. Was wurde gewürfelt?"))
        form.addRow("Wurf", self.roll_box)
        form.addRow("Radius", self.radius_box)
        form.addRow(buttons)
        self.roll_box.selectAll()
        self.roll_box.setFocus()

    def values(self) -> tuple[int, int]:
        """(Wurf, Radius in Feldern)."""
        return self.roll_box.value(), self.radius_box.value()


class RevealDialog(QDialog):
    """Zeigt, was gefunden werden kann; abgehakte Einträge werden aufgedeckt."""

    def __init__(
        self, text: str, rows: Sequence[tuple[int, str]], parent: QWidget | None = None
    ) -> None:
        """Baut den Dialog; ``rows`` sind (Token-Nummer, Text), alle vorab abgehakt."""
        super().__init__(parent)
        self.setWindowTitle("Gefunden")
        label = QLabel(text)
        label.setWordWrap(True)
        self.found_list = QListWidget()
        for token_id, row in rows:
            item = QListWidgetItem(row)
            item.setData(Qt.ItemDataRole.UserRole, token_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.found_list.addItem(item)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Aufdecken")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(label)
        layout.addWidget(self.found_list)
        layout.addWidget(buttons)

    def chosen(self) -> tuple[int, ...]:
        """Nummern der abgehakten Einträge."""
        items = (self.found_list.item(i) for i in range(self.found_list.count()))
        return tuple(
            int(item.data(Qt.ItemDataRole.UserRole))
            for item in items
            if item.checkState() == Qt.CheckState.Checked
        )
