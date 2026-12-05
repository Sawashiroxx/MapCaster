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
    """Hält die Effekte und meldet, wenn ihre Runde kommt.

    Abgelaufene Effekte und die von Figuren, die gerade nicht in der Initiative
    sind, bleiben bis zum Kampfende im Hintergrund: Geht der DM eine Runde
    zurück oder kommt eine Figur wieder dazu, laufen sie weiter.
    """

    def __init__(self, initiative: InitiativeBoard) -> None:
        """Hört auf die Initiative: neue Runde, wer weg ist, Kampf vorbei."""
        self._initiative = initiative
        self._kept: tuple[Effect, ...] = ()
        self._effects: tuple[Effect, ...] = ()
        self._round = initiative.state.round
        self._listeners: list[EffectListener] = []
        initiative.add_listener(self._on_initiative)

    @property
    def effects(self) -> tuple[Effect, ...]:
        """Alle laufenden Effekte (Figur im Kampf, Runde noch nicht erreicht)."""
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
        # Platz schaffen: Was im Hintergrund liegt, fliegt zuerst raus.
        background = tuple(e for e in self._kept if e not in self._effects)
        room = MAX_EFFECTS - len(self._effects) - 1
        kept = background[len(background) - room :] if room > 0 else ()
        self._update((*kept, *self._effects, effect), ())

    def remove(self, effect: Effect) -> None:
        """Nimmt einen Effekt vorzeitig weg."""
        self._update(tuple(e for e in self._kept if e != effect), ())

    def restore(self, effects: Iterable[Effect]) -> None:
        """Übernimmt die Effekte einer Szene (nur für Figuren im Kampf)."""
        present = {e.token_id for e in self._initiative.state.entries}
        self._round = self._initiative.state.round
        kept = tuple(e for e in effects if e.token_id in present)[:MAX_EFFECTS]
        self._update(kept, ())

    def _on_initiative(self, state: Initiative) -> None:
        before, self._round = self._round, state.round
        if not state.entries:
            # Kampf vorbei: Nichts muss mehr zurückkommen.
            self._update((), ())
            return
        expired: tuple[Effect, ...] = ()
        if state.round > before:
            expired = tuple(
                e
                for e in self._effects
                if e.remaining(before) > 0 and e.remaining(state.round) == 0
            )
        self._update(self._kept, expired)

    def _update(self, kept: tuple[Effect, ...], expired: tuple[Effect, ...]) -> None:
        state = self._initiative.state
        present = {e.token_id for e in state.entries}
        effects = tuple(e for e in kept if e.token_id in present and e.remaining(state.round) > 0)
        self._kept = kept
        if effects == self._effects and not expired:
            return
        self._effects = effects
        for effect in expired:
            logger.info("Effekt abgelaufen: %s (Figur %d).", effect.name, effect.token_id)
        for listener in list(self._listeners):
            listener(effects, expired)
