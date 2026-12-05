"""Welche Fallen und Rätsel die passive Wahrnehmung schon gemeldet hat.

Gehört zur Szene: Was der DM einmal ignoriert hat, meldet sich auch nach
einem Neustart nicht wieder.
"""

from collections.abc import Callable, Iterable

NoticeListener = Callable[[frozenset[int]], None]


class NoticeMemory:
    """Merkt sich die Nummern der schon gemeldeten Objekte (je Karte)."""

    def __init__(self) -> None:
        """Startet ohne Meldungen."""
        self._noticed: set[int] = set()
        self._listeners: list[NoticeListener] = []

    @property
    def noticed(self) -> frozenset[int]:
        """Schon gemeldete Objekte."""
        return frozenset(self._noticed)

    def add_listener(self, listener: NoticeListener) -> None:
        """Meldet jede Änderung."""
        self._listeners.append(listener)

    def add(self, token_ids: Iterable[int]) -> None:
        """Merkt sich weitere gemeldete Objekte."""
        new = set(token_ids) - self._noticed
        if new:
            self._noticed |= new
            self._notify()

    def restore(self, token_ids: Iterable[int]) -> None:
        """Übernimmt die Meldungen einer Szene."""
        wanted = set(token_ids)
        if wanted != self._noticed:
            self._noticed = wanted
            self._notify()

    def clear(self) -> None:
        """Neue Karte: alles darf sich wieder melden."""
        self.restore(())

    def _notify(self) -> None:
        state = self.noticed
        for listener in list(self._listeners):
            listener(state)
