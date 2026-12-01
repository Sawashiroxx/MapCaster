"""Tests für Überblick, Schwarzbild, Drehung, Helligkeit und Geräteprofile."""

from collections.abc import Callable
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.battle_map import BattleMap, Rect
from mapcaster.domain.display import BeamerPlacement, Display
from mapcaster.domain.keystone import Corner, Keystone
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.table_setup import TableController
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.keystone_dialog import COARSE_STEP, FINE_STEP, KeystoneDialog
from mapcaster.ui.map_view import MapView
from mapcaster.ui.warp import warp_transform

TV = BeamerPlacement(
    Display("D2", 0, 0, 1920, 1080, is_primary=False, device="TV"), fullscreen=True
)
BEAMER = BeamerPlacement(
    Display("D3", 0, 0, 1280, 800, is_primary=False, device="Beamer"), fullscreen=True
)
LAPTOP = BeamerPlacement(Display("D1", 0, 0, 1536, 864, is_primary=True), fullscreen=False)


class Desk:
    def __init__(self, qtbot: QtBot, tmp_path: Path, settings: AppSettings) -> None:
        self.dm = DmWindow(THEMES, DEFAULT_THEME_ID)
        self.beamer = BeamerWindow()
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.beamer.resize(1000, 500)
        self.table = TableView()
        self.service = SettingsService(settings, JsonSettingsRepository(tmp_path / "s.json"))
        self.controller = TableController(self.dm, self.beamer, self.table, self.service)
        self.table.add_listener(
            lambda state: self.beamer.map_view.set_fixed_scale(state.beamer_scale, state.center)
        )

    def load_map(self) -> None:
        pixmap = QPixmap(2000, 1000)
        pixmap.fill(QColor("white"))
        self.dm.show_map(pixmap)
        self.beamer.show_map(pixmap)
        self.beamer.grab()  # Layout anwenden
        self.table.start_new_map(BattleMap(Path("a.png"), 2000, 1000))


