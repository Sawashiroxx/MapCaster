"""Tests für die mitgelieferte Beispielkarte und ihren Generator."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import DEFAULT_CELL_PX
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_images import QtImageSizeReader, load_pixmap
from mapcaster.ui.sample_map import SAMPLE_MAP_CELL_PX, sample_map_path, sample_project_path
from mapcaster.ui.tile_renderer import render_tile_map

ROOT = Path(__file__).resolve().parents[2]


def _generator() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "make_sample_map", ROOT / "packaging" / "make_sample_map.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sample_map_is_shipped_and_fits_default_grid(qtbot: QtBot) -> None:
    path = sample_map_path()
    width, height = QtImageSizeReader().read_size(path)

    assert path.is_file()
    assert (width, height) == (2500, 1800)
    # Ganze Felder, und die Standard-Feldgröße passt ohne Einstellen.
    assert width % SAMPLE_MAP_CELL_PX == 0
    assert height % SAMPLE_MAP_CELL_PX == 0
    assert DEFAULT_CELL_PX == SAMPLE_MAP_CELL_PX
    assert not load_pixmap(path).isNull()


def test_menu_opens_sample_map(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    action = next(a for a in window.findChildren(QAction) if a.text() == "&Beispielkarte öffnen")

    with qtbot.waitSignal(window.map_file_chosen, timeout=1000) as blocker:
        action.trigger()

    assert blocker.args == [str(sample_map_path())]


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def test_sample_map_flow_reaches_beamer(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    session = MapSession(QtImageSizeReader())
    dm_window, beamer_window = start_ui(qapp, service, session, _NoUpdates())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    action = next(a for a in dm_window.findChildren(QAction) if a.text() == "&Beispielkarte öffnen")

    action.trigger()

    assert session.current_map is not None
    assert session.current_map.source == sample_map_path()
    assert beamer_window.map_view.has_map
    assert beamer_window.map_view.has_fog  # neue Karte, also verdeckt


def test_rendering_is_deterministic_and_sized_by_cell(qtbot: QtBot) -> None:
    tile_map = _generator().build()

    first = render_tile_map(tile_map, 10)
    second = render_tile_map(tile_map, 10)

    assert (first.width(), first.height()) == (tile_map.columns * 10, tile_map.rows * 10)
    assert first == second
    assert render_tile_map(tile_map, 10, seed=1) != first


def test_shipped_project_matches_generator() -> None:
    # Die mitgelieferte .mcmap muss genau das sein, was der Generator baut.
    shipped = json.loads(sample_project_path().read_text(encoding="utf-8"))

    assert shipped == _generator().build().to_dict()


def test_shipped_map_matches_generator_size() -> None:
    generator = _generator()

    assert sample_map_path() == generator.OUTPUT
    assert generator.CELL_PX == SAMPLE_MAP_CELL_PX
