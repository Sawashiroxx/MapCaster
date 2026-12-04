"""Tests für die Initiative-Reihenfolge."""

import pytest

from mapcaster.domain.initiative import MAX_SCORE, Initiative, InitiativeEntry


def _ids(state: Initiative) -> list[int]:
    return [e.token_id for e in state.entries]


def _fight() -> Initiative:
    return Initiative().with_score(1, 12).with_score(2, 18).with_score(3, 12).with_score(4, 5)


def test_highest_first_and_ties_keep_who_came_first() -> None:
    state = _fight()
    assert _ids(state) == [2, 1, 3, 4]
    assert state.current == 2
    assert Initiative().current is None


def test_changing_a_score_keeps_who_is_on_turn() -> None:
    state = _fight().advanced()  # 1 ist dran
    state = state.with_score(4, 20)
    assert _ids(state) == [4, 2, 1, 3]
    assert state.current == 1


def test_next_wraps_into_a_new_round_and_back_stops_at_the_start() -> None:
    state = _fight()
    for _ in range(4):
        state = state.advanced()
    assert (state.current, state.round) == (2, 2)
    state = state.advanced(-1)
    assert (state.current, state.round) == (4, 1)
    for _ in range(10):
        state = state.advanced(-1)
    assert (state.current, state.round, state.turn) == (2, 1, 0)


def test_removing_who_is_on_turn_passes_to_the_next() -> None:
    state = _fight().advanced()  # 1 dran
    state = state.without({1})
    assert (state.current, state.round) == (3, 1)
    last = _fight().advanced(3)  # 4 dran, der Letzte
    last = last.without({4})
    assert (last.current, last.round) == (2, 2)
    assert _fight().without({1, 2, 3, 4}) == Initiative()
    assert _fight().without({99}) == _fight()


def test_score_must_be_in_range() -> None:
    with pytest.raises(ValueError, match="Initiative"):
        InitiativeEntry(1, MAX_SCORE + 1)
    with pytest.raises(ValueError, match="Initiative"):
        InitiativeEntry(1, True)


def test_before_the_first_turn_the_highest_stays_on_turn() -> None:
    state = Initiative().with_score(1, 5).with_score(2, 20).without({2})
    assert (state.current, state.turn, state.started) == (1, 0, False)
