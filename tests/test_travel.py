"""Reiseweg auf der Weltkarte: Waben, Tage, Tisch, Nebel und Szene."""

import dataclasses
import itertools
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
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


def _world_on_table(  # noqa: PLR0913 - Testaufbau mit Schaltern
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    grid: bool = False,
    autosave: Path | None = None,
) -> tuple[DmWindow, object, Workspace]:
    monkeypatch.setattr(world_setup, "world_image_path", lambda: tmp_path / "welt-karte.png")
    tools = Workspace(autosave_file=autosave)
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    tools.table.set_show_grid(grid)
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


def test_label_only_on_the_table_when_the_end_is_revealed_and_tools_exclude(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, tools = _world_on_table(qtbot, qapp, tmp_path, monkeypatch)
    assert tools.travel.world is not None
    size = tools.travel.world.hex_size
    panel = dm.travel_panel
    panel.tool_action.trigger()
    for cell in ((1, 3), (4, 3)):
        dm.map_view.route_clicked.emit(*hex_center(*cell, size))
    view = beamer.map_view  # type: ignore[attr-defined]
    assert dm.map_view._route_label  # am Laptop immer
    assert view._route_label == ""  # Ziel im Nebel: nichts verraten
    tools.fog.reveal_all()
    assert view._route_label == "3 Waben, 1 Tag"

    dm.fog_panel.tool_actions[0].trigger()  # Nebel-Pinsel
    assert not panel.tool_action.isChecked()  # Einzeichnen ist aus

    answers = iter([False, True])
    monkeypatch.setattr(dm, "ask_yes_no", lambda *_args: next(answers))
    panel.clear_action.trigger()
    assert tools.travel.route.steps == 3  # abgelehnt: bleibt
    panel.clear_action.trigger()
    assert not tools.travel.route.cells


def test_routes_along_the_edge_stay_on_the_map_and_bad_routes_cost_only_the_route(
    tmp_path: Path,
) -> None:
    board = TravelBoard()
    world = WorldGrid(20.0, 6, 6)
    board.set_world(world)
    for cell in ((5, 5), (5, 3), (5, 0)):
        board.click(*hex_center(*cell, 20.0))
    assert all(world.contains(cell) for cell in board.route.cells)

    from mapcaster.persistence.scene_file import _world  # noqa: PLC0415 - nur hier

    loaded = _world(
        {"hex_size": 20.0, "columns": 6, "rows": 6, "route": [[5, 5], [6, 4], [5, 3]]}, Path()
    )
    assert loaded["world"] == world
    assert loaded["route"] == Route()


def test_the_square_grid_comes_back_after_the_world_map(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, _beamer, tools = _world_on_table(qtbot, qapp, tmp_path, monkeypatch, grid=True)
    assert not tools.table.state.show_grid
    other = tmp_path / "gruft.png"
    image = QImage(300, 200, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    assert image.save(str(other))
    dm.map_file_chosen.emit(str(other))
    assert tools.table.state.show_grid  # wie vor der Weltkarte: an


def test_places_open_their_scene_and_the_world_comes_back(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mapcaster.domain.hex_map import HexMap, HexTerrain  # noqa: PLC0415
    from mapcaster.persistence.world_file import load_world, save_world  # noqa: PLC0415

    # Dungeon-Szene vorbereiten: eigene Karte mit gespeicherter Szene.
    dm, beamer, tools = _world_on_table(qtbot, qapp, tmp_path, monkeypatch)
    dungeon_png = tmp_path / "gruft.png"
    image = QImage(400, 300, QImage.Format.Format_RGB32)
    image.fill(QColor("gray"))
    assert image.save(str(dungeon_png))
    dm.map_file_chosen.emit(str(dungeon_png))
    dm.scene_save_chosen.emit(str(tmp_path / "gruft.mcscene"))

    # Weltkarte mit Ort (3, 3) -> Gruft.
    world = HexMap(8, 6)
    world.set_terrain(3, 3, HexTerrain.PLAINS)
    world.set_link(3, 3, str(tmp_path / "gruft.mcscene"))
    save_world(tmp_path / "welt.mcworld", world)
    assert load_world(tmp_path / "welt.mcworld").links() == world.links()
    window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, WorldWindow) and w.isVisible()
    )
    window.open_file_chosen.emit(str(tmp_path / "welt.mcworld"))
    window.show_on_table_requested.emit()
    assert tools.travel.world is not None
    size = tools.travel.world.hex_size
    tools.fog.reveal_all()
    panel = dm.travel_panel
    panel.tool_action.trigger()
    dm.map_view.route_clicked.emit(*hex_center(2, 2, size))
    dm.map_view.route_clicked.emit(*hex_center(4, 2, size))
    route = tools.travel.route
    assert route.steps == 2

    panel.open_action.trigger()
    assert not panel.tool_action.isChecked()
    assert dm.map_view._route_tool  # Klicks gehen weiter an die Reise
    infos: list[str] = []
    monkeypatch.setattr(dm, "show_info", infos.append)
    dm.map_view.route_clicked.emit(*hex_center(1, 1, size))  # ohne Szene
    assert "keine Szene" in infos[-1]
    dm.map_view.route_clicked.emit(*hex_center(3, 3, size))
    current = tools.travel.world
    assert current is None  # jetzt die Gruft
    assert dm.world_return_panel.isVisibleTo(dm)

    dm.world_return_panel.return_action.trigger()
    assert tools.travel.world is not None
    assert tools.travel.route == route  # Weg wie vorher
    assert tools.travel.world.link((3, 3)) == str(tmp_path / "gruft.mcscene")
    assert tools.fog.fog is not None
    assert tools.fog.fog.revealed_fraction() == 1.0  # Nebel wie vorher
    assert not dm.world_return_panel.isVisibleTo(dm)
    del beamer


def _fresh_start(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> DmWindow:
    """Startet MapCaster ein zweites Mal (wie nach einem Absturz)."""
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "t.json")
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), Workspace())
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    dm.show()
    return dm


