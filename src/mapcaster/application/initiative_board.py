"""Hält die Initiative-Reihenfolge und meldet jede Änderung."""

import logging
from collections.abc import Callable, Iterable

from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.initiative import Initiative

logger = logging.getLogger(__name__)

InitiativeListener = Callable[[Initiative], None]


class InitiativeError(Exception):
    """Ungültige Eingabe, z. B. ein Wurf außerhalb des erlaubten Bereichs."""


class InitiativeBoard:
    """Reihenfolge im Kampf; eine neue Karte beendet den Kampf."""

    def __init__(self) -> None:
        """Startet ohne Kampf."""
        self._state = Initiative()
        self._listeners: list[InitiativeListener] = []
        # Von der Karte genommen (z. B. aus Versehen): Wurf merken, falls Strg+Z sie zurückholt.
        self._parked: dict[int, int] = {}

    @property
    def state(self) -> Initiative:
        """Aktuelle Reihenfolge."""
        return self._state

    def add_listener(self, listener: InitiativeListener) -> None:
        """Meldet jede Änderung."""
        self._listeners.append(listener)

    def set_score(self, token_id: int, score: int) -> None:
        """Nimmt ein Token auf oder ändert seinen Wurf.

        Raises:
            InitiativeError: Ungültiger Wurf. Dann ändert sich nichts.
        """
        try:
            changed = self._state.with_score(token_id, score)
        except ValueError as error:
            raise InitiativeError(str(error)) from error
        self._set(changed)

    def remove(self, token_ids: Iterable[int]) -> None:
        """Nimmt Tokens aus der Reihenfolge."""
        self._set(self._state.without(set(token_ids)))

    def keep_only(self, token_ids: Iterable[int]) -> None:
        """Wirft alle hinaus, die nicht mehr auf der Karte stehen."""
        present = set(token_ids)
        state = self._state
        gone = [e for e in state.entries if e.token_id not in present]
        self._parked.update((e.token_id, e.score) for e in gone)
        state = state.without({e.token_id for e in gone})
        for token_id in [t for t in self._parked if t in present]:
            state = state.with_score(token_id, self._parked.pop(token_id))
        self._set(state)

    def restore(self, state: Initiative, present: Iterable[int]) -> None:
        """Übernimmt den Kampf einer Szene; wer nicht mehr auf der Karte steht, fällt weg."""
        self._parked.clear()
        kept = state.without(set(e.token_id for e in state.entries) - set(present))
        if kept.entries and not 0 <= kept.turn < len(kept.entries):
            kept = Initiative(kept.entries, 0, kept.round, kept.started)
        self._set(kept)

    def next_turn(self) -> None:
        """Der Nächste ist dran."""
        self._set(self._state.advanced(1))

    def previous_turn(self) -> None:
        """Doch noch einmal der Vorige."""
        self._set(self._state.advanced(-1))

    def clear(self) -> None:
        """Kampf vorbei."""
        self._parked.clear()
        self._set(Initiative())

    def start_new_map(self, _battle_map: BattleMap) -> None:
        """Neue Karte: Der Kampf ist vorbei."""
        self.clear()

    def _set(self, state: Initiative) -> None:
        if state == self._state:
            return
        self._state = state
        logger.info("Initiative: Runde %d, %d dabei.", state.round, len(state.entries))
        for listener in list(self._listeners):
            listener(state)
