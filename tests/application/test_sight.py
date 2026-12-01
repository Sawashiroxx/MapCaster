"""Tests dafür, was die Figuren sehen."""

from mapcaster.application.sight import seen_areas
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.domain.visibility import polygon_contains
from mapcaster.domain.wall import Wall

GRID = GridSpec(100)
DOOR = Wall(500, 0, 500, 1000, door=True)


def test_only_tokens_with_sight_see() -> None:
    hero = Token(1, "Held", 200, 500, sight=2)
    goblin = Token(2, "Goblin", 800, 500)

    (area,) = seen_areas([hero, goblin], [], GRID)

    assert polygon_contains(area, 390, 500)
    assert not polygon_contains(area, 410, 500)


def test_hidden_group_token_sees() -> None:
    assert len(seen_areas([Token(1, "Gruppe", 200, 500, hidden=True, sight=2)], [], GRID)) == 1


def test_closed_door_stops_sight_and_open_door_does_not() -> None:
    hero = Token(1, "Held", 400, 500, sight=8)
    opened = Wall(500, 0, 500, 1000, door=True, open=True)

    (closed_area,) = seen_areas([hero], [DOOR], GRID)
    (open_area,) = seen_areas([hero], [opened], GRID)

    assert not polygon_contains(closed_area, 600, 500)
    assert polygon_contains(open_area, 600, 500)


def test_token_exactly_on_a_closed_door_sees_nothing() -> None:
    assert seen_areas([Token(1, "Held", 500, 500, sight=8)], [DOOR], GRID) == []