def test_dungeon_progress_is_saved_on_return_and_the_world_copy_is_kept_safe(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mapcaster import travel_setup  # noqa: PLC0415
    from mapcaster.domain.hex_map import HexMap, HexTerrain  # noqa: PLC0415
    from mapcaster.persistence.world_file import save_world  # noqa: PLC0415
    from mapcaster.scene_setup import keep_map_with_scene  # noqa: PLC0415

    return_file = tmp_path / "rueckweg" / "weltkarte-rueckweg.mcscene"
    monkeypatch.setattr(travel_setup, "world_return_file", lambda _tools: return_file)
    dm, beamer, tools = _world_on_table(qtbot, qapp, tmp_path, monkeypatch)
    gruft_png = tmp_path / "gruft.png"
    image = QImage(400, 300, QImage.Format.Format_RGB32)
    image.fill(QColor("gray"))
    assert image.save(str(gruft_png))
    dm.map_file_chosen.emit(str(gruft_png))
    gruft = tmp_path / "gruft.mcscene"
    dm.scene_save_chosen.emit(str(gruft))
    world = HexMap(8, 6)
    world.set_terrain(3, 3, HexTerrain.PLAINS)
    world.set_link(3, 3, str(gruft))
    save_world(tmp_path / "welt.mcworld", world)
    window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, WorldWindow) and w.isVisible()
    )
    window.open_file_chosen.emit(str(tmp_path / "welt.mcworld"))
    window.show_on_table_requested.emit()
    assert tools.travel.world is not None
    size = tools.travel.world.hex_size
    dm.travel_panel.open_action.trigger()
    dm.map_view.route_clicked.emit(*hex_center(3, 3, size))
    assert tools.travel.world is None  # in der Gruft
    assert return_file.is_file()

    # Absturz mitten im Ort: Beim nächsten Start ist der Rückweg wieder da.
    assert _fresh_start(qtbot, qapp, tmp_path).world_return_panel.isVisible()

    # Die gesicherte Weltkarte ist eine Kopie, die MapCaster überschreibt:
    # Wer sie speichert, bekommt eine eigene Kopie neben die Szene.
    saved = load_scene(return_file)
    copy = return_file.with_name("weltkarte-rueckweg-karte.png")
    copy.write_bytes(saved.map_path.read_bytes())
    saved = dataclasses.replace(saved, map_path=copy)
    kept = keep_map_with_scene(
        saved, tmp_path / "welt.mcscene", tmp_path / "rueckweg" / "a.mcscene"
    )
    assert kept.map_path == tmp_path / "welt-karte.png"
    assert kept.map_path.is_file()

    # Fortschritt in der Gruft: Beim Zurückgehen speichern.
    before = load_scene(gruft)
    tools.fog.reveal_all()
    questions: list[str] = []
    monkeypatch.setattr(dm, "ask_yes_no", lambda title, _text: questions.append(title) or True)
    dm.world_return_panel.return_action.trigger()
    assert questions == ["Ort speichern"]
    assert tools.travel.world is not None  # zurück auf der Weltkarte
    after = load_scene(gruft)
    assert after != before
    assert not return_file.exists()  # erledigt: kein Rückweg mehr beim nächsten Start

    # Nichts geändert: keine Frage.
    dm.travel_panel.open_action.trigger()
    dm.map_view.route_clicked.emit(*hex_center(3, 3, size))
    dm.world_return_panel.return_action.trigger()
    assert questions == ["Ort speichern"]
    del beamer


