"""Tests für Wände."""

import math

import pytest

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.tile_map import Prop, Terrain, TileMap
from mapcaster.domain.wall import (
    Wall,
    crosses,
    cut_out,
    project_onto,
    snap_to_corner,
    walls_from_tile_map,
)


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ((0, 0, 1, 0), "kürzer"),
        ((0, 0, math.nan, 5), "endliche"),
        ((0, math.inf, 1, 1), "endliche"),
    ],
)
def test_invalid_walls(values: tuple[float, float, float, float], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Wall(*values)


def test_length_and_distance() -> None:
    wall = Wall(0, 0, 100, 0)

    assert wall.length == 100
    assert wall.distance_to(50, 10) == 10  # über der Mitte
    assert wall.distance_to(-30, 40) == 50  # neben dem Anfang
    assert wall.distance_to(130, -40) == 50  # neben dem Ende


def test_snap_to_corner_with_offset() -> None:
    assert snap_to_corner(140, 260, GridSpec(100)) == (100, 300)
    assert snap_to_corner(140, 260, GridSpec(100, 10, 20)) == (110, 220)


def _room() -> TileMap:
    # 4 x 4 Felder (kleinste Größe), offen ist ein 2 x 1 großer Raum.
    tile_map = TileMap(4, 4)
    tile_map.set_terrain(1, 1, Terrain.STONE)
    tile_map.set_terrain(2, 1, Terrain.STONE)
    return tile_map


def test_room_walls_are_merged_runs() -> None:
    walls = set(walls_from_tile_map(_room(), 100))

    assert walls == {
        Wall(100, 100, 300, 100),  # oben, ein Stück über zwei Felder
        Wall(100, 200, 300, 200),  # unten
        Wall(100, 100, 100, 200),  # links
        Wall(300, 100, 300, 200),  # rechts
    }


def test_open_cells_at_map_edge_get_walls_on_the_border() -> None:
    tile_map = TileMap(4, 4)
    tile_map.set_terrain(0, 0, Terrain.GRASS)

    walls = set(walls_from_tile_map(tile_map, 10))

    assert Wall(0, 0, 10, 0) in walls  # Kartenrand oben
    assert Wall(0, 0, 0, 10) in walls  # Kartenrand links


def test_doors_stand_across_the_way() -> None:
    corridor = TileMap(5, 4)
    for column in range(5):
        corridor.set_terrain(column, 1, Terrain.STONE)
    corridor.set_prop(2, 1, Prop.DOOR)
    shaft = TileMap(4, 5)
    for row in range(5):
        shaft.set_terrain(1, row, Terrain.STONE)
    shaft.set_prop(1, 2, Prop.DOOR)

    assert walls_from_tile_map(corridor, 100)[-1] == Wall(250, 100, 250, 200, door=True)
    assert walls_from_tile_map(shaft, 100)[-1] == Wall(100, 250, 200, 250, door=True)


def test_other_props_make_no_walls() -> None:
    tile_map = _room()
    tile_map.set_prop(1, 1, Prop.CHEST)

    assert len(walls_from_tile_map(tile_map, 100)) == 4


def test_only_doors_can_be_open() -> None:
    with pytest.raises(ValueError, match="Nur Türen"):
        Wall(0, 0, 10, 0, open=True)
    with pytest.raises(ValueError, match="Nur Türen"):
        Wall(0, 0, 10, 0, locked=True)
    with pytest.raises(ValueError, match="offene Tür"):
        Wall(0, 0, 10, 0, door=True, open=True, locked=True)
    assert Wall(0, 0, 10, 0, door=True, open=True).blocks_sight is False
    assert Wall(0, 0, 10, 0, door=True).blocks_sight


def test_neighbouring_door_cells_become_one_door() -> None:
    # Zwei Felder breiter Gang, beide Felder mit Tür: eine 2 Felder lange Tür.
    tile_map = TileMap(6, 5)
    for column in range(6):
        tile_map.set_terrain(column, 1, Terrain.STONE)
        tile_map.set_terrain(column, 2, Terrain.STONE)
    tile_map.set_prop(3, 1, Prop.DOOR)
    tile_map.set_prop(3, 2, Prop.DOOR)

    doors = [wall for wall in walls_from_tile_map(tile_map, 100) if wall.door]

    assert doors == [Wall(350, 100, 350, 300, door=True)]


def test_separate_doors_stay_separate() -> None:
    corridor = TileMap(7, 4)
    for column in range(7):
        corridor.set_terrain(column, 1, Terrain.STONE)
    corridor.set_prop(1, 1, Prop.DOOR)
    corridor.set_prop(5, 1, Prop.DOOR)

    doors = [wall for wall in walls_from_tile_map(corridor, 100) if wall.door]

    assert len(doors) == 2


def test_secret_only_for_closed_doors() -> None:
    assert Wall(0, 0, 10, 0, door=True, locked=True, secret=True).blocks_sight
    with pytest.raises(ValueError, match="Nur Türen"):
        Wall(0, 0, 10, 0, secret=True)
    with pytest.raises(ValueError, match="nicht mehr geheim"):
        Wall(0, 0, 10, 0, door=True, open=True, secret=True)


@pytest.mark.parametrize(
    ("door", "rest"),
    [
        ((40, 0, 60, 0), [(0, 0, 40, 0), (60, 0, 100, 0)]),
        ((60, 0.5, 40, -0.5), [(0, 0, 40, 0), (60, 0, 100, 0)]),  # rückwärts, fast genau
        ((0, 0, 30, 0), [(30, 0, 100, 0)]),
        ((-20, 0, 30, 0), [(30, 0, 100, 0)]),  # ragt über das Wandende hinaus
        ((-5, 0, 105, 0), []),
        ((99, 0, 140, 0), [(0, 0, 100, 0)]),  # berührt nur das Ende
        ((150, 0, 180, 0), [(0, 0, 100, 0)]),  # daneben
        ((40, 5, 60, 5), [(0, 0, 100, 0)]),  # parallel
        ((50, -10, 50, 10), [(0, 0, 100, 0)]),  # quer
    ],
)
def test_cut_out(
    door: tuple[float, float, float, float], rest: list[tuple[float, float, float, float]]
) -> None:
    pieces = cut_out(Wall(0, 0, 100, 0), Wall(*door, door=True), 1.0)

    assert [(w.x0, w.y0, w.x1, w.y1) for w in pieces] == [pytest.approx(r) for r in rest]


def test_cut_out_of_a_slanted_wall() -> None:
    pieces = cut_out(Wall(0, 0, 300, 400), Wall(60, 80, 120, 160, door=True), 1.0)

    assert [w.length for w in pieces] == pytest.approx([100, 300])


def test_project_onto_stays_on_the_wall() -> None:
    wall = Wall(0, 0, 100, 0)

    assert project_onto(wall, 30, 8) == (30, 0)
    assert project_onto(wall, 150, 8) == (100, 0)


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ((50, -10), (50, 10), True),
        ((50, -10), (50, 0), True),  # berührt
        ((50, -10), (50, -1), False),
        ((150, -10), (150, 10), False),  # daneben
        ((-10, 0), (20, 0), True),  # auf derselben Linie, überlappt
        ((110, 0), (120, 0), False),  # auf derselben Linie, dahinter
        ((-10, -10), (5, 30), False),  # nur die Rechtecke überlappen
    ],
)
def test_crosses(start: tuple[float, float], end: tuple[float, float], expected: bool) -> None:
    assert crosses(Wall(0, 0, 100, 0), start, end) is expected
    assert crosses(Wall(100, 0, 0, 0), end, start) is expected
