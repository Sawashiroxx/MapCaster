"""Fläche "Nebel" in der Seitenleiste des DM-Fensters.

Werkzeuge (Pinsel/Rechteck, aufdecken/verdecken), Pinselgröße und
"Alles auf/zu". Die Fläche entscheidet nichts selbst, sie meldet per Signal.
Die Sicherheitsabfrage für "Alles auf/zu" stellt das DM-Fenster.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSlider, QWidget

from mapcaster.application.fog_tools import (
    DEFAULT_BRUSH_RADIUS,
    MAX_BRUSH_RADIUS,
    MIN_BRUSH_RADIUS,
    FogTool,
)
from mapcaster.ui.card import Card

# Werkzeug, kurze Beschriftung, Erklärung (Tooltip), Tastenkürzel
FOG_TOOLS: tuple[tuple[FogTool, str, str, str], ...] = (
    (FogTool.REVEAL_BRUSH, "Pinsel auf", "Mit dem Pinsel aufdecken", "1"),
    (FogTool.HIDE_BRUSH, "Pinsel zu", "Mit dem Pinsel verdecken", "2"),
    (FogTool.REVEAL_RECT, "Rechteck auf", "Rechteck aufziehen und aufdecken", "3"),
    (FogTool.HIDE_RECT, "Rechteck zu", "Rechteck aufziehen und verdecken", "4"),
    (FogTool.OFF, "Pinsel aus", "Kein Nebel-Werkzeug: Die Maus zieht nur Figuren", "5"),
)
# [ und ] ändern den Pinsel um diesen Faktor.
BRUSH_STEP = 1.25
SIGHT_SHORTCUT = "F"
SIGHT_HINT_TEXT = "Keine Figur hat eine Sicht. Figur anklicken, F2, Sicht einstellen."


class FogPanel(Card):
    """Nebel-Werkzeuge.

    Signals:
        tool_selected: Ein Werkzeug wurde gewählt (``FogTool.value``).
        brush_radius_changed: Neuer Pinselradius in Kartenpixeln.
        reveal_all_clicked: "Alles auf" angeklickt (noch nicht bestätigt).
        hide_all_clicked: "Alles zu" angeklickt (noch nicht bestätigt).
        sight_toggled: Nebel um Figuren lichten (``True``) oder nicht.
    """

    tool_selected = Signal(str)
    brush_radius_changed = Signal(int)
    reveal_all_clicked = Signal()
    hide_all_clicked = Signal()
    sight_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; das erste Werkzeug ist gewählt."""
        super().__init__("Nebel", parent)
        self._create_tools()
        self._create_brush_size()
        self._create_all_buttons()
        self._create_sight()

    def _create_tools(self) -> None:
        group = QActionGroup(self)
        group.setExclusive(True)
        grid = QGridLayout()
        grid.setSpacing(6)
        for index, (tool, text, tooltip, shortcut) in enumerate(FOG_TOOLS):
            action = QAction(text, self)
            action.setCheckable(True)
            action.setData(tool.value)
            action.setShortcut(QKeySequence(shortcut))
            action.setToolTip(f"{tooltip} (Taste {shortcut})")
            group.addAction(action)
            grid.addWidget(self.button_for(action), index // 2, index % 2)
        group.actions()[0].setChecked(True)
        group.triggered.connect(lambda action: self.tool_selected.emit(str(action.data())))
        self.tool_actions = group.actions()
        self.body.addLayout(grid)

    def _create_brush_size(self) -> None:
        row = QHBoxLayout()
        row.addWidget(QLabel("Pinselgröße"))
        row.addStretch()
        self.brush_value = QLabel()
        self.brush_value.setObjectName("cardValue")
        row.addWidget(self.brush_value)
        self.body.addLayout(row)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setObjectName("brush_size")
        slider.setRange(MIN_BRUSH_RADIUS, MAX_BRUSH_RADIUS)
        slider.setToolTip("Pinselgröße ( [ kleiner, ] größer )")
        slider.valueChanged.connect(self._on_brush_size)
        slider.setValue(DEFAULT_BRUSH_RADIUS)
        self.body.addWidget(slider)
        self.brush_slider = slider

        smaller = QAction("Pinsel kleiner", self)
        smaller.setShortcut(QKeySequence("["))
        smaller.triggered.connect(lambda: slider.setValue(round(slider.value() / BRUSH_STEP)))
        bigger = QAction("Pinsel größer", self)
        bigger.setShortcut(QKeySequence("]"))
        bigger.triggered.connect(lambda: slider.setValue(round(slider.value() * BRUSH_STEP)))
        # Nur als Tastenkürzel, ohne eigene Schaltfläche.
        self.addAction(smaller)
        self.addAction(bigger)
        self.brush_smaller_action = smaller
        self.brush_bigger_action = bigger

    def _on_brush_size(self, radius: int) -> None:
        self.brush_value.setText(f"{radius} px")
        self.brush_radius_changed.emit(radius)

    def _create_all_buttons(self) -> None:
        reveal_all = QAction("Alles auf", self)
        reveal_all.setToolTip("Ganze Karte für die Spieler aufdecken")
        reveal_all.triggered.connect(self.reveal_all_clicked.emit)
        hide_all = QAction("Alles zu", self)
        hide_all.setToolTip("Ganze Karte wieder verdecken")
        hide_all.triggered.connect(self.hide_all_clicked.emit)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(self.button_for(reveal_all))
        row.addWidget(self.button_for(hide_all))
        self.body.addLayout(row)
        self.reveal_all_action = reveal_all
        self.hide_all_action = hide_all

    def _create_sight(self) -> None:
        self.sight_action = QAction("Sicht der Figuren", self)
        self.sight_action.setCheckable(True)
        self.sight_action.setShortcut(QKeySequence(SIGHT_SHORTCUT))
        self.sight_action.setToolTip(
            "Figuren mit Sichtweite lichten den Nebel um sich, Wände halten die Sicht auf "
            f"(Taste {SIGHT_SHORTCUT})"
        )
        self.sight_action.toggled.connect(self.sight_toggled.emit)
        self.body.addWidget(self.button_for(self.sight_action))
        self.sight_hint = QLabel(SIGHT_HINT_TEXT)
        self.sight_hint.setObjectName("cardHint")
        self.sight_hint.setWordWrap(True)
        self.sight_hint.setVisible(False)
        self.body.addWidget(self.sight_hint)

    def show_sight_hint(self, visible: bool) -> None:
        """Hinweis, wenn keine Figur eine Sichtweite hat."""
        self.sight_hint.setVisible(visible)
