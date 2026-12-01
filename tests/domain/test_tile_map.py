"""Unit-Tests für die Baukasten-Karte."""

import itertools
import json
from typing import Any

import pytest

from mapcaster.domain.tile_map import (
    FILE_FORMAT,
    MAX_SIZE,
    MIN_SIZE,
    Anchor,
    Prop,
    Terrain,
    TileMap,
    TileMapError,
    cells_between,
)


def test_new_map_is_all_rock_without_props() -> None:
    tile_map = TileMap(5, 4)

    assert all(tile_map.terrain(c, r) is Terrain.ROCK for c in range(5) for r in range(4))
    assert tile_map.props() == {}


@pytest.mark.parametrize("size", [MIN_SIZE, MAX_SIZE])
def test_size_limits_are_allowed(size: int) -> None:
    assert TileMap(size, size).columns == size


@pytest.mark.parametrize(
    ("columns", "rows"), [(MIN_SIZE - 1, 10), (10, MAX_SIZE + 1), (0, 10), (10, -1)]
)
def test_size_outside_limits_is_rejected(columns: int, rows: int) -> None:
    with pytest.raises(TileMapError, match="zwischen"):
        TileMap(columns, rows)


@pytest.mark.parametrize("value", [5.0, "10", True])
def test_size_must_be_int(value: Any) -> None:
    with pytest.raises(TileMapError, match="ganze Zahl"):
        TileMap(value, 10)


def test_set_terrain_reports_change_and_ignores_outside() -> None:
    tile_map = TileMap(5, 5)

    assert tile_map.set_terrain(1, 2, Terrain.STONE) is True
    assert tile_map.set_terrain(1, 2, Terrain.STONE) is False
    assert tile_map.terrain(1, 2) is Terrain.STONE
    assert tile_map.set_terrain(5, 0, Terrain.STONE) is False
    assert tile_map.set_terrain(-1, 0, Terrain.STONE) is False


def test_outside_counts_as_rock() -> None:
    tile_map = TileMap(5, 5)

    assert tile_map.terrain(-1, 0) is Terrain.ROCK
    assert not tile_map.is_open(10, 10)


def test_props_only_on_open_cells() -> None:
    tile_map = TileMap(5, 5)

    assert tile_map.set_prop(1, 1, Prop.CHEST) is False  # Fels
    tile_map.set_terrain(1, 1, Terrain.WOOD)
    assert tile_map.set_prop(1, 1, Prop.CHEST) is True
    assert tile_map.set_prop(1, 1, Prop.CHEST) is False
    assert tile_map.set_prop(1, 1, Prop.TORCH) is True
    assert tile_map.prop(1, 1) is Prop.TORCH
    assert tile_map.set_prop(9, 9, Prop.TORCH) is False


def test_removing_prop() -> None:
    tile_map = TileMap(5, 5)
    tile_map.set_terrain(2, 2, Terrain.STONE)
    tile_map.set_prop(2, 2, Prop.PILLAR)

    assert tile_map.set_prop(2, 2, None) is True
    assert tile_map.set_prop(2, 2, None) is False
    assert tile_map.prop(2, 2) is None


def test_rock_removes_prop_and_counts_as_change() -> None:
    tile_map = TileMap(5, 5)
    tile_map.set_terrain(2, 2, Terrain.STONE)
    tile_map.set_prop(2, 2, Prop.DOOR)
    tile_map.set_terrain(3, 3, Terrain.ROCK)  # schon Fels, kein Objekt

    assert tile_map.set_terrain(2, 2, Terrain.ROCK) is True
    assert tile_map.prop(2, 2) is None


def test_changing_open_terrain_keeps_prop() -> None:
    tile_map = TileMap(5, 5)
    tile_map.set_terrain(2, 2, Terrain.STONE)
    tile_map.set_prop(2, 2, Prop.CHEST)

    tile_map.set_terrain(2, 2, Terrain.WOOD)

    assert tile_map.prop(2, 2) is Prop.CHEST


def test_copy_is_independent() -> None:
    tile_map = TileMap(5, 5)
    tile_map.set_terrain(0, 0, Terrain.GRASS)
    tile_map.set_prop(0, 0, Prop.STAIRS)
    clone = tile_map.copy()

    clone.set_terrain(0, 0, Terrain.ROCK)

    assert tile_map.terrain(0, 0) is Terrain.GRASS
    assert tile_map.prop(0, 0) is Prop.STAIRS
    assert clone.prop(0, 0) is None


def test_props_returns_copy() -> None:
    tile_map = TileMap(5, 5)
    tile_map.set_terrain(0, 0, Terrain.GRASS)
    tile_map.set_prop(0, 0, Prop.STAIRS)

    tile_map.props().clear()

    assert tile_map.prop(0, 0) is Prop.STAIRS


def _sample() -> TileMap:
    tile_map = TileMap(6, 4)
    for column, terrain in enumerate(Terrain):
        tile_map.set_terrain(column, 1, terrain)
    tile_map.set_prop(1, 1, Prop.DOOR)
    tile_map.set_prop(4, 1, Prop.CHEST)
    return tile_map


def test_dict_round_trip_through_json() -> None:
    original = _sample()

    data = json.loads(json.dumps(original.to_dict()))
    loaded = TileMap.from_dict(data)

    assert loaded.to_dict() == original.to_dict()
    assert data["felder"][1] == "FSHGWF"
    assert data["objekte"][0] == {"spalte": 1, "zeile": 1, "art": "tuer"}


