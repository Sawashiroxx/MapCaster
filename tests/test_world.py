"""Welt-Baukasten: Hexfelder, Datei, Malen, Zeichnen und "Auf den Tisch"."""

import itertools
import json
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog
from pytestqt.qtbot import QtBot

from mapcaster import world_setup
from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.travel_board import TravelBoard
from mapcaster.application.updates import ReleaseInfo
from mapcaster.application.world_builder import WorldBuilder
from mapcaster.domain.hex_map import (
    MAX_LABEL_LENGTH,
    HexMap,
    HexMapError,
    HexTerrain,
    Site,
    Way,
    edge,
    hex_at,
    hex_center,
    hex_distance,
    hex_line,
    image_size,
)
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.persistence.world_file import WorldFileError, load_world, save_world
from mapcaster.ui.hex_renderer import COLORS, render_hex_map, update_hex_image
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.world_window import WorldWindow


def _island() -> HexMap:
    world = HexMap(8, 6)
    for row in range(1, 5):
        for column in range(1, 7):
            world.set_terrain(column, row, HexTerrain.PLAINS)
    world.set_terrain(3, 2, HexTerrain.MOUNTAINS)
    world.set_site(4, 3, Site.CITY)
    world.set_label(4, 3, "  Tiefen   wacht ")
    for first, second in (((2, 3), (3, 3)), ((3, 3), (4, 3)), ((4, 3), (5, 3))):
        world.set_way(Way.ROAD, first, second)
    return world


# --- Waben -----------------------------------------------------------------


def test_every_pixel_finds_its_own_hex() -> None:
    for row in range(8):
        for column in range(8):
            x, y = hex_center(column, row, 20)
            for dx, dy in ((0, 0), (8, 6), (-9, 4), (5, -10), (0, -17), (-16, 0)):
                assert hex_at(x + dx, y + dy, 20) == (column, row)


def test_neighbors_and_distance_follow_the_offset_rows() -> None:
    world = HexMap(6, 6)
    assert sorted(world.neighbors(2, 2)) == [(1, 1), (1, 2), (1, 3), (2, 1), (2, 3), (3, 2)]
    assert sorted(world.neighbors(2, 1)) == [(1, 1), (2, 0), (2, 2), (3, 0), (3, 1), (3, 2)]
    assert sorted(world.neighbors(0, 0)) == [(0, 1), (1, 0)]
    assert all(hex_distance((2, 1), cell) == 1 for cell in world.neighbors(2, 1))
    assert hex_distance((0, 0), (5, 5)) == 8


def test_fill_area_names_and_sizes() -> None:
    world = _island()
    assert len(world.same_area(1, 1)) == 6 * 4 - 1  # ohne den Berg
    assert world.label(4, 3) == "Tiefen wacht"  # Leerzeichen geglättet
    with pytest.raises(HexMapError, match="Name"):
        world.set_label(1, 1, "x" * (MAX_LABEL_LENGTH + 1))
    assert world.set_label(4, 3, " ")  # leer entfernt den Namen
    assert world.labels() == {}
    with pytest.raises(HexMapError):
        HexMap(3, 10)
    assert image_size(10, 4, 20) == (364, 130)


def test_file_round_trip_and_broken_files(tmp_path: Path) -> None:
    world = _island()
    path = tmp_path / "welt.mcworld"
    save_world(path, world)
    loaded = load_world(path)
    assert loaded.to_dict() == world.to_dict()
    data = json.loads(path.read_text(encoding="utf-8"))
    for broken in (
        {**data, "format": "x"},
        {**data, "felder": data["felder"][:-1]},
        {**data, "felder": ["?" * 8] * 6},
        {**data, "orte": [{"spalte": 99, "zeile": 0, "art": "stadt"}]},
        {**data, "orte": [{"spalte": 1, "zeile": 1, "art": "raumschiff"}]},
        {**data, "namen": [{"spalte": 1, "zeile": 1, "text": 5}]},
    ):
        path.write_text(json.dumps(broken), encoding="utf-8")
        with pytest.raises(WorldFileError):
            load_world(path)


# --- Baukasten ---------------------------------------------------------------


