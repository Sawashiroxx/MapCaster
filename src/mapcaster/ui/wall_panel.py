"""Fläche "Wände" in der Seitenleiste des DM-Fensters.

Wände nachzeichnen und löschen. Die Spieler sehen Wände nie; sie sind die
Grundlage für Sicht und Licht. Die Fläche entscheidet nichts selbst, sie
meldet per Signal.
"""

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from mapcaster.ui.card import Card
from mapcaster.ui.map_view import (
    WALL_DOOR,
    WALL_DRAW,
    WALL_DRAW_DOOR,
    WALL_ERASE,
    WALL_LOCK,
    WALL_SECRET,
)

DRAW_SHORTCUT = "W"
ERASE_SHORTCUT = "E"
DOOR_SHORTCUT = "T"
LOCK_SHORTCUT = "L"
DRAW_DOOR_SHORTCUT = "D"
SECRET_SHORTCUT = "S"
HINT_TEXT = (
    "Ziehen zeichnet eine Wand. Mit eingeblendetem Raster rasten die Enden "
    "an den Linien ein. Spieler sehen Wände nicht."
)


class WallPanel(Card):
    """Wand-Werkzeuge.

    Signals:
        tool_changed: ``"draw"``, ``"draw_door"``, ``"erase"``, ``"door"``, ``"lock"``,
            ``"secret"`` oder ``""`` (keins).
        undo_requested: Letzte Änderung an Wänden oder Türen zurücknehmen.
        clear_requested: Alle Wände löschen (schon bestätigt).
        visibility_toggled: Wände im DM-Fenster zeigen (``True``) oder ausblenden.
    """

    tool_changed = Signal(str)
    undo_requested = Signal()
    clear_requested = Signal()
    visibility_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; anfangs ist kein Wand-Werkzeug aktiv."""
        super().__init__("Wände", parent)
        self._group = QActionGroup(self)
        # Höchstens ein Werkzeug, aber auch keins: Dann wirken Nebel und Figuren.
        self._group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.draw_action = self._tool("Wand ziehen", WALL_DRAW, DRAW_SHORTCUT)
        self.erase_action = self._tool("Wand löschen", WALL_ERASE, ERASE_SHORTCUT)
        self.door_action = self._tool("Tür auf/zu", WALL_DOOR, DOOR_SHORTCUT)
        self.door_action.setToolTip(
            f"Tür anklicken: öffnen oder schließen (Taste {DOOR_SHORTCUT}, nochmal: aus)"
        )
        self.lock_action = self._tool("Schloss", WALL_LOCK, LOCK_SHORTCUT)
        self.lock_action.setToolTip(
            f"Tür anklicken: verschließen oder aufschließen (Taste {LOCK_SHORTCUT}, nochmal: aus)"
        )
        self.draw_door_action = self._tool("Tür ziehen", WALL_DRAW_DOOR, DRAW_DOOR_SHORTCUT)
        self.draw_door_action.setToolTip(
            "Ziehen zeichnet eine Tür und schneidet sie in die Wand darunter "
            f"(Taste {DRAW_DOOR_SHORTCUT}, nochmal: aus)"
        )
        self.secret_action = self._tool("Geheimtür", WALL_SECRET, SECRET_SHORTCUT)
        self.secret_action.setToolTip(
            "Tür anklicken: Spieler sehen sie erst, wenn sie aufgeht "
            f"(Taste {SECRET_SHORTCUT}, nochmal: aus)"
        )
        self._group.triggered.connect(self._on_tool)

        self.undo_action = QAction("Rückgängig", self)
        # Strg+Z liegt im Menü "Bearbeiten" und trifft beim Wand-Werkzeug die Wände.
        self.undo_action.setToolTip("Letzte Wand- oder Türänderung zurücknehmen (Strg+Z)")
        self.undo_action.triggered.connect(self.undo_requested.emit)
        self.clear_action = QAction("Alle löschen", self)
        self.clear_action.setToolTip("Alle Wände dieser Karte entfernen")
        self.visible_action = QAction("Wände anzeigen", self)
        self.visible_action.setCheckable(True)
        self.visible_action.setChecked(True)
        self.visible_action.toggled.connect(self.visibility_toggled.emit)

        grid = QGridLayout()
        grid.setSpacing(6)
        actions = (
            self.draw_action,
            self.draw_door_action,
            self.door_action,
            self.lock_action,
            self.secret_action,
            self.erase_action,
            self.undo_action,
            self.clear_action,
        )
        for index, action in enumerate(actions):
            grid.addWidget(self.button_for(action), index // 2, index % 2)
        self.body.addLayout(grid)
        self.body.addWidget(self.button_for(self.visible_action))

        self.count_label = QLabel()
        self.count_label.setObjectName("cardHint")
        self.count_label.setWordWrap(True)
        self.body.addWidget(self.count_label)
        self.show_count(0, can_undo=False)

    def _tool(self, text: str, tool: str, shortcut: str) -> QAction:
        action = QAction(text, self)
        action.setCheckable(True)
        action.setData(tool)
        action.setShortcut(QKeySequence(shortcut))
        action.setToolTip(f"{HINT_TEXT} (Taste {shortcut}, nochmal: aus)")
        self._group.addAction(action)
        return action

    def _on_tool(self, _action: QAction) -> None:
        self.tool_changed.emit(self.current_tool)

    @property
    def current_tool(self) -> str:
        """Aktives Werkzeug oder ``""``."""
        checked = self._group.checkedAction()
        return "" if checked is None else str(checked.data())

    def release_tool(self) -> None:
        """Schaltet das Wand-Werkzeug ab (z. B. wenn ein Nebel-Werkzeug gewählt wird)."""
        checked = self._group.checkedAction()
        if checked is not None:
            checked.setChecked(False)
            self.tool_changed.emit("")

    def show_count(self, count: int, *, can_undo: bool) -> None:
        """Zeigt, wie viele Wände die Karte hat und ob es etwas zurückzunehmen gibt."""
        self.count_label.setText(f"{count} Wände auf dieser Karte" if count else "Noch keine Wände")
        self.undo_action.setEnabled(can_undo)
        self.clear_action.setEnabled(count > 0)
