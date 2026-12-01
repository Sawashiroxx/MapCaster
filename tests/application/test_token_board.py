"""Tests für das Setzen und Bewegen von Figuren."""

from pathlib import Path

import pytest

from mapcaster.application.token_board import MAX_TOKENS, TokenBoard, TokenError, TokenState
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token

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
