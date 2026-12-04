"""Tests für das Setzen und Bewegen von Figuren."""

import math
from collections.abc import Callable
from pathlib import Path

import pytest

from mapcaster.application.token_board import (
    MAX_TOKENS,
    MAX_UNDO,
    TokenBoard,
    TokenError,
    TokenState,
)
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Condition, Token, TokenIcon, TokenKind
from mapcaster.domain.token_template import TokenTemplate

MAP = BattleMap(Path("gruft.png"), 1000, 800)


def _board() -> tuple[TokenBoard, list[TokenState]]:
    board = TokenBoard()
    seen: list[TokenState] = []
    board.add_listener(seen.append)
    board.start_new_map(MAP)
    return board, seen


def _add(board: TokenBoard, name: str = "Goblin 1", x: float = 100, y: float = 100) -> Token:
    return board.add(name, size=1.0, color="#1e9e57", x=x, y=y)


def test_add_needs_a_map() -> None:
    with pytest.raises(TokenError, match="Erst eine Karte"):
        _add(TokenBoard())


def test_add_selects_and_notifies() -> None:
    board, seen = _board()

    token = _add(board)

    assert board.selected == token
    assert seen[-1] == TokenState((token,), token.token_id)


def test_add_keeps_token_on_map_and_trims_name() -> None:
    board, _ = _board()

    token = board.add("  Ork  ", size=2.0, color="#c0392b", x=-50, y=5000)

    assert (token.name, token.x, token.y) == ("Ork", 0.0, 800.0)


def test_add_invalid_values_become_token_error() -> None:
    board, _ = _board()

    with pytest.raises(TokenError, match="Farbe"):
        board.add("Ork", size=1.0, color="rot", x=1, y=1)


def test_limit_of_tokens() -> None:
    board, _ = _board()
    for number in range(MAX_TOKENS):
        _add(board, f"G {number}")

    with pytest.raises(TokenError, match=str(MAX_TOKENS)):
        _add(board)


def test_move_brings_token_to_top_and_clamps() -> None:
    board, _ = _board()
    first = _add(board, "A")
    _add(board, "B")

    board.move(first.token_id, 2000, 300)

    assert board.tokens[-1].name == "A"
    assert (board.tokens[-1].x, board.tokens[-1].y) == (1000.0, 300.0)


def test_drop_snaps_only_with_grid() -> None:
    board, _ = _board()
    token = _add(board)

    board.drop(token.token_id, 123, 178, GridSpec(100))
    assert (board.tokens[0].x, board.tokens[0].y) == (150, 150)

    board.drop(token.token_id, 123, 178, None)
    assert (board.tokens[0].x, board.tokens[0].y) == (123, 178)


def test_drop_at_the_border_snaps_to_a_field_on_the_map() -> None:
    board, _ = _board()
    token = _add(board)

    for x, expected in ((990, 950), (1020, 950), (5000, 950), (-300, 50)):
        board.drop(token.token_id, x, 150, GridSpec(100))
        assert (board.tokens[0].x, board.tokens[0].y) == (expected, 150)

    # Versetztes Raster: Links vom ersten Feld liegt ein angeschnittenes.
    board.drop(token.token_id, 0, 150, GridSpec(100, offset_x=40))
    assert board.tokens[0].x == 90


def test_unknown_ids_are_ignored() -> None:
    board, seen = _board()
    count = len(seen)

    board.move(99, 1, 1)
    board.drop(99, 1, 1, None)
    board.set_hidden(99, True)
    board.remove(99)
    board.select(99)

    assert len(seen) == count
    assert board.selected is None


def test_hide_select_and_remove() -> None:
    board, seen = _board()
    token = _add(board)
    board.select(None)

    board.set_hidden(token.token_id, True)
    count = len(seen)
    board.set_hidden(token.token_id, True)  # keine Änderung, keine Meldung
    board.select(token.token_id)
    board.remove(token.token_id)

    assert len(seen) == count + 2
    assert board.tokens == ()
    assert board.selected is None


