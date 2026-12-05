"""Fläche *Reise*: den gereisten Weg auf der Weltkarte einzeichnen."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QFormLayout, QGridLayout, QLabel, QSpinBox, QWidget

from mapcaster.domain.travel import DEFAULT_HEXES_PER_DAY, MAX_HEXES_PER_DAY
from mapcaster.ui.card import Card

EMPTY_TEXT = "Noch kein Weg. „Weg einzeichnen“, dann Waben anklicken."


class TravelPanel(Card):
    """Weg einzeichnen, Tempo, Schritt zurück, Reise löschen. Nur bei Weltkarten zu sehen.

    Signals:
        tool_toggled: Weg einzeichnen an (``True``) oder aus.
        open_toggled: Ort öffnen an (``True``) oder aus.
        speed_changed: Waben pro Tag.
        step_back_requested: Letzte Wabe weg.
        clear_requested: Ganze Reise weg.
    """

    tool_toggled = Signal(bool)
    open_toggled = Signal(bool)
    speed_changed = Signal(int)
    step_back_requested = Signal()
    clear_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; anfangs ohne Weg."""
        super().__init__("Reise", parent)
        self.info_label = QLabel(EMPTY_TEXT)
        self.info_label.setObjectName("cardHint")
        self.info_label.setWordWrap(True)
        self.body.addWidget(self.info_label)
        self.speed_box = QSpinBox()
        self.speed_box.setRange(1, MAX_HEXES_PER_DAY)
        self.speed_box.setValue(DEFAULT_HEXES_PER_DAY)
        self.speed_box.setSuffix(" Waben")
        self.speed_box.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.speed_box.editingFinished.connect(self.speed_box.clearFocus)
        self.speed_box.setToolTip("Bei 6-Meilen-Waben: 4 = normales Tempo (24 Meilen am Tag)")
        self.speed_box.valueChanged.connect(self.speed_changed.emit)
        form = QFormLayout()
        form.addRow("Pro Tag", self.speed_box)
        self.body.addLayout(form)
        self.tool_action = QAction("Weg einzeichnen", self)
        self.tool_action.setCheckable(True)
        self.tool_action.setToolTip(
            "Waben anklicken, durch die die Gruppe zieht. Die vorletzte nochmal: Schritt zurück"
        )
        self.tool_action.toggled.connect(self.tool_toggled.emit)
        self.open_action = QAction("Ort öffnen", self)
        self.open_action.setCheckable(True)
        self.open_action.setToolTip(
            "Wabe mit verknüpfter Szene anklicken: Die Weltkarte wird gesichert, die Szene öffnet"
        )
        self.open_action.toggled.connect(self.open_toggled.emit)
        # Nur eins von beiden: Die linke Maustaste zeichnet oder öffnet (oder keins).
        group = QActionGroup(self)
        group.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        group.addAction(self.tool_action)
        group.addAction(self.open_action)
        self.back_action = QAction("Schritt zurück", self)
        self.back_action.triggered.connect(self.step_back_requested.emit)
        self.clear_action = QAction("Reise löschen", self)
        self.clear_action.triggered.connect(self.clear_requested.emit)
        grid = QGridLayout()
        grid.setSpacing(6)
        # Untereinander: Nebeneinander wären die Knöpfe breiter als die Seitenleiste.
        actions = (self.tool_action, self.back_action, self.clear_action, self.open_action)
        for row, action in enumerate(actions):
            grid.addWidget(self.button_for(action), row, 0)
        self.body.addLayout(grid)
        self.show_route("", has_route=False)

    def show_route(self, text: str, *, has_route: bool) -> None:
        """Zeigt Länge und Dauer des Wegs."""
        self.info_label.setText(text or EMPTY_TEXT)
        self.back_action.setEnabled(has_route)
        self.clear_action.setEnabled(has_route)

    def show_speed(self, hexes_per_day: int) -> None:
        """Zeigt das Tempo, ohne es neu zu melden."""
        self.speed_box.blockSignals(True)
        try:
            self.speed_box.setValue(hexes_per_day)
        finally:
            self.speed_box.blockSignals(False)

    def release_tool(self) -> None:
        """Schaltet Einzeichnen und Öffnen ab (z. B. wenn ein anderes Werkzeug gewählt wird)."""
        for action in (self.tool_action, self.open_action):
            if action.isChecked():
                action.setChecked(False)


class WorldReturnPanel(Card):
    """Zurück zur Weltkarte, nachdem ein Ort geöffnet wurde.

    Signals:
        return_requested: Zur gesicherten Weltkarte zurück.
    """

    return_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; versteckt, bis ein Ort geöffnet wurde."""
        super().__init__("Weltkarte", parent)
        hint = QLabel("Nebel und Reiseweg der Weltkarte sind gesichert.")
        hint.setObjectName("cardHint")
        hint.setWordWrap(True)
        self.body.addWidget(hint)
        self.return_action = QAction("Zurück zur Weltkarte", self)
        self.return_action.triggered.connect(self.return_requested.emit)
        self.body.addWidget(self.button_for(self.return_action))
        self.setVisible(False)