def test_builder_strokes_fill_erase_and_undo() -> None:
    builder = WorldBuilder(10, 8)
    builder.tool = HexTerrain.FOREST
    builder.begin_stroke()
    for column in range(3):
        builder.paint(column, 0)
    builder.end_stroke()
    assert [builder.hex_map.terrain(c, 0) for c in range(4)] == [HexTerrain.FOREST] * 3 + [
        HexTerrain.SEA
    ]
    builder.tool = Site.CASTLE
    builder.fill(1, 0)  # Ort nur auf die eine Wabe
    assert builder.hex_map.sites() == {(1, 0): Site.CASTLE}
    builder.erase(1, 0)  # erst der Ort
    assert builder.hex_map.terrain(1, 0) is HexTerrain.FOREST
    builder.erase(1, 0)  # dann Meer
    assert builder.hex_map.terrain(1, 0) is HexTerrain.SEA
    builder.tool = HexTerrain.DESERT
    builder.fill(5, 5)  # ganzes Meer wird Wüste
    assert builder.hex_map.terrain(9, 7) is HexTerrain.DESERT
    for _step in range(4):
        assert builder.undo()
    assert builder.hex_map.terrain(0, 0) is HexTerrain.FOREST
    assert builder.undo()  # der ganze Strich auf einmal
    assert builder.hex_map.terrain(0, 0) is HexTerrain.SEA
    assert not builder.undo()


# --- Zeichnen ----------------------------------------------------------------


def test_coast_sites_and_partial_redraw(qapp: QApplication) -> None:
    del qapp
    world = _island()
    full = render_hex_map(world, 20)
    x, y = hex_center(0, 2, 20)
    assert full.pixelColor(round(x), round(y)) == COLORS[HexTerrain.SEA]
    # Zwischen Meer (0, 2) und Ebene (1, 2) liegt die Küstenlinie.
    edge = (x + 20 * 0.866, y)
    assert full.pixelColor(round(edge[0]), round(edge[1])).value() < COLORS[HexTerrain.SEA].value()

    changed = world.copy()
    changed.set_terrain(5, 3, HexTerrain.FOREST)
    changed.set_site(2, 1, Site.CAVE)
    changed.set_way(Way.RIVER, (5, 3), (5, 2))
    patched = render_hex_map(world, 20)
    update_hex_image(patched, changed, 20, [(5, 3), (2, 1), (5, 2)])
    whole = render_hex_map(changed, 20)

    # Kanten werden beim Teil-Zeichnen minimal anders geglättet (höchstens wenige von 255).
    def gap(x: int, y: int) -> int:
        a, b = patched.pixelColor(x, y), whole.pixelColor(x, y)
        return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue()))

    worst = max(gap(x, y) for y in range(whole.height()) for x in range(whole.width()))
    assert worst <= 6
    stale = render_hex_map(world, 20)  # ohne Neuzeichnen: deutlich anders
    assert stale.pixelColor(*map(round, hex_center(5, 3, 20))) != whole.pixelColor(
        *map(round, hex_center(5, 3, 20))
    )


# --- Fenster und Tisch -------------------------------------------------------


def _click(window: WorldWindow, cell: tuple[int, int], button: Qt.MouseButton) -> None:
    canvas = window.canvas
    transform = canvas._transform()  # Bildlage für den Klick
    assert transform is not None
    size = canvas._size
    x, y = transform.to_view(*hex_center(*cell, size))
    QTest.mouseClick(canvas, button, Qt.KeyboardModifier.NoModifier, QPointF(x, y).toPoint())


