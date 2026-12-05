"""Reiseweg auf der Weltkarte: Waben, Tage, Tisch, Nebel und Szene."""

import itertools
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster import world_setup
from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.travel_board import TravelBoard
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.hex_map import hex_center, hex_distance, hex_line
from mapcaster.domain.travel import Route, WorldGrid, days_text
from mapcaster.domain.version import Version
from mapcaster.persistence.scene_file import load_scene
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.world_window import WorldWindow

WORLD = WorldGrid(20.0, 12, 10)


def test_lines_go_from_neighbor_to_neighbor() -> None:
    for start, end in (((0, 0), (9, 7)), ((5, 5), (1, 2)), ((3, 3), (3, 3)), ((2, 1), (8, 1))):
        line = hex_line(start, end)
        assert (line[0], line[-1]) == (start, end)
        assert len(line) == hex_distance(start, end) + 1
        assert all(hex_distance(a, b) == 1 for a, b in itertools.pairwise(line))


def test_route_rules_and_days() -> None:
    route = Route(((0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0)), hexes_per_day=4)
    assert (route.steps, route.days) == (5, 1.25)
    assert days_text(route.days) == "1,5 Tage"  # halbe Tage reichen
    assert days_text(1.0) == "1 Tag"
    assert days_text(3.0) == "3 Tage"
    assert days_text(0.25) == "0,5 Tage"
    with pytest.raises(ValueError, match="Nachbar"):
        Route(((0, 0), (3, 3)))
    with pytest.raises(ValueError, match="Waben pro Tag"):
        Route(hexes_per_day=0)
    with pytest.raises(ValueError):
        WorldGrid(1.0, 5, 5)


def _click(board: TravelBoard, cell: tuple[int, int]) -> None:
    board.click(*hex_center(*cell, WORLD.hex_size))


def test_board_follows_clicks_steps_back_and_forgets_on_a_new_map() -> None:
    board = TravelBoard()
    _click(board, (1, 1))
    assert not board.route.cells  # ohne Weltkarte nichts
    board.set_world(WORLD)
    _click(board, (1, 1))
    _click(board, (5, 1))  # Lücke wird zum kürzesten Weg
    assert board.route.cells == ((1, 1), (2, 1), (3, 1), (4, 1), (5, 1))
    _click(board, (4, 1))  # vorletzte Wabe: Schritt zurück
    assert board.route.cells[-1] == (4, 1)
    _click(board, (40, 40))  # außerhalb der Karte
    assert board.route.steps == 3
    board.set_speed(2)
    assert board.route.days == 1.5
    with pytest.raises(ValueError):
        board.set_speed(0)
    board.start_new_map(None)  # type: ignore[arg-type]
    assert board.world is None
    assert not board.route.cells
    assert board.route.hexes_per_day == 2  # das Tempo bleibt
    board.restore(WORLD, Route(((50, 50),)))  # passt nicht zur Karte: kein Weg
    assert not board.route.cells


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def _world_on_table(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[DmWindow, object, Workspace]:
    monkeypatch.setattr(world_setup, "world_image_path", lambda: tmp_path / "welt-karte.png")
    tools = Workspace()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    dm.world_requested.emit()
    window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, WorldWindow) and w.isVisible()
    )
    qtbot.addWidget(window)
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: True)
    window.show_on_table_requested.emit()
    return dm, beamer, tools


def test_travel_on_the_table_stays_under_the_fog_and_survives_a_scene(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, tools = _world_on_table(qtbot, qapp, tmp_path, monkeypatch)
    panel = dm.travel_panel
    assert tools.travel.world is not None
    assert panel.isVisibleTo(dm)
    size = tools.travel.world.hex_size

    foggy = beamer.map_view.grab().toImage()  # type: ignore[attr-defined]
    panel.tool_action.trigger()
    for cell in ((3, 3), (9, 3)):
        dm.map_view.route_clicked.emit(*hex_center(*cell, size))
    assert tools.travel.route.steps == 6
    assert panel.info_label.text() == "6 Waben, 1,5 Tage"
    assert beamer.map_view.route  # type: ignore[attr-defined]
    # Im Nebel: Der Weg verrät nichts.
    assert beamer.map_view.grab().toImage() == foggy  # type: ignore[attr-defined]
    tools.fog.reveal_all()
    assert beamer.map_view.grab().toImage() != foggy  # type: ignore[attr-defined]

    dm.scene_save_chosen.emit(str(tmp_path / "reise.mcscene"))
    saved = load_scene(tmp_path / "reise.mcscene")
    assert saved.world == tools.travel.world
    assert saved.route == tools.travel.route

    route = tools.travel.route
    dm.map_file_chosen.emit(str(tmp_path / "welt-karte.png"))  # als normale Karte
    assert tools.travel.world is None
    assert not panel.isVisibleTo(dm)
    dm.scene_open_chosen.emit(str(tmp_path / "reise.mcscene"))
    assert tools.travel.route == route
    assert panel.isVisibleTo(dm)
