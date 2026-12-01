"""UI-Tests für Wände: Zeichnen mit der Maus, Löschen, nur für den DM sichtbar."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.updates import ReleaseInfo
from mapcaster.application.wall_board import WallBoard
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.domain.version import Version
from mapcaster.domain.wall import Wall
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.map_view import (
    DOOR_COLOR,
    DOOR_WOOD,
    LOCK_COLOR,
    OPEN_DOOR_COLOR,
    WALL_COLOR,
    WALL_DOOR,
    WALL_DRAW,
    WALL_DRAW_DOOR,
    WALL_ERASE,
    WALL_LOCK,
    WALL_SECRET,
    MapView,
)
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.sample_map import sample_map_path

MAP_COLOR = QColor("#3cb44a")


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def _view(qtbot: QtBot) -> MapView:
    view = MapView(interactive=True)
    qtbot.addWidget(view)
    view.resize(400, 400)
    pixmap = QPixmap(1000, 1000)  # Faktor 2,5
    pixmap.fill(MAP_COLOR)
    view.set_pixmap(pixmap)
    return view


def test_draw_tool_emits_wall_and_ignores_tokens_and_fog(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_tokens((Token(1, "Ork", 500, 500),), GridSpec(100))
    view.set_wall_tool(WALL_DRAW)
    with qtbot.waitExposed(view):
        view.show()
    walls: list[tuple[float, ...]] = []
    other: list[object] = []
    view.wall_drawn.connect(lambda *a: walls.append(a))
    view.brush_point.connect(lambda *a: other.append(a))
    view.token_pressed.connect(other.append)

    QTest.mousePress(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(200, 200)
    )
    QTest.mouseMove(view, QPoint(240, 200))
    assert not view.grab().isNull()  # Vorschau-Linie wird gezeichnet
    QTest.mouseRelease(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(240, 200)
    )

    assert walls == [pytest.approx((500, 500, 600, 500))]
    assert other == []


def test_erase_tool_emits_point_with_screen_based_tolerance(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_wall_tool(WALL_ERASE)
    with qtbot.waitExposed(view):
        view.show()
    erased: list[tuple[float, float, float]] = []
    view.wall_erase_at.connect(lambda x, y, t: erased.append((x, y, t)))

    QTest.mouseClick(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(40, 80)
    )

    assert erased == [pytest.approx((100, 200, 25))]  # 10 Bildschirmpixel = 25 Kartenpixel


def test_wall_tool_without_map_does_nothing(qtbot: QtBot) -> None:
    view = MapView(interactive=True)
    qtbot.addWidget(view)
    view.resize(200, 200)
    view.set_wall_tool(WALL_ERASE)
    erased: list[object] = []
    view.wall_erase_at.connect(lambda *a: erased.append(a))

    QTest.mouseClick(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(10, 10)
    )

    assert erased == []


def test_dm_sees_walls(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_walls((Wall(0, 500, 1000, 500), Wall(500, 0, 500, 400, door=True)))

    assert view.grab().toImage().pixelColor(100, 200) == WALL_COLOR


class Table:
    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
        self.walls = WallBoard()
        self.table = TableView()
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp,
            service,
            MapSession(QtImageSizeReader()),
            _NoUpdates(),
            Workspace(table=self.table, walls=self.walls),
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.panel = self.dm.wall_panel


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "gruft.png"
    image = QImage(1000, 800, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(path))
    return path


def test_panel_flow(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers = iter([False, True])
    monkeypatch.setattr(DmWindow, "ask_yes_no", lambda *_a: next(answers))
    t = Table(qtbot, qapp, tmp_path)
    assert not t.panel.isEnabled()
    t.dm.map_file_chosen.emit(str(map_file))
    assert t.panel.isEnabled()
    assert not t.panel.undo_action.isEnabled()

    t.panel.draw_action.trigger()
    assert t.panel.current_tool == WALL_DRAW
    t.table.set_show_grid(True)
    t.dm.map_view.wall_drawn.emit(12.0, 13.0, 190.0, 13.0)
    t.dm.map_view.wall_drawn.emit(0.0, 0.0, 0.0, 300.0)
    assert t.walls.walls[0] == Wall(0, 0, 200, 0)
    assert "2 Wände" in t.panel.count_label.text()

    t.panel.undo_action.trigger()
    assert len(t.walls.walls) == 1
    t.dm.map_view.wall_erase_at.emit(100.0, 5.0, 10.0)
    assert not t.walls.walls

    t.dm.map_view.wall_drawn.emit(0.0, 0.0, 0.0, 300.0)
    t.panel.clear_action.trigger()  # abgelehnt
    assert len(t.walls.walls) == 1
    t.panel.clear_action.trigger()  # bestätigt
    assert not t.walls.walls
    assert "Noch keine" in t.panel.count_label.text()


def test_fog_tool_releases_wall_tool(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.erase_action.trigger()
    assert t.panel.current_tool == WALL_ERASE

    t.dm.fog_panel.tool_actions[1].trigger()

    assert t.panel.current_tool == ""
    t.panel.release_tool()  # schon aus: bleibt aus
    assert t.panel.current_tool == ""


def test_walls_can_be_hidden_on_dm(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.dm.map_view.wall_drawn.emit(0.0, 400.0, 1000.0, 400.0)
    t.dm.resize(1200, 900)
    view = t.dm.map_view
    rect = view.map_rect()
    assert rect is not None
    y = int(rect.y + rect.height / 2)
    x = int(rect.x + rect.width / 4)

    assert view.grab().toImage().pixelColor(x, y) == WALL_COLOR
    t.panel.visible_action.setChecked(False)
    assert view.grab().toImage().pixelColor(x, y) != WALL_COLOR
    assert len(t.walls.walls) == 1


def test_draw_error_is_shown(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors: list[str] = []
    monkeypatch.setattr(DmWindow, "show_error", lambda _w, m: errors.append(m))
    t = Table(qtbot, qapp, tmp_path)

    t.dm.map_view.wall_drawn.emit(0.0, 0.0, 100.0, 0.0)

    assert "Erst eine Karte" in errors[0]


def test_sample_map_brings_its_walls(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)

    t.dm.map_file_chosen.emit(str(sample_map_path()))
    assert len(t.walls.walls) > 20
    assert any(wall.door for wall in t.walls.walls)

    t.dm.map_file_chosen.emit(str(map_file))
    assert t.walls.walls == ()


def test_door_tool_emits_toggle(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_wall_tool(WALL_DOOR)
    with qtbot.waitExposed(view):
        view.show()
    toggled: list[tuple[float, float, float]] = []
    view.door_toggle_at.connect(lambda x, y, t: toggled.append((x, y, t)))

    QTest.mouseClick(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(40, 80)
    )

    assert toggled == [pytest.approx((100, 200, 25))]


def test_open_door_is_green_with_swung_leaf(qtbot: QtBot) -> None:
    view = _view(qtbot)
    # Tür waagrecht auf y=500 von x=0 bis 200 (Fenster: y=200, x=0..80).
    closed = (Wall(0, 500, 200, 500, door=True),)
    opened = (Wall(0, 500, 200, 500, door=True, open=True),)

    view.set_walls(closed)
    image = view.grab().toImage()
    assert image.pixelColor(40, 200) == DOOR_COLOR

    view.set_walls(opened)
    image = view.grab().toImage()
    # Türblatt steht von der Angel (0, 500) senkrecht nach unten (y wächst).
    assert image.pixelColor(1, 240) == OPEN_DOOR_COLOR
    assert image.pixelColor(40, 200) != DOOR_COLOR


def test_door_tool_in_panel_toggles_doors(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.walls.restore([Wall(0, 100, 200, 100, door=True)])

    t.panel.door_action.trigger()
    assert t.panel.current_tool == WALL_DOOR
    assert t.panel.door_action.shortcut().toString() == "T"
    t.dm.map_view.door_toggle_at.emit(100.0, 102.0, 10.0)

    assert t.walls.walls[0].open


def test_lock_tool_emits_toggle(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_wall_tool(WALL_LOCK)
    with qtbot.waitExposed(view):
        view.show()
    toggled: list[tuple[float, float, float]] = []
    view.lock_toggle_at.connect(lambda x, y, t: toggled.append((x, y, t)))

    QTest.mouseClick(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(40, 80)
    )

    assert toggled == [pytest.approx((100, 200, 25))]


def test_players_see_doors_but_not_walls(qtbot: QtBot) -> None:
    beamer = MapView()
    qtbot.addWidget(beamer)
    beamer.resize(400, 400)
    pixmap = QPixmap(1000, 1000)
    pixmap.fill(MAP_COLOR)
    beamer.set_pixmap(pixmap)
    # Waagrechte Tür y=500 von x=400..600 (Fenster y=200, x=160..240) und eine Wand.
    beamer.set_walls((Wall(0, 300, 1000, 300), Wall(400, 500, 600, 500, door=True)))
    image = beamer.grab().toImage()

    assert image.pixelColor(200, 200) == DOOR_WOOD
    assert image.pixelColor(100, 120) == MAP_COLOR  # Wandlinie unsichtbar


def test_players_see_open_door_swung_and_lock(qtbot: QtBot) -> None:
    beamer = MapView()
    qtbot.addWidget(beamer)
    beamer.resize(400, 400)
    pixmap = QPixmap(1000, 1000)
    pixmap.fill(MAP_COLOR)
    beamer.set_pixmap(pixmap)

    beamer.set_walls((Wall(400, 500, 600, 500, door=True, open=True),))
    opened = beamer.grab().toImage()
    beamer.set_walls((Wall(400, 500, 600, 500, door=True, locked=True),))
    locked = beamer.grab().toImage()

    assert opened.pixelColor(220, 200) == MAP_COLOR  # Durchgang frei
    assert opened.pixelColor(160, 230) == DOOR_WOOD  # Türblatt nach unten geschwenkt
    assert locked.pixelColor(200, 205) == LOCK_COLOR  # Schloss in der Mitte


def test_fog_hides_doors_from_players(qtbot: QtBot) -> None:
    beamer = MapView()
    qtbot.addWidget(beamer)
    beamer.resize(400, 400)
    pixmap = QPixmap(1000, 1000)
    pixmap.fill(MAP_COLOR)
    beamer.set_pixmap(pixmap)
    beamer.set_walls((Wall(400, 500, 600, 500, door=True),))
    fog = FogLayer(1000, 1000)
    beamer.set_fog(fog_to_image(fog), fog.cell_size)

    assert beamer.grab().toImage().pixelColor(200, 200) == QColor("black")


def test_lock_tool_in_panel(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.walls.restore([Wall(0, 100, 200, 100, door=True)])

    t.panel.lock_action.trigger()
    assert t.panel.lock_action.shortcut().toString() == "L"
    t.dm.map_view.lock_toggle_at.emit(100.0, 100.0, 10.0)

    assert t.walls.walls[0].locked
    assert t.beamer.map_view._walls == t.walls.walls  # Spieler bekommen die Tür


def test_dm_sees_lock_on_closed_door(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_walls((Wall(400, 500, 600, 500, door=True, locked=True),))

    assert view.grab().toImage().pixelColor(200, 205) == LOCK_COLOR


def test_drawing_a_door_on_an_image_map(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.dm.resize(1200, 900)
    t.walls.restore([Wall(0, 400, 1000, 400)])
    t.panel.draw_door_action.trigger()
    assert t.panel.current_tool == WALL_DRAW_DOOR
    view = t.dm.map_view
    transform = view.view_transform()
    assert transform is not None
    start, end = (QPoint(*(round(v) for v in transform.to_view(x, 402))) for x in (400.0, 500.0))

    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)

    doors = [w for w in t.walls.walls if w.door]
    assert len(doors) == 1
    assert (doors[0].y0, doors[0].y1) == (400, 400)
    assert len(t.walls.walls) == 3


def test_door_error_is_shown(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors: list[str] = []
    monkeypatch.setattr(DmWindow, "show_error", lambda _w, m: errors.append(m))
    t = Table(qtbot, qapp, tmp_path)

    t.dm.map_view.door_drawn.emit(0.0, 0.0, 100.0, 0.0, 10.0)

    assert "Erst eine Karte" in errors[0]


def test_players_do_not_see_secret_doors_until_opened(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.dm.reveal_all_requested.emit()
    t.beamer.resize(1000, 800)
    t.walls.restore([Wall(400, 400, 600, 400, door=True)])

    def middle() -> QColor:
        view = t.beamer.map_view
        transform = view.view_transform()
        assert transform is not None
        x, y = transform.to_view(500, 400)
        return view.grab().toImage().pixelColor(round(x), round(y))

    assert middle() == DOOR_WOOD
    t.panel.secret_action.trigger()
    assert t.panel.current_tool == WALL_SECRET
    t.dm.map_view.secret_toggle_at.emit(500.0, 401.0, 10.0)
    assert t.walls.walls[0].secret
    assert middle() == MAP_COLOR

    t.dm.map_view.door_toggle_at.emit(500.0, 401.0, 10.0)
    assert t.walls.walls[0].open
    assert not t.walls.walls[0].secret
