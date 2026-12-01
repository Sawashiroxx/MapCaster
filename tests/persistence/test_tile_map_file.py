"""Integrationstests: Baukasten-Karten speichern und laden."""

from pathlib import Path

import pytest

from mapcaster.domain.tile_map import Prop, Terrain, TileMap
from mapcaster.persistence.tile_map_file import TileMapFileError, load_tile_map, save_tile_map


def _map() -> TileMap:
    tile_map = TileMap(6, 5)
    tile_map.set_terrain(2, 2, Terrain.WATER)
    tile_map.set_terrain(3, 2, Terrain.STONE)
    tile_map.set_prop(3, 2, Prop.TORCH)
    return tile_map


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "höhle.mcmap"

    save_tile_map(path, _map())
    loaded = load_tile_map(path)

    assert loaded.to_dict() == _map().to_dict()
    assert path.read_text(encoding="utf-8").startswith("{")


def test_save_into_missing_folder_fails_clearly(tmp_path: Path) -> None:
    with pytest.raises(TileMapFileError, match="nicht gespeichert"):
        save_tile_map(tmp_path / "fehlt" / "x.mcmap", _map())


@pytest.mark.parametrize("content", [b"{kaputt", b'{"format": "anderes"}', b"\xff\xfe\x00", b"[]"])
def test_broken_files_fail_clearly(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "x.mcmap"
    path.write_bytes(content)

    with pytest.raises(TileMapFileError, match="nicht als Baukasten"):
        load_tile_map(path)


def test_missing_file_fails_clearly(tmp_path: Path) -> None:
    with pytest.raises(TileMapFileError, match="nicht als Baukasten"):
        load_tile_map(tmp_path / "gibt-es-nicht.mcmap")


def test_shipped_sample_project_loads() -> None:
    root = Path(__file__).resolve().parents[2]
    tile_map = load_tile_map(root / "src" / "mapcaster" / "ui" / "assets" / "beispielkarte.mcmap")

    assert (tile_map.columns, tile_map.rows) == (25, 18)
    assert tile_map.prop(16, 2) is Prop.PILLAR
