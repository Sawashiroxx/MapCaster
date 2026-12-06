"""Fläche "Initiative" in der Seitenleiste: wer im Kampf dran ist.

Erscheint mit den Kampf-Werkzeugen. Die Fläche entscheidet nichts selbst,
sie meldet per Signal.
"""

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QAction, QKeyEvent, QKeySequence
from PySide6.QtWidgets import QGridLayout, QLabel, QListWidget, QListWidgetItem, QWidget

from mapcaster.ui.card import Card

NEXT_SHORTCUT = "N"
PREVIOUS_SHORTCUT = "Shift+N"
EMPTY_TEXT = "Kein Kampf. Figur auf der Karte anklicken, dann „Aufnehmen …“."
LIST_ROWS = 8
ROW_HEIGHT = 22


class InitiativePanel(Card):
    """Reihenfolge, Runde und Knöpfe für den Kampf.

    Signals:
        add_requested: Das ausgewählte Token aufnehmen (fragt nach dem Wurf).
        remove_requested: Dieses Token (Nummer) aus der Reihenfolge nehmen.
        next_requested: Der Nächste ist dran.
        previous_requested: Der Vorige ist noch einmal dran.
        clear_requested: Kampf vorbei.
    """

    add_requested = Signal()
    remove_requested = Signal(int)
    next_requested = Signal()
    previous_requested = Signal()
    clear_requested = Signal()
    effect_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Baut die Fläche auf; anfangs läuft kein Kampf."""
        super().__init__("Initiative", parent)
        self.round_label = QLabel()
        self.round_label.setObjectName("cardHint")
        # Umbrechen: Sonst wäre die Fläche breiter als die Seitenleiste.
        self.round_label.setWordWrap(True)
        self.body.addWidget(self.round_label)
        self.order_list = QListWidget()
        self.order_list.setMaximumHeight(LIST_ROWS * ROW_HEIGHT)
        # Entf in der Liste nimmt den Eintrag heraus, nicht die Figur von der Karte.
        self.order_list.installEventFilter(self)
        self.body.addWidget(self.order_list)

        self.add_action = QAction("Aufnehmen …", self)
        self.add_action.setToolTip("Ausgewählte Figur mit ihrem Initiative-Wurf aufnehmen")
        self.add_action.triggered.connect(self.add_requested.emit)
        self.remove_action = QAction("Entfernen", self)
        self.remove_action.setToolTip(
            "Markierten Eintrag aus der Reihenfolge nehmen; die Figur bleibt auf der Karte"
        )
        self.remove_action.triggered.connect(self._remove_marked)
        self.next_action = QAction("Weiter", self)
        self.next_action.setShortcut(QKeySequence(NEXT_SHORTCUT))
        self.next_action.setToolTip(f"Der Nächste ist dran (Taste {NEXT_SHORTCUT})")
        self.next_action.triggered.connect(self.next_requested.emit)
        self.previous_action = QAction("Zurück", self)
        self.previous_action.setShortcut(QKeySequence(PREVIOUS_SHORTCUT))
        self.previous_action.setToolTip(f"Doch noch der Vorige (Umschalt+{NEXT_SHORTCUT})")
        self.previous_action.triggered.connect(self.previous_requested.emit)
        self.effect_action = QAction("Effekt …", self)
        self.effect_action.setToolTip(
            "Rundenzähler an die ausgewählte Figur hängen, z. B. Gift für 3 Runden"
        )
        self.effect_action.triggered.connect(self.effect_requested.emit)
        self.clear_action = QAction("Kampf vorbei", self)
        self.clear_action.setToolTip("Reihenfolge leeren; auf dem Tisch verschwindet die Leiste")
        self.clear_action.triggered.connect(self.clear_requested.emit)

        grid = QGridLayout()
        grid.setSpacing(6)
        grid.addWidget(self.button_for(self.add_action), 0, 0)
        grid.addWidget(self.button_for(self.remove_action), 0, 1)
        grid.addWidget(self.button_for(self.previous_action), 1, 0)
        grid.addWidget(self.button_for(self.next_action), 1, 1)
        grid.addWidget(self.button_for(self.effect_action), 2, 0)
        grid.addWidget(self.button_for(self.clear_action), 2, 1)
        self.body.addLayout(grid)
        # Abgelaufene Effekte: bleibt stehen, bis der nächste abläuft oder der Kampf endet.
        self.expired_label = QLabel()
        self.expired_label.setObjectName("cardHint")
        self.expired_label.setWordWrap(True)
        self.expired_label.setVisible(False)
        self.body.addWidget(self.expired_label)
        self._shown: tuple[object, ...] | None = None
        self.show_order((), None, 1)

    def show_order(
        self, rows: tuple[tuple[int, str], ...], current: int | None, round_number: int
    ) -> None:
        """Zeigt die Reihenfolge.

        Args:
            rows: (Token-Nummer, Text) je Teilnehmer, der höchste Wurf zuerst.
            current: Stelle dessen, der dran ist, oder ``None`` ohne Kampf.
            round_number: Kampfrunde.
        """
        shown = (rows, current, round_number)
        if shown == self._shown:
            return  # Ziehen einer Figur: Liste und Markierung bleiben.
        self._shown = shown
        marked = self.order_list.currentItem()
        marked_id = None if marked is None else marked.data(Qt.ItemDataRole.UserRole)
        self.order_list.clear()
        for index, (token_id, text) in enumerate(rows):
            marker = "▶ " if index == current else "    "
            item = QListWidgetItem(marker + text)
            item.setData(Qt.ItemDataRole.UserRole, token_id)
            if index == current:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            self.order_list.addItem(item)
            if token_id == marked_id:
                self.order_list.setCurrentItem(item)
        fighting = bool(rows)
        self.round_label.setText(f"Runde {round_number}" if fighting else EMPTY_TEXT)
        for action in (
            self.remove_action,
            self.next_action,
            self.previous_action,
            self.effect_action,
        ):
            action.setEnabled(fighting)
        self.clear_action.setEnabled(fighting)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Name von Qt
        """Fängt Entf in der Liste ab, bevor das Fenster-Kürzel "Entfernen" greift."""
        if watched is self.order_list and isinstance(event, QKeyEvent):
            plain = event.modifiers() == Qt.KeyboardModifier.NoModifier
            if event.key() == Qt.Key.Key_Delete and plain:
                if event.type() == QEvent.Type.ShortcutOverride:
                    event.accept()
                    return True
                if event.type() == QEvent.Type.KeyPress:
                    self._remove_marked()
                    return True
        return super().eventFilter(watched, event)

    def show_expired(self, text: str) -> None:
        """Meldet abgelaufene Effekte ("" blendet die Meldung aus)."""
        self.expired_label.setText(text)
        self.expired_label.setVisible(bool(text))

    def _remove_marked(self) -> None:
        item = self.order_list.currentItem()
        if item is not None:
            self.remove_requested.emit(int(item.data(Qt.ItemDataRole.UserRole)))
