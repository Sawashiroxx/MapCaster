"""Fläche "Kampf" in der Seitenleiste: Messen und Flächen für Zauber.

Anfangs ausgeblendet (*Ansicht → Kampf-Werkzeuge*). Die Fläche entscheidet
nichts selbst, sie meldet per Signal.
"""

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QGridLayout, QWidget

from mapcaster.domain.area import AreaShape
from mapcaster.ui.card import Card

# Form -> Taste und Erklärung.
AREA_TOOLS: tuple[tuple[AreaShape, str, str], ...] = (
    (AreaShape.MEASURE, "A", "Ziehen misst die Entfernung, auch auf dem Tisch zu sehen"),
    (AreaShape.CIRCLE, "K", "Vom Mittelpunkt aus ziehen"),
    (AreaShape.CONE, "", "Von der Spitze aus ziehen"),
    (AreaShape.LINE, "", "Vom Anfang aus ziehen, 1 Feld breit"),
    (AreaShape.CUBE, "", "Von der Mitte einer Seite aus ziehen"),
)


class CombatPanel(Card):
    """Werkzeuge für den Kampf.

    Signals:
        tool_changed: Gewählte Form (``AreaShape.value``) oder ``""`` (keine).
        remove_last_requested: Letzte Fläche wegnehmen.
        clear_requested: Alle Flächen wegnehmen.
    """

    tool_changed = Signal(str)
    remove_last_requested = Signal()
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; anfangs ist kein Werkzeug aktiv."""
        super().__init__("Kampf", parent)
        self._group = QActionGroup(self)
        self._group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        grid = QGridLayout()
        grid.setSpacing(6)
        self.tool_actions: dict[AreaShape, QAction] = {}
        for index, (shape, shortcut, tooltip) in enumerate(AREA_TOOLS):
            action = QAction(shape.label, self)
            action.setCheckable(True)
            action.setData(shape.value)
            if shortcut:
                action.setShortcut(QKeySequence(shortcut))
            hint = f" (Taste {shortcut}, nochmal: aus)" if shortcut else ""
            action.setToolTip(tooltip + hint)
            self._group.addAction(action)
            self.tool_actions[shape] = action
            grid.addWidget(self.button_for(action), index // 2, index % 2)
        self._group.triggered.connect(lambda _action: self.tool_changed.emit(self.current_tool))

        self.remove_action = QAction("Letzte weg", self)
        self.remove_action.setToolTip("Letzte Fläche wegnehmen (Strg+Z bei Kampf-Werkzeug)")
        self.remove_action.triggered.connect(self.remove_last_requested.emit)
        self.clear_action = QAction("Alle weg", self)
        self.clear_action.setToolTip("Alle Flächen wegnehmen")
        self.clear_action.triggered.connect(self.clear_requested.emit)
        grid.addWidget(self.button_for(self.remove_action), 3, 0)
        grid.addWidget(self.button_for(self.clear_action), 3, 1)
        self.body.addLayout(grid)
        self.show_count(0)

    @property
    def current_tool(self) -> str:
        """Aktive Form oder ``""``."""
        checked = self._group.checkedAction()
        return "" if checked is None else str(checked.data())

    def release_tool(self) -> None:
        """Schaltet das Werkzeug ab (z. B. wenn ein anderes gewählt wird)."""
        checked = self._group.checkedAction()
        if checked is not None:
            checked.setChecked(False)
            self.tool_changed.emit("")

    def show_count(self, count: int) -> None:
        """Sperrt die Knöpfe zum Wegnehmen, wenn keine Fläche liegt."""
        self.remove_action.setEnabled(count > 0)
        self.clear_action.setEnabled(count > 0)