@pytest.fixture
def desk(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> Desk:
    return Desk(qtbot, tmp_path, AppSettings())


def test_overview_shows_whole_map_with_frame_and_returns(desk: Desk) -> None:
    desk.load_map()
    desk.table.set_pixels_per_inch(100)
    desk.table.set_true_scale(True)
    view = desk.beamer.map_view
    section = view.visible_map_area()
    assert section == Rect(500, 250, 1000, 500)

    desk.dm.table_panel.overview_action.trigger()
    assert view.visible_map_area() == Rect(0, 0, 2000, 1000)
    # Der Rahmen zeigt, wo die Gruppe ist: im DM-Fenster und auf dem Tisch.
    assert desk.dm.map_view.viewport_outline == section
    assert view.viewport_outline == section
    assert view.grab().toImage().pixelColor(500, 125) != QColor("white")

    desk.controller.reset_view()
    assert not desk.dm.table_panel.overview_action.isChecked()
    assert view.visible_map_area() == section
    assert view.grab().toImage().pixelColor(1, 1) == QColor("white")


def test_overview_without_scale_changes_nothing(desk: Desk) -> None:
    desk.load_map()

    desk.dm.table_panel.overview_action.trigger()

    assert desk.beamer.map_view.visible_map_area() == Rect(0, 0, 2000, 1000)
    assert desk.dm.map_view.viewport_outline is None


def test_blackout_and_calibration(desk: Desk) -> None:
    desk.load_map()

    desk.dm.table_panel.blackout_action.trigger()
    assert desk.beamer.is_blackout
    assert desk.beamer.grab().toImage().pixelColor(500, 250) == QColor("black")

    desk.beamer.show_calibration()
    assert desk.beamer.is_calibrating
    desk.beamer.hide_calibration()
    assert desk.beamer.is_blackout

    desk.dm.table_panel.blackout_action.trigger()
    assert desk.beamer.grab().toImage().pixelColor(500, 250) == QColor("white")


def test_brightness_dims_and_is_saved(desk: Desk) -> None:
    desk.load_map()
    desk.controller.use_display(TV)

    desk.dm.table_panel.brightness_slider.setValue(50)

    assert desk.dm.table_panel.brightness_value.text() == "50 %"
    lightness = desk.beamer.map_view.grab().toImage().pixelColor(500, 250).lightness()
    assert lightness == pytest.approx(128, abs=2)
    assert desk.service.profile(TV.display.profile_key).brightness == 50


def test_brightness_is_saved_once_after_dragging(desk: Desk) -> None:
    chosen: list[int] = []
    panel = desk.dm.table_panel
    panel.brightness_chosen.connect(chosen.append)

    panel.brightness_slider.setSliderDown(True)
    panel.brightness_slider.setValue(80)
    panel.brightness_slider.setValue(40)
    assert chosen == []
    panel.brightness_slider.setSliderDown(False)

    assert chosen == [40]


def test_every_device_keeps_its_own_values(desk: Desk) -> None:
    desk.load_map()
    desk.controller.use_display(TV)
    desk.table.set_pixels_per_inch(50)
    desk.controller.save_calibration(50)
    next(a for a in desk.dm._rotation_group.actions() if a.data() == 180).trigger()
    desk.table.set_true_scale(True)

    desk.controller.use_display(BEAMER)
    assert desk.table.state.pixels_per_inch is None
    assert desk.table.state.beamer_scale is None
    assert not desk.dm.grid_panel.true_scale_action.isEnabled()
    assert [a.data() for a in desk.dm._rotation_group.actions() if a.isChecked()] == [0]

    # Kabel wieder dran: alles wie vorher, auch der echte Maßstab.
    desk.controller.use_display(TV)
    assert desk.service.profile(TV.display.profile_key) == DisplayProfile(50, 180, 100)
    assert desk.table.state.pixels_per_inch == 50
    assert desk.table.state.beamer_scale == 0.5
    assert [a.data() for a in desk.dm._rotation_group.actions() if a.isChecked()] == [180]


def test_old_calibration_moves_to_the_first_table_device(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    desk = Desk(qtbot, tmp_path, AppSettings(beamer_pixels_per_inch=40))

    desk.controller.use_display(LAPTOP)  # nur ein Fenster: noch kein Tisch-Gerät
    assert desk.table.state.pixels_per_inch == 40
    assert desk.service.current.beamer_pixels_per_inch == 40

    desk.controller.use_display(BEAMER)
    assert desk.service.profile(BEAMER.display.profile_key).pixels_per_inch == 40
    desk.controller.use_display(TV)
    assert desk.table.state.pixels_per_inch is None


def test_nothing_is_saved_before_a_device_is_known(desk: Desk) -> None:
    desk.controller.save_calibration(40)

    assert desk.service.current.display_profiles == {}


@pytest.mark.parametrize(
    ("rotation", "red_corner"),
    [(0, (2, 2)), (90, (197, 2)), (180, (197, 397)), (270, (2, 397))],
)
def test_rotation_turns_clockwise(
    qtbot: QtBot, qapp: QApplication, rotation: int, red_corner: tuple[int, int]
) -> None:
    view = MapView()
    qtbot.addWidget(view)
    view.resize(200, 400)
    # Bei 90 und 270 Grad liegt die Karte quer, damit sie das Fenster füllt.
    size = (400, 200) if rotation in (90, 270) else (200, 400)
    image = QImage(*size, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    painter = QPainter(image)
    painter.fillRect(0, 0, 20, 20, QColor("red"))
    painter.end()
    view.set_pixmap(QPixmap.fromImage(image))
    view.set_rotation(rotation)

    assert view.visible_map_area() == Rect(0, 0, *size)
    assert view.grab().toImage().pixelColor(*red_corner) == QColor("red")


SLANTED = Keystone(((0.1, 0.1), (0.9, 0.0), (1.0, 1.0), (0.0, 1.0)))


def test_adjusting_corners_previews_saves_and_asks_to_calibrate(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    infos: list[str] = []
    monkeypatch.setattr(desk.dm, "show_info", infos.append)
    desk.load_map()
    desk.controller.use_display(BEAMER)
    desk.table.set_pixels_per_inch(50)
    desk.controller.save_calibration(50)

    def adjust(before: Keystone, on_change: Callable[[Keystone], None]) -> Keystone:
        assert before == Keystone()
        assert desk.beamer._pages.currentWidget() is desk.beamer.keystone_pattern
        on_change(SLANTED)
        assert desk.beamer.keystone_pattern._keystone == SLANTED
        return SLANTED

    monkeypatch.setattr(desk.dm, "ask_keystone", adjust)
    desk.dm.keystone_requested.emit()

    profile = desk.service.profile(BEAMER.display.profile_key)
    assert profile.keystone == SLANTED
    assert profile.pixels_per_inch is None  # alte Messung gilt nicht mehr
    assert desk.table.state.pixels_per_inch is None
    assert "kalibrieren" in infos[0]
    assert desk.beamer._pages.currentWidget() is desk.beamer.map_view
    # Die schräge Ecke ist jetzt schwarz, die Mitte zeigt die Karte.
    image = desk.beamer.grab().toImage()
    assert image.pixelColor(20, 20) == QColor("black")
    assert image.pixelColor(500, 250) == QColor("white")

    desk.controller.use_display(TV)  # anderes Gerät: nicht entzerrt
    assert desk.beamer.map_view._keystone == Keystone()


def test_cancelled_adjusting_restores_everything(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk.load_map()
    desk.controller.use_display(BEAMER)
    desk.controller.save_calibration(50)

    def cancel(_before: Keystone, on_change: Callable[[Keystone], None]) -> None:
        on_change(SLANTED)

    monkeypatch.setattr(desk.dm, "ask_keystone", cancel)
    desk.dm.keystone_requested.emit()

    assert desk.beamer.map_view._keystone == Keystone()
    assert desk.service.profile(BEAMER.display.profile_key).pixels_per_inch == 50


def test_adjusting_without_a_device_does_nothing(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(desk.dm, "ask_keystone", lambda *_a: pytest.fail("darf nicht fragen"))

    desk.dm.keystone_requested.emit()


def test_calibration_line_is_warped_like_the_map(desk: Desk) -> None:
    desk.beamer.set_keystone(SLANTED)
    desk.beamer.show_calibration()

    image = desk.beamer.grab().toImage()

    assert image.pixelColor(500, 250) == QColor("black")  # unverzerrt läge die Linie hier


def test_dialog_moves_the_chosen_corner_with_the_arrow_keys(qtbot: QtBot) -> None:
    dialog = KeystoneDialog(Keystone())
    qtbot.addWidget(dialog)
    seen: list[Keystone] = []
    dialog.changed.connect(seen.append)

    QTest.keyClick(dialog, Qt.Key.Key_Right)
    QTest.keyClick(dialog, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert dialog.keystone.corners[Corner.TOP_LEFT] == pytest.approx((FINE_STEP, COARSE_STEP))
    dialog.corner_buttons[Corner.BOTTOM_RIGHT].click()
    QTest.keyClick(dialog, Qt.Key.Key_Right)  # schon am Rand: nichts passiert
    assert len(seen) == 2
    QTest.keyClick(dialog, Qt.Key.Key_Up)
    assert dialog.keystone.corners[Corner.BOTTOM_RIGHT] == pytest.approx((1, 1 - FINE_STEP))

    dialog.reset_button.click()
    assert dialog.keystone == Keystone()
    QTest.keyClick(dialog, Qt.Key.Key_Escape)
    assert dialog.result() == 0


def test_ask_keystone_returns_the_result_or_none(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Keystone] = []

    def run(dialog: KeystoneDialog) -> int:
        QTest.keyClick(dialog, Qt.Key.Key_Right)
        return answers.pop(0)

    answers = [1, 0]
    monkeypatch.setattr(KeystoneDialog, "exec", run)

    chosen = desk.dm.ask_keystone(Keystone(), seen.append)
    assert chosen is not None
    assert seen == [chosen]
    assert desk.dm.ask_keystone(Keystone(), seen.append) is None


def test_warp_puts_the_corners_where_they_belong() -> None:
    transform = warp_transform(QSize(1000, 500), SLANTED)

    assert transform.map(QPointF(0, 0)) == QPointF(100, 50)
    point = transform.map(QPointF(1000, 0))
    assert (point.x(), point.y()) == pytest.approx((900, 0))
