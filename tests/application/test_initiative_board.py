"""Tests für das InitiativeBoard."""

from pathlib import Path

import pytest

from mapcaster.application.initiative_board import InitiativeBoard, InitiativeError
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.initiative import Initiative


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
