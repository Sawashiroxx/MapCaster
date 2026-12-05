"""Tests für das InitiativeBoard."""

from pathlib import Path

import pytest

from mapcaster.application.initiative_board import InitiativeBoard, InitiativeError
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.initiative import Initiative, InitiativeEntry


def test_board_reports_changes_and_ends_with_a_new_map() -> None:
    board = InitiativeBoard()
    seen: list[Initiative] = []
    board.add_listener(seen.append)

    board.set_score(1, 10)
    board.set_score(2, 15)
    board.next_turn()
    board.previous_turn()
    board.previous_turn()  # schon am Anfang: keine Meldung
    assert board.state.current == 2
    assert len(seen) == 4

    board.keep_only([2])
    assert [e.token_id for e in board.state.entries] == [2]
    board.start_new_map(BattleMap(Path("k.png"), 100, 100))
    assert board.state == Initiative()


def test_invalid_score_changes_nothing() -> None:
    board = InitiativeBoard()
    with pytest.raises(InitiativeError):
        board.set_score(1, 999)
    assert board.state == Initiative()


def test_restore_drops_who_is_gone_and_keeps_the_turn_valid() -> None:
    board = InitiativeBoard()
    seen: list[Initiative] = []
    board.add_listener(seen.append)
    fight = Initiative(
        (InitiativeEntry(1, 20), InitiativeEntry(2, 15), InitiativeEntry(3, 9)), 2, 4, started=True
    )
    board.restore(fight, (1, 2))  # Nummer 3 (dran) steht nicht mehr auf der Karte
    assert [e.token_id for e in board.state.entries] == [1, 2]
    assert board.state.current in (1, 2)
    assert board.state.round >= 4
    assert seen
    board.restore(Initiative(), (1, 2))
    assert board.state == Initiative()