def _broken(**changes: Any) -> dict[str, Any]:
    data = _sample().to_dict()
    data.update(changes)
    return data


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ([], "Keine MapCaster"),
        ({"format": "etwas"}, "Keine MapCaster"),
        (_broken(version=99), "Unbekannte Version"),
        (_broken(spalten=2), "zwischen"),
        (_broken(felder=["FFFFFF"]), "Anzahl der Zeilen"),
        (_broken(felder=["FFFFFF", "FFF", "FFFFFF", "FFFFFF"]), "falsche Länge"),
        (_broken(felder=["FFFFFF", "FFXFFF", "FFFFFF", "FFFFFF"]), "Unbekannter Untergrund"),
        (_broken(objekte=[{"spalte": 1}]), "Ungültiges Objekt"),
        (_broken(objekte=[{"spalte": 1, "zeile": 1, "art": "drache"}]), "Ungültiges Objekt"),
        (_broken(objekte=[{"spalte": 0, "zeile": 1, "art": "tuer"}]), "auf Fels"),
        (_broken(objekte=[{"spalte": 40, "zeile": 1, "art": "tuer"}]), "auf Fels"),
    ],
)
def test_from_dict_rejects_broken_files(data: Any, message: str) -> None:
    with pytest.raises(TileMapError, match=message):
        TileMap.from_dict(data)


def test_format_marker() -> None:
    assert TileMap(4, 4).to_dict()["format"] == FILE_FORMAT


def test_cells_between_single_cell() -> None:
    assert cells_between((3, 3), (3, 3)) == [(3, 3)]


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ((0, 0), (3, 0), [(0, 0), (1, 0), (2, 0), (3, 0)]),
        ((0, 3), (0, 0), [(0, 3), (0, 2), (0, 1), (0, 0)]),
        ((0, 0), (2, 2), [(0, 0), (1, 1), (2, 2)]),
        ((2, 0), (0, 2), [(2, 0), (1, 1), (0, 2)]),
    ],
)
def test_cells_between_straight_and_diagonal(
    start: tuple[int, int], end: tuple[int, int], expected: list[tuple[int, int]]
) -> None:
    assert cells_between(start, end) == expected


@pytest.mark.parametrize("end", [(7, 2), (-5, 9), (1, -8), (-6, -3)])
def test_cells_between_has_no_gaps(end: tuple[int, int]) -> None:
    cells = cells_between((0, 0), end)

    assert cells[0] == (0, 0)
    assert cells[-1] == end
    # Jeder Schritt geht höchstens ein Feld weit (auch diagonal).
    for (ax, ay), (bx, by) in itertools.pairwise(cells):
        assert max(abs(ax - bx), abs(ay - by)) == 1
    assert len(cells) == max(abs(end[0]), abs(end[1])) + 1


def test_props_must_be_a_list() -> None:
    data = TileMap(4, 4).to_dict() | {"objekte": None}

    with pytest.raises(TileMapError, match="Liste"):
        TileMap.from_dict(data)


def _marked_map() -> TileMap:
    tile_map = TileMap(6, 5)
    tile_map.set_terrain(2, 1, Terrain.WOOD)
    tile_map.set_prop(2, 1, Prop.CHEST)
    return tile_map


@pytest.mark.parametrize(
    ("anchor", "cell"),
    [(Anchor.RIGHT_BOTTOM, (2, 1)), (Anchor.LEFT_TOP, (6, 3)), (Anchor.AROUND, (4, 2))],
)
def test_growing_keeps_everything(anchor: Anchor, cell: tuple[int, int]) -> None:
    bigger = _marked_map().resized(10, 7, anchor)

    assert (bigger.columns, bigger.rows) == (10, 7)
    assert bigger.terrain(*cell) is Terrain.WOOD
    assert bigger.props() == {cell: Prop.CHEST}
    open_cells = [(c, r) for c in range(10) for r in range(7) if bigger.is_open(c, r)]
    assert open_cells == [cell]


def test_shrinking_drops_what_is_outside() -> None:
    assert _marked_map().resized(4, 4, Anchor.RIGHT_BOTTOM).props() == {(2, 1): Prop.CHEST}
    assert _marked_map().resized(4, 4, Anchor.LEFT_TOP).props() == {(0, 0): Prop.CHEST}
    tile_map = TileMap(8, 8)
    tile_map.set_terrain(7, 7, Terrain.WOOD)
    tile_map.set_prop(7, 7, Prop.CHEST)
    smaller = tile_map.resized(5, 5)
    assert smaller.props() == {}
    with pytest.raises(TileMapError):
        tile_map.resized(3, 8)


def test_same_area_stops_at_other_ground_and_doors() -> None:
    tile_map = TileMap(8, 5)
    for column in range(1, 7):
        tile_map.set_terrain(column, 2, Terrain.STONE)
    tile_map.set_prop(4, 2, Prop.DOOR)
    tile_map.set_terrain(1, 1, Terrain.WOOD)

    assert sorted(tile_map.same_area(1, 2)) == [(1, 2), (2, 2), (3, 2)]
    assert sorted(tile_map.same_area(6, 2)) == [(5, 2), (6, 2)]
    assert len(tile_map.same_area(4, 2)) == 6  # auf der Tür: beide Seiten
    assert tile_map.same_area(1, 1) == [(1, 1)]
    assert tile_map.same_area(-1, 0) == []
