"""Tests für das Zeichnen und Löschen von Wänden."""

from pathlib import Path

import pytest

from mapcaster.application.wall_board import MAX_UNDO, MAX_WALLS, WallBoard, WallError
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.wall import Wall

MAP = BattleMap(Path("gruft.png"), 1000, 800)


def _board() -> tuple[WallBoard, list[tuple[Wall, ...]]]:
    board = WallBoard()
    seen: list[tuple[Wall, ...]] = []
    board.add_listener(seen.append)
    board.start_new_map(MAP)
    return board, seen


def test_draw_needs_a_map() -> None:
    with pytest.raises(WallError, match="Erst eine Karte"):
        WallBoard().draw(0, 0, 100, 0, None)
    with pytest.raises(WallError, match="Erst eine Karte"):
        WallBoard().restore(())


def test_draw_free_and_snapped() -> None:
    board, seen = _board()

    free = board.draw(12, 13, 140, 13, None)
    snapped = board.draw(12, 13, 140, 260, GridSpec(100))

    assert free == Wall(12, 13, 140, 13)
    assert snapped == Wall(0, 0, 100, 300)
    assert seen[-1] == (free, snapped)


def test_click_without_drag_draws_nothing() -> None:
    board, seen = _board()
    count = len(seen)

    assert board.draw(50, 50, 50.5, 50, None) is None
    assert board.draw(40, 40, 45, 45, GridSpec(100)) is None  # beide Enden auf (0, 0)
    assert len(seen) == count


def test_erase_near_removes_closest_within_tolerance() -> None:
    board, _ = _board()
    board.draw(0, 0, 100, 0, None)
    board.draw(0, 50, 100, 50, None)

    assert not board.erase_near(50, 25, 10)  # zu weit weg
    assert board.erase_near(50, 45, 10)
    assert board.walls == (Wall(0, 0, 100, 0),)
    assert not WallBoard().erase_near(1, 1, 10)


def test_undo_and_clear() -> None:
    board, seen = _board()
    board.draw(0, 0, 100, 0, None)
    board.draw(0, 0, 0, 100, None)

    board.undo()
    assert board.walls == (Wall(0, 0, 100, 0),)
    board.clear()
    assert not board.walls
    count = len(seen)
    board.clear()
    assert len(seen) == count  # nichts zu tun, nichts gemeldet
    assert board.undo()  # "Alle löschen" lässt sich zurücknehmen
    assert board.walls == (Wall(0, 0, 100, 0),)


def test_undo_restores_erased_wall_and_door_state() -> None:
    board, _ = _board()
    wall, door = Wall(0, 0, 100, 0), Wall(0, 50, 100, 50, door=True)
    board.restore((wall, door))
    assert not board.can_undo
    assert not board.undo()

    board.erase_near(50, 0, 10)
    board.toggle_door_near(50, 50, 10)
    board.toggle_lock_near(50, 50, 10)

    assert board.undo()
    assert board.walls == (Wall(0, 50, 100, 50, door=True, open=True),)
    assert board.undo()
    assert board.walls == (door,)
    assert board.undo()
    assert list(board.walls) == [wall, door]
    assert not board.can_undo


def test_undo_is_limited_and_ends_at_new_map() -> None:
    board, _ = _board()
    for n in range(MAX_UNDO + 5):
        board.draw(0, n, 100, n, None)
    for _step in range(MAX_UNDO):
        assert board.undo()
    assert not board.undo()
    assert len(board.walls) == 5

    board.draw(0, 0, 100, 0, None)
    board.start_new_map(MAP)
    assert not board.undo()


def test_new_map_clears_walls() -> None:
    board, _ = _board()
    board.draw(0, 0, 100, 0, None)

    board.start_new_map(MAP)

    assert board.walls == ()


def test_restore_and_limits() -> None:
    board, _ = _board()
    walls = [Wall(0, 0, 10, 0)] * MAX_WALLS

    board.restore(walls)
    assert len(board.walls) == MAX_WALLS
    with pytest.raises(WallError, match=str(MAX_WALLS)):
        board.draw(0, 0, 100, 0, None)
    with pytest.raises(WallError, match=str(MAX_WALLS)):
        board.restore([*walls, Wall(0, 0, 10, 0)])


