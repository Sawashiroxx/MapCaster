"""Tests für die Kampf-Werkzeuge im Fenster."""

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.area import AreaShape
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.map_view import WALL_DRAW
from mapcaster.ui.qt_images import QtImageSizeReader


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


class Table:
    def __init__(
        self, qtbot: QtBot, qapp: QApplication, tmp_path: Path, *, show: bool = True
    ) -> None:
        image = QImage(1000, 800, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        self.path = tmp_path / "k.png"
        assert image.save(str(self.path))
        self.tools = Workspace()
        self.service = SettingsService(
            AppSettings(check_for_updates=False, show_combat=show),
            JsonSettingsRepository(tmp_path / "s.json"),
        )
        self.dm, self.beamer = start_ui(
            qapp, self.service, MapSession(QtImageSizeReader()), _NoUpdates(), self.tools
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.dm.map_file_chosen.emit(str(self.path))
        self.dm.resize(1300, 900)
        self.beamer.resize(1000, 800)
        self.dm.grab()
        self.panel = self.dm.combat_panel

    def mouse(
        self,
        kind: QEvent.Type,
        x: float,
        y: float,
        held: Qt.MouseButton = Qt.MouseButton.LeftButton,
    ) -> None:
        view = self.dm.map_view
        transform = view.view_transform()
        assert transform is not None
        position = QPointF(*transform.to_view(x, y))
        button = (
            Qt.MouseButton.NoButton if kind is QEvent.Type.MouseMove else Qt.MouseButton.LeftButton
        )
        event = QMouseEvent(
            kind,
            position,
            view.mapToGlobal(position),
            button,
            held,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(view, event)

    def drag(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.mouse(QEvent.Type.MouseButtonPress, x0, y0)
        self.mouse(QEvent.Type.MouseMove, x1, y1)
        self.mouse(QEvent.Type.MouseButtonRelease, x1, y1, Qt.MouseButton.NoButton)

    def beamer_color(self, x: float, y: float) -> QColor:
        view = self.beamer.map_view
        transform = view.view_transform()
        assert transform is not None
        vx, vy = transform.to_view(x, y)
        return view.grab().toImage().pixelColor(round(vx), round(vy))


@pytest.fixture
def table(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> Table:
    return Table(qtbot, qapp, tmp_path)


def test_hidden_by_default_and_switched_on_in_the_menu(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    table = Table(qtbot, qapp, tmp_path, show=False)
    assert not table.panel.isVisibleTo(table.dm)

    table.dm.combat_action.trigger()
    assert table.panel.isVisibleTo(table.dm)
    assert table.service.current.show_combat

    table.panel.tool_actions[AreaShape.CIRCLE].trigger()
    table.drag(500, 400, 700, 400)
    table.dm.combat_action.trigger()
    assert table.panel.current_tool == ""
    assert table.tools.areas.areas == ()
    assert not table.service.current.show_combat


def test_circle_lies_on_the_table_but_under_the_fog(table: Table) -> None:
    table.panel.tool_actions[AreaShape.CIRCLE].trigger()
    table.drag(500, 400, 700, 400)
    assert len(table.tools.areas.placed) == 1
    assert table.beamer_color(500, 450) == QColor("black")  # Nebel zu: nichts verraten

    table.tools.fog.reveal_all()

    assert table.beamer_color(500, 450) not in (QColor("black"), QColor("white"))
    table.panel.clear_action.trigger()
    assert table.beamer_color(500, 450) == QColor("white")


def test_measuring_shows_only_while_dragging(table: Table) -> None:
    table.panel.tool_actions[AreaShape.MEASURE].trigger()
    table.mouse(QEvent.Type.MouseButtonPress, 150, 150)
    table.mouse(QEvent.Type.MouseMove, 650, 150)
    (area,) = table.tools.areas.areas
    assert area.fields(table.tools.table.state.grid) == 5

    table.mouse(QEvent.Type.MouseButtonRelease, 650, 150, Qt.MouseButton.NoButton)

    assert table.tools.areas.areas == ()
    assert table.tools.fog.fog is not None
    assert table.tools.fog.fog.revealed_fraction() == 0.0  # Pinsel hat nicht gemalt


def test_lost_release_removes_the_preview(table: Table) -> None:
    table.panel.tool_actions[AreaShape.CONE].trigger()
    table.mouse(QEvent.Type.MouseButtonPress, 150, 150)
    table.mouse(QEvent.Type.MouseMove, 650, 150)

    table.mouse(QEvent.Type.MouseMove, 660, 150, Qt.MouseButton.NoButton)

    assert table.tools.areas.areas == ()


def test_only_one_tool_at_a_time(table: Table) -> None:
    table.panel.tool_actions[AreaShape.LINE].trigger()
    table.dm.wall_panel.draw_action.trigger()
    assert table.panel.current_tool == ""
    assert table.dm.wall_panel.current_tool == WALL_DRAW

    table.panel.tool_actions[AreaShape.LINE].trigger()
    assert table.dm.wall_panel.current_tool == ""
    assert table.panel.current_tool == AreaShape.LINE.value

    table.dm.fog_panel.tool_actions[1].trigger()
    assert table.panel.current_tool == ""


def test_undo_removes_the_last_area(table: Table) -> None:
    table.panel.tool_actions[AreaShape.CUBE].trigger()
    table.drag(200, 200, 400, 200)
    table.drag(200, 500, 400, 500)

    table.dm.undo_requested.emit()
    assert len(table.tools.areas.placed) == 1
    table.panel.remove_action.trigger()
    assert not table.panel.remove_action.isEnabled()


def test_new_map_clears_the_areas(table: Table) -> None:
    table.panel.tool_actions[AreaShape.CIRCLE].trigger()
    table.drag(500, 400, 700, 400)

    table.dm.map_file_chosen.emit(str(table.path))

    assert table.tools.areas.areas == ()


def test_remove_last_button_keeps_the_undo_order(table: Table) -> None:
    grid = table.tools.table.state.grid
    table.tools.areas.shape = AreaShape.CIRCLE
    table.tools.areas.finish((100, 100, 400, 100), grid)
    table.tools.fog.reveal_all()
    table.tools.areas.finish((500, 100, 800, 100), grid)

    table.panel.remove_last_requested.emit()
    table.dm.undo_requested.emit()  # Nebel, nicht die erste Fläche

    assert len(table.tools.areas.placed) == 1
    assert table.tools.fog.fog is not None
    assert table.tools.fog.fog.revealed_fraction() == 0.0


def test_shortcut_brings_hidden_combat_tools_up(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    table = Table(qtbot, qapp, tmp_path, show=False)
    measure = table.panel.tool_actions[AreaShape.MEASURE]
    assert not table.panel.isVisibleTo(table.dm)
    # Am Fenster selbst, sonst wirkt "A" bei ausgeblendeter Fläche nicht.
    assert measure in table.dm.actions()
    assert table.panel.tool_actions[AreaShape.CIRCLE] in table.dm.actions()

    measure.trigger()

    assert table.panel.isVisibleTo(table.dm)
    assert table.service.current.show_combat
    assert table.panel.current_tool == AreaShape.MEASURE.value
