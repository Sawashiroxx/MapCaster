"""Rundenzähler: Effekte zählen mit der Initiative herunter und laufen ab."""

import pytest

from mapcaster.application.effect_board import EffectBoard, EffectError
from mapcaster.application.initiative_board import InitiativeBoard
from mapcaster.domain.effects import Effect


def _fight() -> tuple[InitiativeBoard, EffectBoard, list[tuple[Effect, ...]]]:
    initiative = InitiativeBoard()
    effects = EffectBoard(initiative)
    initiative.set_score(1, 15)  # Ayla
    initiative.set_score(2, 10)  # Ork
    expired: list[tuple[Effect, ...]] = []
    effects.add_listener(lambda _all, gone: expired.append(gone) if gone else None)
    return initiative, effects, expired


def test_effects_count_down_with_the_rounds_and_expire() -> None:
    initiative, effects, expired = _fight()
    effects.add(2, "Gift", 2)
    assert effects.effects[0].remaining(initiative.state.round) == 2
    initiative.next_turn()  # Ork, Runde 1
    initiative.next_turn()  # Ayla, Runde 2
    assert effects.effects[0].remaining(initiative.state.round) == 1
    assert not expired
    initiative.next_turn()
    initiative.next_turn()  # Runde 3: abgelaufen
    assert not effects.effects
    assert [e.name for e in expired[0]] == ["Gift"]


def test_effects_follow_the_fight() -> None:
    initiative, effects, _expired = _fight()
    effects.add(1, "Segen", 10)
    effects.add(2, "Gift", 3)
    initiative.remove((2,))  # Ork fällt raus: sein Effekt auch
    assert [e.name for e in effects.effects] == ["Segen"]
    initiative.clear()  # Kampf vorbei
    assert not effects.effects
    with pytest.raises(EffectError, match="Initiative"):
        effects.add(1, "Segen", 3)


@pytest.mark.parametrize(("name", "rounds"), [("", 3), ("x" * 21, 3), ("Gift", 0), ("Gift", 101)])
def test_invalid_effects_are_refused(name: str, rounds: int) -> None:
    _initiative, effects, _expired = _fight()
    with pytest.raises(EffectError):
        effects.add(1, name, rounds)


def test_restore_keeps_only_fighters() -> None:
    _initiative, effects, _expired = _fight()
    effects.restore([Effect(1, "Segen", 5), Effect(9, "Gift", 5)])
    assert [e.token_id for e in effects.effects] == [1]


def test_going_back_brings_effects_back_and_fighters_keep_theirs() -> None:
    initiative, effects, expired = _fight()
    effects.add(2, "Gift", 1)
    initiative.next_turn()
    initiative.next_turn()  # Runde 2: abgelaufen
    assert not effects.effects
    assert len(expired) == 1
    initiative.previous_turn()  # vertan: zurück in Runde 1
    assert [e.name for e in effects.effects] == ["Gift"]
    assert len(expired) == 1  # Zurückgehen meldet nichts als abgelaufen
    initiative.next_turn()
    assert len(expired) == 2  # vorwärts wieder: wieder gemeldet

    effects.add(1, "Segen", 5)
    initiative.remove((1,))  # Ayla kurz raus (z. B. vertan) ...
    assert [e.name for e in effects.effects] == []
    initiative.set_score(1, 15)  # ... und wieder dazu: Segen läuft weiter
    assert [e.name for e in effects.effects] == ["Segen"]
    initiative.clear()  # Kampf vorbei: alles weg, auch im Hintergrund
    initiative.set_score(1, 15)
    assert not effects.effects