def test_toggle_door_near() -> None:
    board, seen = _board()
    board.restore([Wall(0, 0, 100, 0), Wall(0, 50, 100, 50, door=True)])
    count = len(seen)

    assert board.toggle_door_near(50, 2, 10) is None  # nächste Tür zu weit weg
    opened = board.toggle_door_near(50, 48, 10)
    assert opened == Wall(0, 50, 100, 50, door=True, open=True)
    assert board.walls[1].open
    closed = board.toggle_door_near(50, 52, 10)
    assert closed is not None
    assert not closed.open
    assert len(seen) == count + 2


def test_toggle_without_doors() -> None:
    board, _ = _board()
    board.draw(0, 0, 100, 0, None)

    assert board.toggle_door_near(50, 0, 10) is None


def test_lock_and_unlock_doors() -> None:
    board, _ = _board()
    board.restore([Wall(0, 50, 100, 50, door=True, open=True)])

    locked = board.toggle_lock_near(50, 50, 10)
    assert locked == Wall(0, 50, 100, 50, door=True, locked=True)  # zu und verschlossen
    opened = board.toggle_door_near(50, 50, 10)
    assert opened == Wall(0, 50, 100, 50, door=True, open=True)  # Öffnen schließt auf
    board.toggle_lock_near(50, 50, 10)
    unlocked = board.toggle_lock_near(50, 50, 10)
    assert unlocked == Wall(0, 50, 100, 50, door=True)
    assert board.toggle_lock_near(500, 500, 10) is None


def test_drawn_door_snaps_into_the_wall_and_is_one_undo_step() -> None:
    board, _ = _board()
    wall = Wall(0, 100, 300, 100)
    board.restore((wall, Wall(0, 0, 0, 300)))

    door = board.draw_door((98, 104, 203, 95), None, 10)

    assert door == Wall(98, 100, 203, 100, door=True)
    assert set(board.walls) == {
        Wall(0, 100, 98, 100),
        Wall(203, 100, 300, 100),
        Wall(0, 0, 0, 300),
        door,
    }
    assert board.undo()
    assert list(board.walls) == [wall, Wall(0, 0, 0, 300)]


def test_door_away_from_walls_stays_where_it_was_drawn() -> None:
    board, _ = _board()
    board.restore([Wall(0, 100, 300, 100)])

    door = board.draw_door((50, 200, 150, 200), None, 10)

    assert board.walls == (Wall(0, 100, 300, 100), door)


def test_door_with_grid_snaps_to_corners() -> None:
    board, _ = _board()
    board.restore([Wall(0, 100, 300, 100)])

    assert board.draw_door((105, 95, 190, 108), GridSpec(100), 10) == Wall(
        100, 100, 200, 100, door=True
    )
    assert board.draw_door((5, 5, 8, 8), GridSpec(100), 10) is None  # zu kurz
    assert len(board.walls) == 3


def test_drawing_a_door_needs_a_map_and_room() -> None:
    with pytest.raises(WallError, match="Erst eine Karte"):
        WallBoard().draw_door((0, 0, 100, 0), None, 10)
    board, _ = _board()
    board.restore([Wall(0, 0, 10, 0)] * MAX_WALLS)
    with pytest.raises(WallError, match=str(MAX_WALLS)):
        board.draw_door((0, 500, 100, 500), None, 10)
    assert not board.can_undo


def test_secret_door_is_revealed_by_opening() -> None:
    board, _ = _board()
    board.restore([Wall(0, 0, 100, 0, door=True, open=True)])

    secret = board.toggle_secret_near(50, 0, 10)
    assert secret == Wall(0, 0, 100, 0, door=True, secret=True)
    locked = board.toggle_lock_near(50, 0, 10)
    assert locked == Wall(0, 0, 100, 0, door=True, locked=True, secret=True)
    opened = board.toggle_door_near(50, 0, 10)
    assert opened == Wall(0, 0, 100, 0, door=True, open=True)
    board.toggle_secret_near(50, 0, 10)
    assert board.toggle_secret_near(50, 0, 10) == Wall(0, 0, 100, 0, door=True)
    assert board.toggle_secret_near(50, 90, 10) is None


def test_door_on_a_door_replaces_it() -> None:
    board, _ = _board()
    board.restore([Wall(0, 100, 300, 100)])

    board.draw_door((100, 100, 200, 100), None, 10)
    board.draw_door((110, 100, 210, 100), None, 10)

    assert [w for w in board.walls if w.door] == [Wall(110, 100, 210, 100, door=True)]
