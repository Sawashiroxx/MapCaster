"""UI-Tests für Figuren: Ziehen mit der Maus, Beamer-Pixel, Figuren-Fläche."""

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
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.token_board import TokenBoard
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.map_view import MapView
from mapcaster.ui.qt_images import QtImageSizeReader

MAP_COLOR = QColor("#3cb44a")
RED = "#c0392b"
GRID = GridSpec(100)


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def _view(qtbot: QtBot, *, interactive: bool) -> MapView:
    view = MapView(interactive=interactive)
    qtbot.addWidget(view)
    view.resize(400, 400)
    pixmap = QPixmap(1000, 1000)  # Faktor 2,5 zwischen Karte und Fenster
    pixmap.fill(MAP_COLOR)
    view.set_pixmap(pixmap)
    return view


def _pixel(view: MapView, x: int, y: int) -> QColor:
    return view.grab().toImage().pixelColor(x, y)


def _press_drag_release(view: MapView, start: QPoint, end: QPoint) -> None:
    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(view, end)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)


def test_dragging_a_token_moves_it_instead_of_painting_fog(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(7, "Ork", 500, 500),), GRID)
    with qtbot.waitExposed(view):
        view.show()
    events: list[tuple[object, ...]] = []
    view.token_pressed.connect(lambda i: events.append(("press", i)))
    view.token_dragged.connect(lambda i, x, y: events.append(("drag", i, x, y)))
    view.token_dropped.connect(lambda i, x, y: events.append(("drop", i, x, y)))
    view.brush_point.connect(lambda x, y: events.append(("brush", x, y)))

    _press_drag_release(view, QPoint(200, 200), QPoint(240, 200))

    assert events[0] == ("press", 7)
    assert ("drag", 7, pytest.approx(600), pytest.approx(500)) in events
    assert events[-1] == ("drop", 7, pytest.approx(600), pytest.approx(500))
    assert not [e for e in events if e[0] == "brush"]


def test_click_next_to_tokens_deselects_and_paints(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(7, "Ork", 500, 500),), GRID)
    with qtbot.waitExposed(view):
        view.show()
    pressed: list[int] = []
    brushed: list[tuple[float, float]] = []
    view.token_pressed.connect(pressed.append)
    view.brush_point.connect(lambda x, y: brushed.append((x, y)))

    _press_drag_release(view, QPoint(20, 20), QPoint(20, 20))

    assert pressed == [-1]
    assert brushed


def test_topmost_token_wins(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(1, "A", 500, 500), Token(2, "B", 520, 500)), GRID)

    assert view.token_at(510, 500) == 2
    assert view.token_at(900, 900) is None


def test_beamer_shows_tokens_but_not_hidden_or_fogged_ones(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    fog = FogLayer(1000, 1000)
    fog.reveal_rect(0, 0, 500, 1000)  # linke Hälfte frei
    view.set_fog(fog_to_image(fog), fog.cell_size)
    view.set_tokens(
        (
            Token(1, "Held", 200, 200, color=RED),
            Token(2, "Falle", 200, 700, color=RED, hidden=True),
            Token(3, "Ork", 800, 200, color=RED),
        ),
        GRID,
    )

    # Je 14 px unter der Mitte: Figurfläche, nicht die weiße Schrift.
    assert _pixel(view, 80, 94) == QColor(RED)  # sichtbar
    assert _pixel(view, 80, 294) == MAP_COLOR  # versteckt: nur Karte
    assert _pixel(view, 320, 94) == QColor("black")  # unter dem Nebel


def test_dm_sees_tokens_above_fog(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    fog = FogLayer(1000, 1000)
    view.set_fog(fog_to_image(fog), fog.cell_size)
    view.set_tokens((Token(3, "Ork", 800, 200, color=RED),), GRID)

    assert _pixel(view, 320, 94) == QColor(RED)


class Table:
    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
        self.tokens = TokenBoard()
        self.table = TableView()
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp,
            service,
            MapSession(QtImageSizeReader()),
            _NoUpdates(),
            Workspace(table=self.table, tokens=self.tokens),
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.beamer.resize(400, 400)
        self.panel = self.dm.token_panel


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "gruft.png"
    image = QImage(1000, 800, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(path))
    return path


def test_panel_flow_add_hide_remove(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    assert not t.panel.isEnabled()
    t.dm.map_file_chosen.emit(str(map_file))
    assert t.panel.isEnabled()
    t.table.set_show_grid(True)

    t.panel.name_edit.setText("Goblin 1")
    t.panel.size_box.setCurrentIndex(2)  # Groß
    t.panel.color_box.setCurrentIndex(1)  # Blau
    t.panel.add_action.trigger()

    token = t.tokens.tokens[0]
    assert (token.name, token.size, token.color) == ("Goblin 1", 2.0, "#2e6fd8")
    # Kartenmitte (500, 400) auf eine Linienkreuzung eingerastet (große Figur).
    assert (token.x, token.y) == (500, 400)
    assert t.panel.name_edit.text() == "Goblin 2"
    assert "Goblin 1" in t.panel.selection_label.text()

    t.panel.hide_action.trigger()
    assert t.tokens.tokens[0].hidden
    assert "versteckt" in t.panel.selection_label.text()

    t.panel.remove_action.trigger()
    assert t.tokens.tokens == ()
    assert not t.panel.remove_action.isEnabled()


def test_drag_on_dm_moves_token_on_beamer(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()
    token_id = t.tokens.tokens[0].token_id

    t.dm.map_view.token_pressed.emit(-1)
    assert t.tokens.selected is None
    t.dm.map_view.token_pressed.emit(token_id)
    t.dm.map_view.token_dragged.emit(token_id, 120.0, 130.0)
    t.dm.map_view.token_dropped.emit(token_id, 120.0, 130.0)

    assert (t.tokens.tokens[0].x, t.tokens.tokens[0].y) == (120, 130)
    assert t.beamer.map_view.token_at(120, 130) == token_id


def test_grid_size_changes_token_size(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()

    t.table.set_grid(300, 0, 0)

    # Mitte (500, 400), Radius jetzt 150 statt 50.
    assert t.beamer.map_view.token_at(640, 400) is not None


def test_add_error_is_shown(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    errors: list[str] = []
    monkeypatch.setattr(DmWindow, "show_error", lambda _w, m: errors.append(m))
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.color_box.setItemData(0, "kaputt")

    t.panel.add_action.trigger()

    assert "Farbe" in errors[0]
    assert t.tokens.tokens == ()


def test_empty_name_uses_default(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.name_edit.setText("   ")

    t.panel.name_edit.returnPressed.emit()

    assert t.tokens.tokens[0].name == "Held 1"


def test_hide_and_remove_without_selection_do_nothing(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()
    t.tokens.select(None)

    t.panel.hide_toggled.emit(True)
    t.panel.remove_requested.emit()

    assert len(t.tokens.tokens) == 1
    assert not t.tokens.tokens[0].hidden


def test_token_panel_is_in_dm_window(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)

    assert window.token_panel.hide_action.shortcut().toString() == "H"
    assert window.token_panel.remove_action.shortcut().toString() == "Del"