def test_window_paints_names_and_erases(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    builder = WorldBuilder(12, 9)
    window = WorldWindow(builder)
    qtbot.addWidget(window)
    # Beim Aufräumen fragt das Fenster sonst nach ungespeicherten Änderungen.
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: True)
    window.resize(1200, 800)
    window.show()
    qtbot.waitExposed(window)
    window.tool_actions[HexTerrain.MOUNTAINS].trigger()
    _click(window, (4, 4), Qt.MouseButton.LeftButton)
    assert builder.hex_map.terrain(4, 4) is HexTerrain.MOUNTAINS
    assert window.windowTitle().endswith("*")

    monkeypatch.setattr(QInputDialog, "getText", lambda *_a, **_k: ("Grauzahn", True))
    window.mode_actions[window.canvas._mode.NAME].trigger()
    _click(window, (4, 4), Qt.MouseButton.LeftButton)
    assert builder.hex_map.label(4, 4) == "Grauzahn"

    window.mode_actions[window.canvas._mode.BRUSH].trigger()
    _click(window, (4, 4), Qt.MouseButton.RightButton)
    assert builder.hex_map.terrain(4, 4) is HexTerrain.SEA
    qtbot.waitUntil(lambda: not window.render_pending)


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def test_world_goes_on_the_table_in_fog_without_grid(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world_setup, "world_image_path", lambda: tmp_path / "welt-karte.png")
    tools = Workspace()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    session = MapSession(QtImageSizeReader())
    dm, beamer = start_ui(qapp, service, session, _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    tools.table.set_show_grid(True)
    dm.world_requested.emit()
    window = next(
        w for w in QApplication.topLevelWidgets() if isinstance(w, WorldWindow) and w.isVisible()
    )
    qtbot.addWidget(window)
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: True)
    window.show_on_table_requested.emit()

    battle_map = session.current_map
    assert battle_map is not None
    assert battle_map.source == tmp_path / "welt-karte.png"
    assert not tools.table.state.show_grid
    assert tools.fog.fog is not None
    assert tools.fog.fog.revealed_fraction() == 0.0  # Spieler sehen erst nichts
    beamer_image = beamer.map_view.grab().toImage()
    middle = beamer_image.pixelColor(beamer_image.width() // 2, beamer_image.height() // 2)
    assert middle == QColor("black")


def test_roads_and_rivers_join_neighbors_save_and_draw(qapp: QApplication, tmp_path: Path) -> None:
    del qapp
    builder = WorldBuilder(10, 8)
    builder.tool = Way.ROAD
    builder.begin_stroke()
    for cell in ((2, 2), (3, 2), (4, 2), (4, 2), (7, 7)):  # doppelt und Sprung zählen nicht
        builder.paint(*cell)
    builder.end_stroke()
    roads = builder.hex_map.ways(Way.ROAD)
    assert roads == {edge((2, 2), (3, 2)), edge((3, 2), (4, 2))}
    assert builder.undo()  # ein Strich, ein Schritt
    assert not builder.hex_map.ways(Way.ROAD)
    builder.begin_stroke()
    builder.paint(2, 2)
    builder.paint(3, 2)
    builder.end_stroke()
    builder.tool = Way.RIVER
    builder.begin_stroke()
    for cell in ((2, 3), (3, 3), (3, 4)):
        builder.paint(*cell)
    builder.end_stroke()
    builder.erase(3, 3)  # nimmt nur den Fluss an der Wabe weg
    assert not builder.hex_map.ways(Way.RIVER)
    assert builder.hex_map.ways(Way.ROAD)

    world = builder.hex_map
    assert not world.set_way(Way.ROAD, (0, 0), (5, 5))  # keine Nachbarn
    path = tmp_path / "welt.mcworld"
    save_world(path, world)
    assert load_world(path).to_dict() == world.to_dict()
    plain = HexMap(5, 5).to_dict()
    assert "wege" not in plain  # ohne Wege bleibt die Datei wie bisher
    data = json.loads(path.read_text(encoding="utf-8"))
    data["wege"]["strasse"].append([0, 0, 5, 5])
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(WorldFileError):
        load_world(path)

    with_road = render_hex_map(world, 20)
    without = render_hex_map(HexMap.from_dict({**world.to_dict(), "wege": {}}), 20)
    assert with_road != without


def test_rivers_bend_the_same_however_they_grow(qapp: QApplication) -> None:
    del qapp
    world = HexMap(14, 18)
    for row in range(18):
        for column in range(14):
            world.set_terrain(column, row, HexTerrain.PLAINS)
    path = hex_line((6, 0), (6, 15))
    for first, second in itertools.pairwise(path):
        world.set_way(Way.RIVER, first, second)
    before = render_hex_map(world, 20)
    longer = world.copy()
    longer.set_way(Way.RIVER, (6, 15), (5, 15))  # unten verlängert
    after = render_hex_map(longer, 20)
    top = int(hex_center(0, 8, 20)[1])  # obere Hälfte, weit weg von der Änderung
    changed = sum(
        before.pixel(x, y) != after.pixel(x, y) for y in range(top) for x in range(before.width())
    )
    assert changed == 0


def test_long_names_survive_painting_far_away(qapp: QApplication) -> None:
    del qapp
    world = HexMap(100, 12)
    for row in range(12):
        for column in range(100):
            world.set_terrain(column, row, HexTerrain.PLAINS)
    world.set_label(50, 5, "Das Große Königreich Nordmark")
    size = 9.0
    image = render_hex_map(world, size)
    changed = world.copy()
    changed.set_terrain(54, 5, HexTerrain.FOREST)
    update_hex_image(image, changed, size, [(54, 5)])
    whole = render_hex_map(changed, size)

    def gap(x: int, y: int) -> int:
        a, b = image.pixelColor(x, y), whole.pixelColor(x, y)
        return max(abs(a.red() - b.red()), abs(a.green() - b.green()), abs(a.blue() - b.blue()))

    assert max(gap(x, y) for y in range(whole.height()) for x in range(whole.width())) <= 8


def test_odd_names_are_refused_instead_of_breaking_the_save(tmp_path: Path) -> None:
    world = HexMap(5, 5)
    with pytest.raises(HexMapError, match="ungültiges Zeichen"):
        world.set_label(1, 1, "Burg\ud800")
    world._labels[(1, 1)] = "Burg\ud800"  # wie aus einer manipulierten Datei
    with pytest.raises(WorldFileError):
        save_world(tmp_path / "w.mcworld", world)


def test_world_builder_autosaves_and_offers_to_continue(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(world_setup, "AUTOSAVE_DELAY_MS", 30)
    session = MapSession(QtImageSizeReader())
    first = world_setup.create_world_window(session, TableView(), TravelBoard())
    qtbot.addWidget(first)
    monkeypatch.setattr(first, "ask_yes_no", lambda *_args: True)
    world_setup.WorldAutosave(first, first.builder, tmp_path)
    first.builder.tool = HexTerrain.FOREST
    first.builder.paint(2, 2)
    file = tmp_path / world_setup.AUTOSAVE_NAME
    qtbot.waitUntil(file.is_file, timeout=2000)

    second = world_setup.create_world_window(session, TableView(), TravelBoard())
    qtbot.addWidget(second)
    monkeypatch.setattr(second, "ask_yes_no", lambda *_args: True)
    world_setup.WorldAutosave(second, second.builder, tmp_path).offer_restore()
    assert second.builder.hex_map.terrain(2, 2) is HexTerrain.FOREST

    second.mark_saved()  # gespeichert: Sicherung kann weg
    assert not file.exists()


def test_copies_keep_their_links() -> None:
    world = HexMap(6, 6)
    world.set_link(3, 3, "gruft.mcscene")
    assert world.copy().links() == {(3, 3): "gruft.mcscene"}


def test_world_autosave_keeps_what_was_discarded_or_declined(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = MapSession(QtImageSizeReader())
    window = world_setup.create_world_window(session, TableView(), TravelBoard())
    qtbot.addWidget(window)
    # Beim Schließen am Testende nicht nach Ungespeichertem fragen.
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: True)
    autosave = world_setup.WorldAutosave(window, window.builder, tmp_path)
    window.builder.tool = HexTerrain.FOREST
    window.builder.paint(2, 2)
    window.discarding.emit()  # verworfen: einmal beiseite
    previous = tmp_path / world_setup.PREVIOUS_NAME
    assert load_world(previous).terrain(2, 2) is HexTerrain.FOREST

    # Abgelehnt: Die Sicherung wandert beiseite, der Baukasten bleibt leer.
    autosave.save_now()
    file = tmp_path / world_setup.AUTOSAVE_NAME
    assert file.is_file()
    fresh = world_setup.create_world_window(session, TableView(), TravelBoard())
    qtbot.addWidget(fresh)
    monkeypatch.setattr(fresh, "ask_yes_no", lambda *_args: False)
    world_setup.WorldAutosave(fresh, fresh.builder, tmp_path).offer_restore()
    assert not file.exists()
    assert load_world(previous).terrain(2, 2) is HexTerrain.FOREST
    assert fresh.builder.hex_map.terrain(2, 2) is not HexTerrain.FOREST

    # Kaputte Sicherung: beiseite, kein Absturz, keine Frage.
    file.write_text("{kaputt", encoding="utf-8")
    monkeypatch.setattr(fresh, "ask_yes_no", lambda *_args: pytest.fail("keine Frage"))
    world_setup.WorldAutosave(fresh, fresh.builder, tmp_path).offer_restore()
    assert not file.exists()


def test_world_ctrl_s_asks_once_then_saves_into_the_same_file(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    builder = WorldBuilder(6, 5)
    window = WorldWindow(builder)
    qtbot.addWidget(window)
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: True)
    asked: list[int] = []

    def dialog(*_a: object) -> tuple[str, str]:
        asked.append(1)
        return str(tmp_path / "welt"), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", dialog)
    seen: list[str] = []
    window.save_file_chosen.connect(seen.append)
    window.save_file_chosen.connect(window.mark_saved)
    builder.paint(1, 1)

    window.save_action.trigger()
    window.save_action.trigger()

    assert len(asked) == 1
    assert seen == [str(tmp_path / "welt.mcworld")] * 2
    assert window.windowTitle() == "Welt-Baukasten \u2013 welt"
    window.save_as_action.trigger()
    assert len(asked) == 2
    window.new_action.trigger()
    assert window.windowTitle() == "Welt-Baukasten"
