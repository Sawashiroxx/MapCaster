"""Grundbaustein der Seitenleiste: eine abgerundete Fläche mit Überschrift.

Aussehen kommt aus dem Theme-Stylesheet (``QFrame#card``,
``QLabel#cardTitle``, ``QToolButton#cardButton``).
"""

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QLabel, QSizePolicy, QToolButton, QVBoxLayout, QWidget

CARD_OBJECT_NAME = "card"
TITLE_OBJECT_NAME = "cardTitle"
BUTTON_OBJECT_NAME = "cardButton"


class Card(QFrame):
    """Fläche mit Überschrift; Inhalt kommt in :attr:`body` (senkrechtes Layout)."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        """Legt Fläche und Überschrift an.

        Args:
            title: Überschrift, wird in Großbuchstaben gezeigt.
            parent: Übergeordnetes Widget.
        """
        super().__init__(parent)
        self.setObjectName(CARD_OBJECT_NAME)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(14, 12, 14, 14)
        self.body.setSpacing(8)
        self.title = QLabel(title.upper())
        self.title.setObjectName(TITLE_OBJECT_NAME)
        self.body.addWidget(self.title)

    def button_for(self, action: QAction) -> QToolButton:
        """Schaltfläche, die eine Aktion zeigt und auslöst (Text, Haken, Tooltip, gesperrt).

        Die Aktion wird außerdem an die Fläche gehängt, damit ihr
        Tastenkürzel im Fenster wirkt.
        """
        self.addAction(action)
        button = QToolButton(self)
        button.setObjectName(BUTTON_OBJECT_NAME)
        button.setDefaultAction(action)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return button