def test_removing_other_token_keeps_selection() -> None:
    board, _ = _board()
    first = _add(board, "A")
    second = _add(board, "B")

    board.remove(first.token_id)

    assert board.selected == second


def test_new_map_clears_tokens_and_numbering() -> None:
    board, _ = _board()
    _add(board)
    _add(board)

    board.start_new_map(MAP)

    assert board.tokens == ()
    assert _add(board).token_id == 1


def test_restore_takes_tokens_and_continues_numbering() -> None:
    board, _ = _board()
    tokens = (Token(4, "A", 10, 10), Token(9, "B", 5000, 10))

    board.restore(tokens)

    assert board.tokens[1].x == 1000.0  # auf die Karte geholt
    assert _add(board).token_id == 10


def test_restore_rejects_duplicates_and_too_many() -> None:
    board, _ = _board()
    with pytest.raises(TokenError, match="doppelt"):
        board.restore((Token(1, "A", 0, 0), Token(1, "B", 0, 0)))
    with pytest.raises(TokenError, match=str(MAX_TOKENS)):
        board.restore(Token(n, "A", 0, 0) for n in range(MAX_TOKENS + 1))
    with pytest.raises(TokenError, match="Erst eine Karte"):
        TokenBoard().restore(())


def test_set_notes() -> None:
    board, seen = _board()
    token = _add(board)
    count = len(seen)

    board.set_notes(token.token_id, "Trägt den Schlüssel")
    board.set_notes(token.token_id, "Trägt den Schlüssel")  # gleich: keine Meldung
    board.set_notes(99, "egal")

    assert board.tokens[0].notes == "Trägt den Schlüssel"
    assert len(seen) == count + 1
    with pytest.raises(TokenError, match="Notizen"):
        board.set_notes(token.token_id, "x" * 501)


def test_free_spot_avoids_stacking() -> None:
    board, _ = _board()
    grid = GridSpec(100)
    small = TokenTemplate("Goblin", TokenKind.MONSTER)

    spots = []
    for _ in range(3):
        x, y = board.free_spot(500, 400, small, grid)
        board.place(small, x, y)
        spots.append((x, y))

    assert spots[0] == (500, 400)
    assert len(set(spots)) == 3
    assert all(abs(x - 500) <= 100 and abs(y - 400) <= 100 for x, y in spots)


def test_free_spot_keeps_big_tokens_apart_and_on_map() -> None:
    board, _ = _board()
    grid = GridSpec(100)
    ogre = TokenTemplate("Oger", TokenKind.MONSTER, 2.0)
    board.place(ogre, 0, 0)

    x, y = board.free_spot(0, 0, ogre, grid)

    assert (x, y) != (0, 0)
    assert 0 <= x <= 1000 and 0 <= y <= 800
    assert math.hypot(x, y) >= 200


def test_free_spot_gives_up_when_everything_is_full() -> None:
    board = TokenBoard()
    board.start_new_map(BattleMap(Path("klein.png"), 100, 100))
    giant = TokenTemplate("Riese", TokenKind.MONSTER, 4.0)
    board.place(giant, 50, 50)

    assert board.free_spot(50, 50, giant, GridSpec(100)) == (50, 50)


def test_free_spot_without_map_uses_wish_position() -> None:
    goblin = TokenTemplate("Goblin", TokenKind.MONSTER)

    assert TokenBoard().free_spot(30, 40, goblin, GridSpec(100)) == (30, 40)


