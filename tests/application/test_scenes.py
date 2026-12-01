"""Tests für das Festhalten und Wiederherstellen von Szenen."""

import dataclasses
from pathlib import Path

import pytest

from mapcaster.application.fog_tools import FogEditor
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.scenes import SceneError, SceneKeeper
from mapcaster.application.table_view import TableView
from mapcaster.application.token_board import TokenBoard
from mapcaster.application.wall_board import WallBoard
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec


class FakeReader:
    def __init__(self, size: tuple[int, int] = (400, 300)) -> None:
        self.size = size

    def read_size(self, _path: Path) -> tuple[int, int]:
        return self.size


class Sitting:
    """Eine Spielsitzung wie in app.py: Karte laden setzt Nebel und Ausschnitt neu."""

    def __init__(self, reader: FakeReader, *, calibrated: bool = True) -> None:
        self.session = MapSession(reader)
        self.fog = FogEditor()
        self.table = TableView(40.0 if calibrated else None)
        self.tokens = TokenBoard()
        self.walls = WallBoard()
        self.session.add_listener(self.fog.start_new_map)
        self.session.add_listener(self.table.start_new_map)
        self.session.add_listener(self.tokens.start_new_map)
        self.session.add_listener(self.walls.start_new_map)
        self.keeper = SceneKeeper(self.session, self.fog, self.table, self.tokens, self.walls)


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "gruft.png"
    path.write_bytes(b"egal, der FakeReader liest nicht")
    return path


def test_capture_without_map_is_none() -> None:
    assert Sitting(FakeReader()).keeper.capture() is None


def test_scene_round_trip_restores_everything(map_file: Path) -> None:
    before = Sitting(FakeReader())
    before.session.load_map(map_file)
    before.fog.reveal_all()
    assert before.fog.fog is not None
    before.fog.fog.hide_rect(0, 0, 100, 100)
    before.table.set_grid(70, 5, 6)
    before.table.set_show_grid(True)
    before.table.set_true_scale(True)
    before.table.move_center(30, -20)
    goblin = before.tokens.add("Goblin 1", size=1.0, color="#1e9e57", x=50, y=60)
    before.tokens.set_hidden(goblin.token_id, True)
    before.walls.draw(0, 0, 100, 0, None)
    scene = before.keeper.capture()
    assert scene is not None

    after = Sitting(FakeReader())
    assert after.keeper.apply(scene) is True

    assert after.fog.fog is not None
    assert after.fog.fog.cells == scene.fog.cells
    assert after.table.state.grid == GridSpec(70, 5, 6)
    assert after.table.state.show_grid
    assert after.table.state.true_scale
    assert after.table.state.center == (230.0, 130.0)
    assert after.tokens.tokens == scene.tokens
    assert after.tokens.tokens[0].hidden
    assert after.walls.walls == scene.walls
    assert len(scene.walls) == 1


def test_true_scale_stays_off_without_calibration(map_file: Path) -> None:
    before = Sitting(FakeReader())
    before.session.load_map(map_file)
    before.table.set_true_scale(True)
    scene = before.keeper.capture()
    assert scene is not None

    after = Sitting(FakeReader(), calibrated=False)
    after.keeper.apply(scene)

    assert not after.table.state.true_scale


def test_changed_map_size_keeps_grid_but_resets_fog(map_file: Path) -> None:
    before = Sitting(FakeReader((400, 300)))
    before.session.load_map(map_file)
    before.fog.reveal_all()
    before.table.set_grid(50, 0, 0)
    scene = before.keeper.capture()
    assert scene is not None

    after = Sitting(FakeReader((800, 600)))

    assert after.keeper.apply(scene) is False
    assert after.table.state.grid.cell_px == 50
    assert after.fog.fog is not None
    assert after.fog.fog.revealed_fraction() == 0.0


def test_missing_map_raises_and_keeps_current_map(map_file: Path, tmp_path: Path) -> None:
    sitting = Sitting(FakeReader())
    sitting.session.load_map(map_file)
    scene = sitting.keeper.capture()
    assert scene is not None
    gone = dataclasses.replace(scene, map_path=tmp_path / "weg.png")

    with pytest.raises(SceneError, match="lässt sich nicht öffnen") as caught:
        sitting.keeper.apply(gone)

    assert isinstance(caught.value.__cause__, MapLoadError)
    assert sitting.session.current_map is not None
    assert sitting.session.current_map.source == map_file


def test_fog_restore_needs_a_map() -> None:
    with pytest.raises(ValueError, match="Ohne Karte"):
        FogEditor().restore(FogLayer(10, 10).snapshot())


def test_invalid_tokens_raise_scene_error(map_file: Path) -> None:
    sitting = Sitting(FakeReader())
    sitting.session.load_map(map_file)
    sitting.tokens.add("A", size=1.0, color="#1e9e57", x=1, y=1)
    scene = sitting.keeper.capture()
    assert scene is not None
    doubled = dataclasses.replace(scene, tokens=scene.tokens * 2)

    with pytest.raises(SceneError, match="Figuren oder Wände"):
        sitting.keeper.apply(doubled)
