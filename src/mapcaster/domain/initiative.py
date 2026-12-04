"""Initiative: wer im Kampf wann dran ist.

Die Reihenfolge merkt sich nur Token-Nummern und Würfelwerte. Namen und ob
ein Token versteckt ist, kommen immer frisch vom Token selbst; so zeigt die
Leiste nie einen alten Namen und verrät kein verstecktes Monster.
"""

from dataclasses import dataclass, replace

MIN_SCORE = -10
MAX_SCORE = 50


@dataclass(frozen=True, slots=True)
class InitiativeEntry:
    """Ein Teilnehmer.

    Attributes:
        token_id: Nummer des Tokens auf der Karte.
        score: Initiative-Wurf; höher ist früher dran.
    """

    token_id: int
    score: int

    def __post_init__(self) -> None:
        """Prüft den Wurf.

        Raises:
            ValueError: Keine ganze Zahl zwischen :data:`MIN_SCORE` und :data:`MAX_SCORE`.
        """
        valid = isinstance(self.score, int) and not isinstance(self.score, bool)
        if not valid or not MIN_SCORE <= self.score <= MAX_SCORE:
            msg = f"Initiative muss zwischen {MIN_SCORE} und {MAX_SCORE} liegen."
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Initiative:
    """Reihenfolge im Kampf.

    Attributes:
        entries: Teilnehmer, der höchste Wurf zuerst.
        turn: Wer gerade dran ist (Stelle in ``entries``).
        round: Kampfrunde, beginnt bei 1.
        started: Ob schon jemand dran war. Vorher ist immer der Höchste dran,
            auch wenn noch jemand mit höherem Wurf dazukommt.
    """

    entries: tuple[InitiativeEntry, ...] = ()
    turn: int = 0
    round: int = 1
    started: bool = False

    @property
    def current(self) -> int | None:
        """Nummer des Tokens, das dran ist, oder ``None`` ohne Kampf."""
        if not self.entries:
            return None
        return self.entries[self.turn].token_id

    def with_score(self, token_id: int, score: int) -> Initiative:
        """Nimmt ein Token auf oder ändert seinen Wurf.

        Bei Gleichstand bleibt, wer zuerst da war, vorne. Wer gerade dran ist,
        bleibt dran.

        Raises:
            ValueError: Ungültiger Wurf.
        """
        entry = InitiativeEntry(token_id, score)
        others = [e for e in self.entries if e.token_id != token_id]
        position = next((i for i, e in enumerate(others) if e.score < score), len(others))
        others.insert(position, entry)
        return self._keeping_current(tuple(others))

    def without(self, token_ids: set[int]) -> Initiative:
        """Ohne diese Tokens (z. B. besiegt oder von der Karte genommen).

        Ist das Token weg, das dran war, kommt der Nächste dran.
        """
        kept = tuple(e for e in self.entries if e.token_id not in token_ids)
        if len(kept) == len(self.entries):
            return self
        if not kept:
            return Initiative()
        current = self.current
        if current in token_ids and self.started:
            # Wer nach dem Entfernten kam, ist jetzt dran.
            later = [e for e in self.entries[self.turn :] if e.token_id not in token_ids]
            turn = kept.index(later[0]) if later else 0
            wrapped = not later
            return Initiative(kept, turn, self.round + (1 if wrapped else 0), self.started)
        return self._keeping_current(kept)

    def advanced(self, steps: int = 1) -> Initiative:
        """Der Nächste (``1``) oder wieder der Vorige (``-1``) ist dran.

        Nach dem Letzten beginnt eine neue Runde. Zurück geht es höchstens bis
        zum Ersten der ersten Runde.
        """
        if not self.entries:
            return self
        count = len(self.entries)
        position = (self.round - 1) * count + self.turn + steps
        position = max(0, position)
        return replace(self, turn=position % count, round=position // count + 1, started=True)

    def _keeping_current(self, entries: tuple[InitiativeEntry, ...]) -> Initiative:
        if not self.started:
            return Initiative(entries, 0, self.round)
        current = self.current
        ids = [e.token_id for e in entries]
        turn = ids.index(current) if current in ids else 0
        return Initiative(entries, turn, self.round, started=True)
