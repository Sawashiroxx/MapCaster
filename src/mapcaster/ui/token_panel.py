"""Fläche "Figuren" in der Seitenleiste des DM-Fensters.

Neue Figuren anlegen (Name, Größe, Farbe) und die ausgewählte Figur
verstecken oder entfernen. Verschoben wird direkt auf der Karte. Die Fläche
entscheidet nichts selbst, sie meldet per Signal.
"""

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QLineEdit, QWidget

from mapcaster.domain.token import MAX_NAME_LENGTH, Token, next_name
from mapcaster.ui.card import Card

# (Anzeige, Felder) in der Reihenfolge der D&D-Größenklassen.
TOKEN_SIZE_CHOICES: tuple[tuple[str, float], ...] = (
    ("Winzig (½ Feld)", 0.5),
    ("Mittel (1 Feld)", 1.0),
    ("Groß (2 x 2)", 2.0),
    ("Riesig (3 x 3)", 3.0),
    ("Gigantisch (4 x 4)", 4.0),
)
# Kräftige Farben, die auf dunklen und hellen Karten auffallen.
TOKEN_COLOR_CHOICES: tuple[tuple[str, str], ...] = (
    ("Rot", "#c0392b"),
    ("Blau", "#2e6fd8"),
    ("Grün", "#1e9e57"),
    ("Gelb", "#d4a017"),
    ("Lila", "#8e44ad"),
    ("Grau", "#6b7280"),
)
DEFAULT_TOKEN_NAME = "Held 1"
REMOVE_SHORTCUT = "Del"
HIDE_SHORTCUT = "H"
NO_SELECTION_TEXT = "Keine Figur ausgewählt. Klicke eine auf der Karte an."


def _color_icon(color: str) -> QIcon:
    pixmap = QPixmap(14, 14)
    pixmap.fill(QColor(color))
    return QIcon(pixmap)


class TokenPanel(Card):
    """Figuren anlegen und die ausgewählte Figur bearbeiten.

    Signals:
        add_requested: Neue Figur mit Name, Größe (Felder) und Farbe (``#rrggbb``).
        hide_toggled: Ausgewählte Figur vor den Spielern verstecken (``True``) oder zeigen.
        remove_requested: Ausgewählte Figur entfernen.
    """

    add_requested = Signal(str, float, str)
    hide_toggled = Signal(bool)
    remove_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; ohne Auswahl sind Verstecken und Entfernen gesperrt."""
        super().__init__("Figuren", parent)
        form = QFormLayout()
        form.setSpacing(6)
        self.name_edit = QLineEdit(DEFAULT_TOKEN_NAME)
        self.name_edit.setObjectName("token_name")
        self.name_edit.setMaxLength(MAX_NAME_LENGTH)
        self.name_edit.setPlaceholderText("z. B. Goblin 1")
        # Enter im Namensfeld setzt die Figur; danach gehen Tasten wieder an die Karte.
        self.name_edit.returnPressed.connect(self._request_add)
        form.addRow("Name", self.name_edit)

        self.size_box = QComboBox()
        self.size_box.setObjectName("token_size")
        for text, size in TOKEN_SIZE_CHOICES:
            self.size_box.addItem(text, size)
        self.size_box.setCurrentIndex(1)
        form.addRow("Größe", self.size_box)

        self.color_box = QComboBox()
        self.color_box.setObjectName("token_color")
        for text, color in TOKEN_COLOR_CHOICES:
            self.color_box.addItem(_color_icon(color), text, color)
        form.addRow("Farbe", self.color_box)
        self.body.addLayout(form)

        self.add_action = QAction("Figur setzen", self)
        self.add_action.setToolTip("Setzt die Figur in die Mitte des Beamer-Bilds")
        self.add_action.triggered.connect(self._request_add)
        self.body.addWidget(self.button_for(self.add_action))

        self.selection_label = QLabel(NO_SELECTION_TEXT)
        self.selection_label.setObjectName("cardHint")
        self.selection_label.setWordWrap(True)
        self.body.addWidget(self.selection_label)

        self.hide_action = QAction("Vor Spielern verstecken", self)
        self.hide_action.setCheckable(True)
        self.hide_action.setShortcut(QKeySequence(HIDE_SHORTCUT))
        self.hide_action.setToolTip(f"Spieler sehen die Figur nicht (Taste {HIDE_SHORTCUT})")
        self.hide_action.toggled.connect(self.hide_toggled.emit)
        self.remove_action = QAction("Entfernen", self)
        self.remove_action.setShortcut(QKeySequence(REMOVE_SHORTCUT))
        self.remove_action.setToolTip("Figur von der Karte nehmen (Entf)")
        self.remove_action.triggered.connect(self.remove_requested.emit)
        self.body.addWidget(self.button_for(self.hide_action))
        self.body.addWidget(self.button_for(self.remove_action))
        self.show_selection(None)

    def _request_add(self) -> None:
        name = self.name_edit.text().strip() or DEFAULT_TOKEN_NAME
        self.add_requested.emit(
            name, float(self.size_box.currentData()), str(self.color_box.currentData())
        )
        # Für die nächste Figur gleich weiterzählen: "Goblin 1" -> "Goblin 2".
        self.name_edit.setText(next_name(name))
        self.name_edit.clearFocus()

    def show_selection(self, token: Token | None) -> None:
        """Zeigt die ausgewählte Figur, ohne dabei Signale auszulösen."""
        self.hide_action.blockSignals(True)
        try:
            self.hide_action.setChecked(token is not None and token.hidden)
        finally:
            self.hide_action.blockSignals(False)
        self.hide_action.setEnabled(token is not None)
        self.remove_action.setEnabled(token is not None)
        if token is None:
            self.selection_label.setText(NO_SELECTION_TEXT)
        else:
            state = "versteckt" if token.hidden else "für Spieler sichtbar"
            self.selection_label.setText(f"Ausgewählt: {token.name} ({state})")
