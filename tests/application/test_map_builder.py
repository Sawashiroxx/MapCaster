"""Unit-Tests für den Karten-Baukasten (Werkzeuge, Striche, Rückgängig)."""

import pytest

from mapcaster.application.map_builder import (
    DEFAULT_COLUMNS,
    DEFAULT_ROWS,
    MAX_UNDO,
    MapBuilder,
)
from mapcaster.domain.tile_map import Prop, Terrain, TileMap, TileMapError


def _recording(builder: MapBuilder) -> list[TileMap]:
    seen: list[TileMap] = []
    builder.add_listener(seen.append)
    return seen


def test_starts_empty_with_stone_tool() -> None:
    builder = MapBuilder()

    assert (builder.tile_map.columns, builder.tile_map.rows) == (DEFAULT_COLUMNS, DEFAULT_ROWS)
    assert builder.tool is Terrain.STONE
    assert not builder.can_undo


def test_paint_terrain_and_prop() -> None:
    builder = MapBuilder(6, 6)
    seen = _recording(builder)

    builder.paint(1, 1)
    builder.tool = Prop.CHEST
    builder.paint(1, 1)

    assert builder.tile_map.terrain(1, 1) is Terrain.STONE
    assert builder.tile_map.prop(1, 1) is Prop.CHEST
    assert len(seen) == 2


def test_nothing_changes_nothing_reported_nothing_to_undo() -> None:
    builder = MapBuilder(6, 6)
    seen = _recording(builder)
    builder.tool = Prop.CHEST

    builder.paint(1, 1)  # Objekt auf Fels geht nicht
    builder.tool = Terrain.ROCK
    builder.paint(2, 2)  # schon Fels
    builder.paint(99, 99)  # außerhalb

    assert seen == []
    assert not builder.can_undo


def test_erase_removes_prop_first_then_terrain() -> None:
    builder = MapBuilder(6, 6)
    builder.paint(2, 2)
    builder.tool = Prop.TORCH
    builder.paint(2, 2)

    builder.erase(2, 2)
    assert builder.tile_map.prop(2, 2) is None
    assert builder.tile_map.terrain(2, 2) is Terrain.STONE

    builder.erase(2, 2)
    assert builder.tile_map.terrain(2, 2) is Terrain.ROCK


def test_one_stroke_is_one_undo_step() -> None:
    builder = MapBuilder(8, 8)

    builder.begin_stroke()
    for column in range(5):
        builder.paint(column, 0)
    builder.end_stroke()
    builder.begin_stroke()
    builder.paint(0, 3)
    builder.end_stroke()

    assert builder.undo() is True
    assert builder.tile_map.terrain(0, 3) is Terrain.ROCK
    assert builder.tile_map.terrain(4, 0) is Terrain.STONE
    assert builder.undo() is True
    assert all(builder.tile_map.terrain(c, 0) is Terrain.ROCK for c in range(5))
    assert builder.undo() is False


def test_stroke_without_change_adds_no_undo_step() -> None:
    builder = MapBuilder(8, 8)
    builder.tool = Terrain.ROCK

    builder.begin_stroke()
    builder.paint(0, 0)
    builder.end_stroke()

    assert not builder.can_undo


def test_paint_outside_a_stroke_is_its_own_step() -> None:
    builder = MapBuilder(8, 8)

    builder.paint(0, 0)
    builder.paint(1, 0)

    builder.undo()
    assert builder.tile_map.terrain(0, 0) is Terrain.STONE
    assert builder.tile_map.terrain(1, 0) is Terrain.ROCK


def test_undo_notifies() -> None:
    builder = MapBuilder(8, 8)
    builder.paint(0, 0)
    seen = _recording(builder)

    builder.undo()

    assert seen == [builder.tile_map]


def test_undo_is_limited() -> None:
    builder = MapBuilder(MAX_UNDO + 10, 4)
    for column in range(MAX_UNDO + 10):
        builder.paint(column, 0)

    steps = 0
    while builder.undo():
        steps += 1

    assert steps == MAX_UNDO
    # Die ältesten Schritte sind weg, deren Felder bleiben gemalt.
    assert builder.tile_map.terrain(9, 0) is Terrain.STONE
    assert builder.tile_map.terrain(10, 0) is Terrain.ROCK


def test_new_map_and_load_clear_undo() -> None:
    builder = MapBuilder(8, 8)
    builder.paint(0, 0)
    seen = _recording(builder)

    builder.new_map(10, 5)

    assert (builder.tile_map.columns, builder.tile_map.rows) == (10, 5)
    assert not builder.can_undo
    assert len(seen) == 1


def test_invalid_new_map_keeps_old_one() -> None:
    builder = MapBuilder(8, 8)
    builder.paint(0, 0)

    with pytest.raises(TileMapError):
        builder.new_map(1, 1)

    assert builder.tile_map.terrain(0, 0) is Terrain.STONE
    assert builder.can_undo


def test_painting_on_after_undo_is_a_step_of_its_own() -> None:
    builder = MapBuilder(6, 6)
    builder.begin_stroke()
    builder.paint(1, 1)
    builder.undo()

    builder.paint(2, 2)

    assert builder.can_undo
    builder.undo()
    assert not builder.tile_map.is_open(2, 2)
