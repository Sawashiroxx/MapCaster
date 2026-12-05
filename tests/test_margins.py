"""Schwarzer Rand am Tisch: je Gerät in cm, schneidet nur ab, staucht nicht."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage, QPalette, QPixmap
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.application.display_profile import MAX_MARGIN_CM, DisplayProfile
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.display import BeamerPlacement, Display
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.units import Units
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.table_setup import TableController
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.map_view import MapView
from mapcaster.ui.margin_dialog import MarginDialog

BEAMER = BeamerPlacement(
    Display("D3", 0, 0, 1280, 800, is_primary=False, device="Beamer"), fullscreen=True
)
BLACK = QColor("black")
WHITE = QColor("white")


@pytest.mark.parametrize(
    "margins", [(1, 2, 3), (-1.0, 0, 0, 0), (0, 0, 0, MAX_MARGIN_CM + 1), (0, 0, True, 0)]
)
def test_invalid_margins_are_rejected(margins: tuple[float, ...]) -> None:
    with pytest.raises((TypeError, ValueError)):
        DisplayProfile(margins_cm=margins)


def test_profiles_from_newer_versions_still_load(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    path.write_text(
        json.dumps(
            {"display_profiles": {"TV": {"rotation": 90, "margins_cm": [1, 2, 3, 4], "neu": 1}}}
        ),
        encoding="utf-8",
    )
    profile = JsonSettingsRepository(path).load().display_profiles["TV"]
    assert (profile.rotation, profile.margins_cm) == (90, (1.0, 2.0, 3.0, 4.0))


def _black(view: MapView) -> MapView:
    """Wie im Beamer-Fenster: schwarz hinter der Karte."""
    palette = view.palette()
    palette.setColor(QPalette.ColorRole.Window, BLACK)
    view.setPalette(palette)
    view.setAutoFillBackground(True)
    return view


def _table(qtbot: QtBot, rotation: int = 0) -> MapView:
    view = _black(MapView(interactive=False))
    qtbot.addWidget(view)
    view.resize(400, 300)
    white = QPixmap(800, 600)
    white.fill(WHITE)
    view.set_pixmap(white)
    view.set_rotation(rotation)
    return view


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_margin_stays_black_and_the_map_keeps_its_scale(qtbot: QtBot, rotation: int) -> None:
    view = _table(qtbot, rotation)
    view.set_fixed_scale(0.25, (400, 300))
    scale = view.view_transform()
    view.set_margins(20, 30, 40, 50)
    image = view.grab().toImage()
    for x, y in ((10, 150), (380, 150), (200, 10), (200, 280)):  # links, rechts, oben, unten
        assert image.pixelColor(x, y) == BLACK, (x, y)
    assert image.pixelColor(200, 150) == WHITE
    transform = view.view_transform()
    assert scale is not None
    assert transform is not None
    assert transform.scale == scale.scale  # beschnitten, nicht gestaucht


def test_margin_never_shows_fogged_map(qtbot: QtBot) -> None:
    view = _table(qtbot, 90)
    fog = FogLayer(800, 600)
    view.set_fog(fog_to_image(fog), fog.cell_size)
    view.set_margins(13, 7, 21, 5)
    image = view.grab().toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    assert max(image.pixelColor(x, y).red() for y in range(300) for x in range(0, 400, 2)) <= 3


def test_frame_shows_where_the_picture_ends(qtbot: QtBot) -> None:
    view = _black(MapView(interactive=False))
    qtbot.addWidget(view)
    view.resize(400, 300)
    view.set_margins(20, 20, 20, 20)
    view.show_margin_frame(True)
    image = view.grab().toImage()
    assert image.pixelColor(21, 150) == WHITE  # Rahmen, auch ohne Karte
    view.show_margin_frame(False)
    assert view.grab().toImage().pixelColor(21, 150) != WHITE


class Desk:
    def __init__(self, qtbot: QtBot, tmp_path: Path) -> None:
        self.dm = DmWindow(THEMES, DEFAULT_THEME_ID)
        self.beamer = BeamerWindow()
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.beamer.resize(1000, 500)
        self.table = TableView()
        self.service = SettingsService(AppSettings(), JsonSettingsRepository(tmp_path / "s.json"))
        self.controller = TableController(self.dm, self.beamer, self.table, self.service)
        pixmap = QPixmap(2000, 1000)
        pixmap.fill(WHITE)
        self.dm.show_map(pixmap)
        self.beamer.show_map(pixmap)
        self.table.start_new_map(BattleMap(Path("a.png"), 2000, 1000))
        self.controller.use_display(BEAMER)


@pytest.fixture
def desk(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> Desk:
    del qapp
    return Desk(qtbot, tmp_path)


def test_margins_need_a_calibrated_table(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    infos: list[str] = []
    monkeypatch.setattr(desk.dm, "show_info", infos.append)
    monkeypatch.setattr(desk.dm, "ask_margins", lambda *_args: pytest.fail("nicht fragen"))
    desk.dm.margins_requested.emit()
    assert "kalibriert" in infos[0]


def test_margins_preview_save_per_device_and_cancel(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk.controller.save_calibration(50.8)  # 20 Pixel pro cm
    view = desk.beamer.map_view

    def adjust(
        before: tuple[float, ...], preview: Callable[[tuple[float, ...]], None]
    ) -> tuple[float, ...]:
        assert before == (0, 0, 0, 0)
        assert view._margin_frame  # Rahmen zeigt die Kante
        preview((1.0, 0.0, 2.0, 0.5))
        assert view.margins == (20, 0, 40, 10)
        return (1.0, 0.0, 2.0, 0.5)

    monkeypatch.setattr(desk.dm, "ask_margins", adjust)
    desk.dm.margins_requested.emit()
    assert not view._margin_frame
    assert view.margins == (20, 0, 40, 10)
    profile = desk.service.profile(BEAMER.display.profile_key)
    assert profile.margins_cm == (1.0, 0.0, 2.0, 0.5)
    image = desk.beamer.grab().toImage()  # das echte Tisch-Fenster
    assert image.pixelColor(3, 250) == BLACK  # links 10 Pixel Rand
    assert image.pixelColor(500, 490) == BLACK  # unten 40 Pixel Rand
    assert image.pixelColor(500, 250) == WHITE

    def cancel(_before: tuple[float, ...], preview: Callable[[tuple[float, ...]], None]) -> None:
        preview((5.0, 5.0, 5.0, 5.0))

    monkeypatch.setattr(desk.dm, "ask_margins", cancel)
    desk.dm.margins_requested.emit()
    assert view.margins == (20, 0, 40, 10)  # abgebrochen: wie vorher


def test_dialog_works_in_inches(qtbot: QtBot) -> None:
    dialog = MarginDialog((2.54, 0, 0, 0), Units.IMPERIAL)
    qtbot.addWidget(dialog)
    assert dialog.boxes[0].value() == pytest.approx(1.0)
    seen: list[tuple[float, ...]] = []
    dialog.changed.connect(seen.append)
    dialog.boxes[1].setValue(2.0)
    assert seen[-1] == (2.54, 5.08, 0.0, 0.0)
