"""Tests für Dunkelheit und Licht in beiden Fenstern."""

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.token import Token
from mapcaster.domain.version import Version
from mapcaster.domain.wall import Wall
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.map_view import MapView
from mapcaster.ui.qt_images import QtImageSizeReader


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


class Table:
    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
        image = QImage(1000, 800, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        self.path = tmp_path / "k.png"
        assert image.save(str(self.path))
        self.tools = Workspace()
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), self.tools
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.dm.map_file_chosen.emit(str(self.path))
        self.beamer.resize(1000, 800)
        self.tools.fog.reveal_all()
        self.tools.tokens.restore([Token(1, "Fackel", 200, 400, size=0.5, hidden=True, light=8)])
        self.tools.walls.restore([Wall(500, 0, 500, 800)])
        self.slider = self.dm.table_panel.darkness_slider

    def lightness(self, x: float, y: float) -> int:
        return self._at(self.beamer.map_view, x, y)

    @staticmethod
    def _at(view: MapView, x: float, y: float) -> int:
        transform = view.view_transform()
        assert transform is not None
        vx, vy = transform.to_view(x, y)
        return view.grab().toImage().pixelColor(round(vx), round(vy)).lightness()


@pytest.fixture
def table(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> Table:
    return Table(qtbot, qapp, tmp_path)


def test_daylight_by_default(table: Table) -> None:
    assert table.lightness(900, 400) == 255
    assert table.dm.table_panel.darkness_value.text() == "aus"


def test_torch_lights_its_side_of_the_wall_only(table: Table) -> None:
    table.slider.setValue(100)

    assert table.lightness(300, 400) > 240
    assert table.lightness(600, 400) < 5  # im Radius, aber hinter der Wand
    assert table.dm.table_panel.darkness_value.text() == "100 %"


def test_half_darkness_dims(table: Table) -> None:
    table.slider.setValue(50)

    assert table.lightness(900, 400) == pytest.approx(128, abs=3)


def test_light_follows_the_token_and_the_walls(table: Table) -> None:
    table.slider.setValue(100)

    table.tools.tokens.move(1, 800, 400)
    assert table.lightness(800, 300) > 240
    assert table.lightness(200, 400) < 5
    table.tools.walls.clear()
    assert table.lightness(450, 400) > 20


def test_light_does_not_reveal_anything_under_the_fog(table: Table) -> None:
    table.slider.setValue(50)
    table.tools.fog.hide_all()

    assert table.lightness(200, 400) == 0


def test_new_map_is_bright_again_and_unchanged_light_is_not_redrawn(
    table: Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    table.slider.setValue(80)
    drawn: list[object] = []
    monkeypatch.setattr(table.beamer.map_view, "set_darkness", drawn.append)

    table.tools.tokens.select(1)  # ändert kein Licht
    assert drawn == []
    table.dm.map_file_chosen.emit(str(table.path))

    assert drawn[-1] is None
    assert table.slider.value() == 0


def test_hint_when_light_is_carried_in_broad_daylight(table: Table) -> None:
    hint = table.dm.table_panel.light_hint
    table.tools.tokens.restore([])
    table.tools.table.set_darkness(0)
    assert hint.isHidden()

    table.tools.tokens.restore([Token(1, "Rathix", 200, 200, light=4)])
    assert not hint.isHidden()
    table.tools.table.set_darkness(60)
    assert hint.isHidden()
    table.tools.table.set_darkness(0)
    table.tools.tokens.remove(1)
    assert hint.isHidden()