def test_edit_changes_name_size_and_color() -> None:
    board, seen = _board()
    token = _add(board)

    board.edit(token.token_id, name=" Boss 1 ", size=2.0, color="#2e6fd8")
    changed = board.tokens[0]
    assert (changed.name, changed.size, changed.color) == ("Boss 1", 2.0, "#2e6fd8")
    assert (changed.x, changed.y, changed.notes) == (token.x, token.y, token.notes)

    count = len(seen)
    board.edit(token.token_id, name="Boss 1", size=2.0, color="#2e6fd8")  # nichts Neues
    board.edit(99, name="x", size=1.0, color="#2e6fd8")  # unbekannt
    assert len(seen) == count
    with pytest.raises(TokenError, match="Name"):
        board.edit(token.token_id, name=" ", size=1.0, color="#2e6fd8")
    assert board.tokens[0] == changed


def test_set_conditions() -> None:
    board, seen = _board()
    token = _add(board)

    board.set_conditions(token.token_id, [Condition.PRONE, Condition.PRONE, Condition.DEAD])
    assert board.tokens[0].conditions == (Condition.PRONE, Condition.DEAD)

    count = len(seen)
    board.set_conditions(token.token_id, (Condition.PRONE, Condition.DEAD))  # nichts Neues
    board.set_conditions(99, ())  # unbekannt
    assert len(seen) == count


def test_every_change_is_one_undo_step() -> None:
    board, _ = _board()
    token = _add(board)
    before = [board.tokens]
    changes: tuple[Callable[[], object], ...] = (
        lambda: board.set_hidden(token.token_id, True),
        lambda: board.edit(token.token_id, name="Boss", size=2.0, color="#2e6fd8"),
        lambda: board.set_conditions(token.token_id, [Condition.PRONE]),
        lambda: board.set_notes(token.token_id, "Schlüssel"),
        lambda: board.remove(token.token_id),
    )
    for change in changes:
        change()
        before.append(board.tokens)

    for expected in reversed(before[:-1]):
        assert board.undo()
        assert board.tokens == expected
    assert board.undo()  # das Setzen selbst
    assert board.tokens == ()
    assert not board.undo()


def test_a_whole_drag_is_one_step_and_snapping_after_placing_is_none() -> None:
    board, _ = _board()
    token = _add(board)
    board.drop(token.token_id, 120, 120, GridSpec(100), new_step=False)
    placed = board.tokens
    board.select(token.token_id)
    for x in (200, 300, 400):
        board.move(token.token_id, x, 120)
    board.drop(token.token_id, 410, 120, GridSpec(100))
    first_drag = board.tokens
    board.select(token.token_id)
    board.move(token.token_id, 700, 120)
    board.drop(token.token_id, 700, 120, None)

    assert board.undo()
    assert board.tokens == first_drag
    assert board.undo()
    assert board.tokens == placed
    assert board.undo()
    assert board.tokens == ()


def test_dropping_where_it_was_is_no_step() -> None:
    board, _ = _board()
    token = _add(board)
    assert board.undo()
    token = _add(board)
    board.drop(token.token_id, token.x, token.y, None)

    assert board.undo()
    assert board.tokens == ()


def test_undo_history_is_limited_and_ends_at_map_and_scene() -> None:
    board, _ = _board()
    for _n in range(MAX_UNDO + 5):
        _add(board)
    for _n in range(MAX_UNDO):
        assert board.undo()
    assert not board.undo()
    assert len(board.tokens) == 5

    _add(board)
    board.restore(board.tokens)
    assert not board.undo()


def test_ids_are_not_reused_after_undo() -> None:
    board, _ = _board()
    first = _add(board)
    board.undo()

    assert _add(board).token_id > first.token_id


def test_edit_changes_icon_only_when_given() -> None:
    board, _states = _board()
    token = _add(board, "Fallgrube")

    board.edit(token.token_id, name="Fallgrube", size=1.0, color=token.color, icon=TokenIcon.PIT)
    assert board.tokens[0].icon is TokenIcon.PIT
    board.edit(token.token_id, name="Grube", size=1.0, color=token.color)
    assert board.tokens[0].icon is TokenIcon.PIT
    board.edit(token.token_id, name="Grube", size=1.0, color=token.color, icon=TokenIcon.NONE)
    assert [t.icon for t in board.tokens] == [TokenIcon.NONE]
