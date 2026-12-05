"""Tests für das Lichten des Nebels um Figuren."""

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
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.token_dialog import TokenValues


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


class Table:
    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
        image = QImage(1000, 800, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        path = tmp_path / "k.png"
        assert image.save(str(path))
        self.tools = Workspace()
        self.service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp, self.service, MapSession(QtImageSizeReader()), _NoUpdates(), self.tools
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.dm.map_file_chosen.emit(str(path))
        self.tools.tokens.restore([Token(1, "Held", 200, 400, sight=3)])
        self.tools.walls.restore([Wall(400, 0, 400, 800, door=True)])

    def fogged(self, x: float, y: float) -> bool:
        assert self.tools.fog.fog is not None
        return self.tools.fog.fog.is_fogged(x, y)

    def switch_on(self) -> None:
        self.dm.fog_panel.sight_action.trigger()


@pytest.fixture
def table(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> Table:
    return Table(qtbot, qapp, tmp_path)


def test_off_by_default(table: Table) -> None:
    table.dm.map_view.token_dropped.emit(1, 250.0, 400.0)

    assert table.fogged(250, 400)


def test_switching_on_reveals_at_once_and_is_saved(table: Table) -> None:
    table.switch_on()

    assert not table.fogged(200, 400)
    assert table.service.current.auto_reveal
    table.switch_on()  # aus: Aufgedecktes bleibt
    assert not table.fogged(200, 400)
    assert not table.service.current.auto_reveal


def test_dragging_reveals_nothing_until_dropped(table: Table) -> None:
    table.switch_on()
    table.dm.map_view.token_dragged.emit(1, 800.0, 100.0)
    assert table.fogged(800, 100)

    table.dm.map_view.token_dropped.emit(1, 250.0, 700.0)

    assert not table.fogged(250, 700)
    assert table.fogged(800, 100)


def test_closed_door_keeps_the_next_room_dark_until_opened(table: Table) -> None:
    table.switch_on()
    assert not table.fogged(390, 400)
    assert table.fogged(410, 400)

    table.dm.map_view.door_toggle_at.emit(400.0, 400.0, 10.0)

    assert not table.fogged(450, 400)


def test_undo_takes_the_last_reveal_back(table: Table) -> None:
    table.switch_on()
    table.dm.map_view.token_dropped.emit(1, 200.0, 700.0)

    table.dm.undo_requested.emit()

    assert table.fogged(200, 790)
    assert not table.fogged(200, 400)


def test_new_and_edited_tokens_reveal(table: Table, monkeypatch: pytest.MonkeyPatch) -> None:
    table.tools.tokens.remove(1)
    table.switch_on()
    table.dm.token_panel.sight_box.setValue(0)
    table.dm.token_panel.add_action.trigger()
    token = table.tools.tokens.tokens[0]
    assert table.fogged(token.x, token.y)

    values = TokenValues(token.name, token.size, token.color, 2)
    monkeypatch.setattr(DmWindow, "ask_token_values", lambda *_a: values)
    table.dm.token_panel.edit_action.trigger()

    assert not table.fogged(token.x, token.y)


def test_undo_never_reveals_anything_new(table: Table) -> None:
    table.switch_on()
    for x, y in ((200.0, 700.0), (250.0, 100.0)):
        table.dm.map_view.token_dragged.emit(1, x, y)
        table.dm.map_view.token_dropped.emit(1, x, y)
    fog = table.tools.fog.fog
    assert fog is not None
    last = fog.revealed_fraction()
    cells = fog.cells
    for _n in range(5):  # zwei Züge, zweimal Aufdecken, Einschalten
        table.dm.undo_requested.emit()
        # Keine Zelle darf aufgehen, die vorher zu war (nicht nur die Menge zählt).
        now = fog.cells
        assert all(after >= before for before, after in zip(cells, now, strict=True))
        cells = now
        last = fog.revealed_fraction()

    assert last == 0.0
    assert (table.tools.tokens.tokens[0].x, table.tools.tokens.tokens[0].y) == (200, 400)


def _walk(table: Table, *spots: tuple[float, float]) -> None:
    view = table.dm.map_view
    view.token_pressed.emit(1)
    for x, y in spots:
        view.token_dragged.emit(1, x, y)
    view.token_dropped.emit(1, *spots[-1])


def _small_steps(y0: float, y1: float) -> list[tuple[float, float]]:
    return [(200.0, y0 + (y1 - y0) * n / 20) for n in range(1, 21)]


def test_the_whole_way_is_revealed_in_one_step(table: Table) -> None:
    table.tools.tokens.restore([Token(1, "Held", 200, 50, sight=1)])
    table.switch_on()
    assert table.fogged(200, 400)

    _walk(table, *_small_steps(50, 750))

    for y in range(50, 760, 25):
        assert not table.fogged(200, y)
    assert table.fogged(350, 400)  # nur so weit, wie die Figur sieht
    table.dm.undo_requested.emit()
    assert table.fogged(200, 400)
    assert not table.fogged(200, 50)


def test_lifting_over_a_wall_reveals_only_the_end(table: Table) -> None:
    table.tools.tokens.restore([Token(1, "Held", 200, 100, sight=1)])
    table.tools.walls.restore([Wall(0, 400, 1000, 400)])
    table.switch_on()

    _walk(table, *_small_steps(100, 700))

    assert table.fogged(200, 300)
    assert table.fogged(200, 500)
    assert not table.fogged(200, 700)


def test_a_fast_straight_drag_reveals_the_way_too(table: Table) -> None:
    table.tools.tokens.restore([Token(1, "Held", 200, 50, sight=1)])
    table.switch_on()

    _walk(table, (200.0, 750.0))

    assert not table.fogged(200, 400)


def test_switched_off_reveals_no_way(table: Table) -> None:
    _walk(table, *_small_steps(400, 750))
    table.dm.map_view.token_pressed.emit(99)
    table.dm.map_view.token_dragged.emit(99, 10.0, 10.0)
    table.dm.map_view.token_dropped.emit(99, 10.0, 10.0)

    assert table.fogged(200, 600)


def test_hint_when_no_figure_can_see(table: Table) -> None:
    hint = table.dm.fog_panel.sight_hint
    table.switch_on()
    assert hint.isHidden()
    table.tools.tokens.restore([Token(1, "Ratte 1", 200, 400)])
    assert not hint.isHidden()
    table.switch_on()  # aus
    assert hint.isHidden()
    table.switch_on()
    table.tools.tokens.restore([])
    assert hint.isHidden()
