"""Rundenzähler im Kampf: Effekte laufen mit der Initiative ab."""

import logging
from collections.abc import Callable, Iterable

from mapcaster.application.initiative_board import InitiativeBoard
from mapcaster.domain.effects import MAX_EFFECT_ROUNDS, MAX_EFFECTS, Effect
from mapcaster.domain.initiative import Initiative

logger = logging.getLogger(__name__)

# Bekommt alle Effekte und die gerade abgelaufenen.
EffectListener = Callable[[tuple[Effect, ...], tuple[Effect, ...]], None]


class EffectError(Exception):
    """Ungültiger Effekt. Die Meldung ist für den Nutzer."""


class EffectBoard:
    """Hält die Effekte und wirft sie hinaus, wenn ihre Runde kommt."""

    def __init__(self, initiative: InitiativeBoard) -> None:
        """Hört auf die Initiative: neue Runde, wer weg ist, Kampf vorbei."""
        self._initiative = initiative
        self._effects: tuple[Effect, ...] = ()
        self._listeners: list[EffectListener] = []
        initiative.add_listener(self._on_initiative)

    @property
    def effects(self) -> tuple[Effect, ...]:
        """Alle laufenden Effekte."""
        return self._effects

    def add_listener(self, listener: EffectListener) -> None:
        """Meldet jede Änderung (alle Effekte, gerade abgelaufene)."""
        self._listeners.append(listener)

    def add(self, token_id: int, name: str, rounds: int) -> None:
        """Hängt einen Effekt an eine Figur im Kampf.

        Raises:
            EffectError: Figur nicht im Kampf, Name oder Runden ungültig, zu viele.
        """
        state = self._initiative.state
        if token_id not in {e.token_id for e in state.entries}:
            msg = "Effekte gibt es nur für Figuren in der Initiative."
            raise EffectError(msg)
        if not 1 <= rounds <= MAX_EFFECT_ROUNDS:
            msg = f"Ein Effekt läuft 1 bis {MAX_EFFECT_ROUNDS} Runden."
            raise EffectError(msg)
        if len(self._effects) >= MAX_EFFECTS:
            msg = f"Mehr als {MAX_EFFECTS} Effekte gehen nicht."
            raise EffectError(msg)
        try:
            effect = Effect(token_id, name.strip(), state.round + rounds)
        except ValueError as error:
            raise EffectError(str(error)) from error
        self._set((*self._effects, effect), ())

    def remove(self, effect: Effect) -> None:
        """Nimmt einen Effekt vorzeitig weg."""
        self._set(tuple(e for e in self._effects if e != effect), ())

    def restore(self, effects: Iterable[Effect]) -> None:
        """Übernimmt die Effekte einer Szene (nur für Figuren im Kampf)."""
        present = {e.token_id for e in self._initiative.state.entries}
        kept = tuple(e for e in effects if e.token_id in present)[:MAX_EFFECTS]
        self._set(kept, ())

    def _on_initiative(self, state: Initiative) -> None:
        present = {e.token_id for e in state.entries}
        kept = tuple(e for e in self._effects if e.token_id in present)
        expired = tuple(e for e in kept if e.remaining(state.round) == 0)
        self._set(tuple(e for e in kept if e not in expired), expired)

    def _set(self, effects: tuple[Effect, ...], expired: tuple[Effect, ...]) -> None:
        if effects == self._effects and not expired:
            return
        self._effects = effects
        for effect in expired:
            logger.info("Effekt abgelaufen: %s (Figur %d).", effect.name, effect.token_id)
        for listener in list(self._listeners):
            listener(effects, expired)
