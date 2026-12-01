"""Tests für die Flächen auf der Karte."""

from pathlib import Path

from mapcaster.application.area_board import MAX_AREAS, AreaBoard
from mapcaster.domain.area import Area, AreaShape
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec

GRID = GridSpec(100)


def _board(shape: AreaShape = AreaShape.CIRCLE) -> tuple[AreaBoard, list[tuple[Area, ...]]]:
    board = AreaBoard()
    board.shape = shape
    seen: list[tuple[Area, ...]] = []
    board.add_listener(seen.append)
    return board, seen


def test_drag_shows_and_release_keeps_the_area() -> None:
    board, seen = _board()

    board.preview((100, 100, 310, 100), GRID)
    assert len(seen[-1]) == 1
    assert not board.placed
    area = board.finish((100, 100, 310, 100), GRID)

    assert list(board.placed) == [area]
    assert list(seen[-1]) == [area]


def test_measuring_disappears_on_release() -> None:
    board, seen = _board(AreaShape.MEASURE)

    board.preview((60, 60, 440, 60), GRID)
    assert list(seen[-1]) == [Area(AreaShape.MEASURE, 50, 50, 450, 50)]
    assert board.finish((60, 60, 440, 60), GRID) is None

    assert not seen[-1]


def test_click_and_cancel_leave_nothing() -> None:
    board, seen = _board()
    assert board.finish((100, 100, 101, 100), GRID) is None
    board.preview((100, 100, 400, 100), GRID)

    board.cancel()
    count = len(seen)
    board.cancel()  # nichts zu tun

    assert board.areas == ()
    assert len(seen) == count


def test_remove_clear_limit_and_new_map() -> None:
    board, seen = _board()
    for n in range(MAX_AREAS + 3):
        board.finish((n * 100, 0, n * 100 + 200, 0), GRID)
    assert len(board.placed) == MAX_AREAS
    assert board.placed[0].x0 == 300  # die ältesten sind weg

    assert board.remove_last()
    assert len(board.placed) == MAX_AREAS - 1
    board.clear()
    assert not board.remove_last()
    count = len(seen)
    board.clear()
    assert len(seen) == count

    board.finish((0, 0, 200, 0), GRID)
    board.start_new_map(BattleMap(Path("a.png"), 10, 10))
    assert board.areas == ()
