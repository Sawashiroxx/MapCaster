"""Gemeinsames Rückgängig: immer die letzte Aktion, egal in welchem Werkzeug.

Nebel, Figuren, Wände und Flächen merken sich ihre Schritte selbst. Hier steht
nur, in welcher Reihenfolge sie passiert sind.
"""

from collections.abc import Callable
from typing import Protocol

# Mehr, als alle Werkzeuge zusammen behalten.
MAX_ENTRIES = 200


class Undoable(Protocol):
    """Ein Werkzeug, das seine Schritte zurücknehmen kann."""

    def undo(self) -> bool:
        """Nimmt den letzten Schritt zurück; ``False``, wenn es keinen gibt."""
        ...

    def add_step_listener(self, listener: Callable[[], None]) -> None:
        """Meldet künftig jeden neuen Schritt."""
        ...


class UndoLog:
    """Reihenfolge der Schritte aller Werkzeuge."""

    def __init__(self, *tools: Undoable) -> None:
        """Hört ab jetzt allen Werkzeugen zu."""
        self._entries: list[Undoable] = []
        for tool in tools:
            tool.add_step_listener(lambda tool=tool: self._record(tool))  # type: ignore[misc]

    def undo(self) -> bool:
        """Nimmt die letzte Aktion zurück.

        Schritte, die ein Werkzeug nicht mehr kennt (z. B. nach einer geladenen
        Szene), werden übersprungen.

        Returns:
            ``True``, wenn etwas zurückgenommen wurde.
        """
        while self._entries:
            if self._entries.pop().undo():
                return True
        return False

    def undo_in(self, tool: Undoable) -> bool:
        """Nimmt die letzte Aktion eines bestimmten Werkzeugs zurück."""
        for index in range(len(self._entries) - 1, -1, -1):
            if self._entries[index] is tool:
                del self._entries[index]
                break
        return tool.undo()

    def _record(self, tool: Undoable) -> None:
        self._entries.append(tool)
        del self._entries[:-MAX_ENTRIES]
