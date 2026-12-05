"""Fläche *Bemerkt*: Hinweis der passiven Wahrnehmung, ganz oben in der Seitenleiste."""

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from mapcaster.ui.card import Card


class NoticePanel(Card):
    """Zeigt, was eine Figur bemerken könnte. Nur am Laptop; aufdecken entscheidest du.

    Signals:
        reveal_requested: Die bemerkten Objekte den Spielern zeigen.
        dismissed: Hinweis weg, nichts aufdecken.
    """

    reveal_requested = Signal()
    dismissed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; sie ist versteckt, bis es etwas zu melden gibt."""
        super().__init__("Bemerkt", parent)
        self.text_label = QLabel()
        self.text_label.setWordWrap(True)
        self.body.addWidget(self.text_label)
        self.reveal_action = QAction("Aufdecken", self)
        self.reveal_action.setToolTip("Die bemerkten Objekte den Spielern zeigen")
        self.reveal_action.triggered.connect(self.reveal_requested.emit)
        self.dismiss_action = QAction("Ignorieren", self)
        self.dismiss_action.setToolTip("Hinweis ausblenden, nichts aufdecken")
        self.dismiss_action.triggered.connect(self._dismiss)
        row = QGridLayout()
        row.setSpacing(6)
        row.addWidget(self.button_for(self.reveal_action), 0, 0)
        row.addWidget(self.button_for(self.dismiss_action), 0, 1)
        self.body.addLayout(row)
        self.show_notice(None)

    def show_notice(self, text: str | None) -> None:
        """Zeigt einen Hinweis oder blendet die Fläche aus."""
        shown = text is not None
        self.text_label.setText(text or "")
        self.reveal_action.setEnabled(shown)
        self.dismiss_action.setEnabled(shown)
        self.setVisible(shown)

    @property
    def shown(self) -> bool:
        """Ob gerade ein Hinweis ansteht."""
        return self.reveal_action.isEnabled()

    def _dismiss(self) -> None:
        self.show_notice(None)
        self.dismissed.emit()
