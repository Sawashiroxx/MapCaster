"""Dialog für die Zustände einer Figur (vergiftet, liegend, tot ...)."""

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QVBoxLayout,
    QWidget,
)

from mapcaster.domain.token import Condition, Token

COLUMNS = 2


class ConditionDialog(QDialog):
    """Ein Kästchen je Zustand, vorbelegt mit den jetzigen."""

    def __init__(self, token: Token, parent: QWidget | None = None) -> None:
        """Baut den Dialog für eine Figur."""
        super().__init__(parent)
        self.setWindowTitle(f"Zustände: {token.name}")
        layout = QVBoxLayout(self)
        grid = QGridLayout()
        self.boxes: dict[Condition, QCheckBox] = {}
        for index, condition in enumerate(Condition):
            box = QCheckBox(condition.label)
            box.setChecked(condition in token.conditions)
            self.boxes[condition] = box
            grid.addWidget(box, index // COLUMNS, index % COLUMNS)
        layout.addLayout(grid)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def conditions(self) -> tuple[Condition, ...]:
        """Die angehakten Zustände."""
        return tuple(condition for condition, box in self.boxes.items() if box.isChecked())