def test_links_survive_moving_the_campaign_folder(tmp_path: Path) -> None:
    import json  # noqa: PLC0415
    import shutil  # noqa: PLC0415

    from mapcaster.domain.hex_map import HexMap  # noqa: PLC0415
    from mapcaster.persistence.world_file import load_world, save_world  # noqa: PLC0415

    old = tmp_path / "alt"
    (old / "orte").mkdir(parents=True)
    (old / "orte" / "gruft.mcscene").write_text("{}", encoding="utf-8")
    world = HexMap(4, 4)
    world.set_link(1, 1, str(old / "orte" / "gruft.mcscene"))
    save_world(old / "welt.mcworld", world)
    stored = json.loads((old / "welt.mcworld").read_text(encoding="utf-8"))
    assert str(old) not in json.dumps(stored)  # relativ gespeichert

    new = tmp_path / "neu"
    shutil.move(old, new)
    assert load_world(new / "welt.mcworld").links() == {(1, 1): str(new / "orte" / "gruft.mcscene")}

    # Ältere Datei mit absolutem Pfad eines anderen Rechners: Name daneben finden.
    stored["szenen"][0]["datei"] = r"C:\Kampagne\gruft.mcscene"
    (new / "orte" / "welt.mcworld").write_text(json.dumps(stored), encoding="utf-8")
    loaded = load_world(new / "orte" / "welt.mcworld")
    assert loaded.links() == {(1, 1): str(new / "orte" / "gruft.mcscene")}


def test_opening_a_place_while_a_return_is_open_asks_and_keeps_the_old_world(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mapcaster.domain.hex_map import HexMap, HexTerrain  # noqa: PLC0415
    from mapcaster.persistence.world_file import save_world  # noqa: PLC0415
    from mapcaster.scene_setup import RETURN_FILE_NAME, history_folder  # noqa: PLC0415

    autosave = tmp_path / "config" / "zuletzt.mcscene"
    dm, beamer, tools = _world_on_table(qtbot, qapp, tmp_path, monkeypatch, autosave=autosave)
    gruft_png = tmp_path / "gruft.png"
    image = QImage(400, 300, QImage.Format.Format_RGB32)
    image.fill(QColor("gray"))
    assert image.save(str(gruft_png))
    dm.map_file_chosen.emit(str(gruft_png))
    gruft = tmp_path / "gruft.mcscene"
    dm.scene_save_chosen.emit(str(gruft))
    world = HexMap(8, 6)
    world.set_terrain(3, 3, HexTerrain.PLAINS)
    world.set_link(3, 3, str(gruft))
    save_world(tmp_path / "welt.mcworld", world)
    window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, WorldWindow) and w.isVisible()
    )
    window.open_file_chosen.emit(str(tmp_path / "welt.mcworld"))
    window.show_on_table_requested.emit()
    assert tools.travel.world is not None
    size = tools.travel.world.hex_size

    # Ein Rückweg ist noch offen, z. B. weil diese Weltkarte selbst ein Ort ist.
    return_file = autosave.with_name(RETURN_FILE_NAME)
    dm.scene_save_chosen.emit(str(return_file))
    old = load_scene(return_file)
    questions: list[str] = []
    answer = [False]

    def ask(title: str, _text: str, *_a: object) -> bool:
        questions.append(title)
        return answer[0]

    monkeypatch.setattr(dm, "ask_yes_no", ask)

    dm.travel_panel.open_action.trigger()
    dm.map_view.route_clicked.emit(*hex_center(3, 3, size))
    assert questions == ["Ort öffnen"]
    assert tools.travel.world is not None  # Nein: nichts passiert

    answer[0] = True
    assert dm.travel_panel.open_action.isChecked()  # noch an: gleich nochmal klicken
    dm.map_view.route_clicked.emit(*hex_center(3, 3, size))
    assert tools.travel.world is None  # in der Gruft
    kept = [load_scene(f) for f in history_folder(autosave).glob("*.mcscene")]
    assert old.world is not None
    assert any(scene.world == old.world for scene in kept)
    del beamer
