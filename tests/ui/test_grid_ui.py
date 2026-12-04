"""UI-Tests für Raster, echten Maßstab, Beamer-Ausschnitt und Kalibrierung."""

from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog
from pytestqt.qtbot import QtBot

from mapcaster.app import start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.battle_map import Rect
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.calibration_pattern import LINE_FRACTION
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.grid_panel import NEED_CALIBRATION_TEXT, GridPanel
from mapcaster.ui.map_view import GRID_COLOR, VIEWPORT_COLOR, MapView

LEFT_COLOR = QColor("#c0392b")
RIGHT_COLOR = QColor("#27ae60")
PLAIN = QColor("#d0c090")
BLACK = QColor("black")


def _split_pixmap(width: int = 400, height: int = 400) -> QPixmap:
    """Linke Hälfte rot, rechte Hälfte grün: zeigt, welcher Teil zu sehen ist."""
    pixmap = QPixmap(width, height)
    pixmap.fill(RIGHT_COLOR)
    painter = QPainter(pixmap)
    painter.fillRect(0, 0, width // 2, height, LEFT_COLOR)
    painter.end()
    return pixmap


def _plain_pixmap(width: int = 200, height: int = 200) -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill(PLAIN)
    return pixmap


def _pixel(widget: MapView | BeamerWindow, x: int, y: int) -> QColor:
    return widget.grab().toImage().pixelColor(x, y)


def _view(qtbot: QtBot, *, interactive: bool = False, size: int = 200) -> MapView:
    view = MapView(interactive=interactive)
    qtbot.addWidget(view)
    view.resize(size, size)
    return view


# --- Echter Maßstab und Ausschnitt -----------------------------------------


def test_fit_shows_whole_map(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_split_pixmap())

    # Eingepasst: Fenster-x 190 ist Karten-x 380, also die grüne Hälfte.
    assert _pixel(view, 190, 100) == RIGHT_COLOR


def test_fixed_scale_shows_part_around_center(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_split_pixmap())

    # Maßstab 1 um Karten-x 100: Fenster zeigt Karten-x 0..200, nur die rote Hälfte.
    view.set_fixed_scale(1.0, (100, 200))

    assert _pixel(view, 190, 100) == LEFT_COLOR
    assert view.visible_map_area() == Rect(0, 100, 200, 200)
    assert view.map_rect() == Rect(0, -100, 400, 400)


def test_fixed_scale_can_be_switched_back_to_fit(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_split_pixmap())
    view.set_fixed_scale(1.0, (100, 200))

    view.set_fixed_scale(None, (0, 0))

    assert view.map_rect() == Rect(0, 0, 200, 200)


def test_fixed_scale_moves_fog_with_the_map(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_split_pixmap())
    fog = FogLayer(400, 400)
    fog.reveal_rect(0, 0, 200, 400)  # rote Hälfte aufgedeckt
    view.set_fog(fog_to_image(fog), fog.cell_size)

    view.set_fixed_scale(1.0, (200, 200))  # Kartenmitte in Fenstermitte

    assert _pixel(view, 90, 100) == LEFT_COLOR  # Karten-x 190: aufgedeckt
    assert _pixel(view, 110, 100) == BLACK  # Karten-x 210: verdeckt


def test_no_map_has_no_visible_area(qtbot: QtBot) -> None:
    view = _view(qtbot)

    assert view.view_transform() is None
    assert view.visible_map_area() is None


# --- Raster ----------------------------------------------------------------


def test_grid_lines_are_drawn_where_the_grid_says(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_plain_pixmap())

    view.set_grid(GridSpec(50, offset_x=20))

    image = view.grab().toImage()
    line_column = [image.pixelColor(x, 35) for x in (69, 70)]
    assert any(color != PLAIN for color in line_column)  # Linie bei x = 70
    assert image.pixelColor(45, 35) == PLAIN  # mitten im Feld keine Linie
    assert image.pixelColor(35, 50) != PLAIN or image.pixelColor(35, 49) != PLAIN


def _dark_pixels_in_row(view: MapView, y: int, x_from: int, x_to: int) -> int:
    image = view.grab().toImage()
    return sum(1 for x in range(x_from, x_to) if image.pixelColor(x, y) != PLAIN)


def test_grid_lines_are_thicker_on_beamer_than_in_dm(qtbot: QtBot) -> None:
    beamer = _view(qtbot)
    dm = _view(qtbot, interactive=True)
    for view in (beamer, dm):
        view.set_pixmap(_plain_pixmap())
        view.set_grid(GridSpec(50))

    # Zeile 25 schneidet nur die senkrechte Linie bei x = 50.
    assert _dark_pixels_in_row(beamer, 25, 40, 60) == 2
    assert _dark_pixels_in_row(dm, 25, 40, 60) == 1


def test_grid_can_be_hidden(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_plain_pixmap())
    view.set_grid(GridSpec(50))

    view.set_grid(None)

    image = view.grab().toImage()
    assert all(image.pixelColor(x, 25) == PLAIN for x in range(45, 56))


def test_grid_stays_hidden_under_fog_on_beamer(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_plain_pixmap())
    fog = FogLayer(200, 200)
    view.set_fog(fog_to_image(fog), fog.cell_size)

    view.set_grid(GridSpec(50))

    image = view.grab().toImage()
    assert all(image.pixelColor(x, 25) == BLACK for x in range(45, 56))


# --- DM: Rahmen und Verschieben -------------------------------------------


def test_dm_draws_viewport_outline(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_pixmap(_plain_pixmap(400, 400))  # Maßstab 0,5 im 200er-Fenster

    view.set_viewport_outline(Rect(100, 100, 200, 200))

    image = view.grab().toImage()
    edge = [image.pixelColor(x, 100) for x in (49, 50, 51)]
    assert VIEWPORT_COLOR in edge  # linke Kante bei Fenster-x 50
    assert image.pixelColor(100, 100) == PLAIN  # innen kein Rahmen


def _right_mouse(view: MapView, kind: QMouseEvent.Type, x: float, y: float) -> None:
    pressed = (
        Qt.MouseButton.NoButton
        if kind == QMouseEvent.Type.MouseButtonRelease
        else (Qt.MouseButton.RightButton)
    )
    button = (
        Qt.MouseButton.NoButton
        if kind == QMouseEvent.Type.MouseMove
        else (Qt.MouseButton.RightButton)
    )
    point = QPointF(x, y)
    event = QMouseEvent(
        kind, point, view.mapToGlobal(point), button, pressed, Qt.KeyboardModifier.NoModifier
    )
    QApplication.sendEvent(view, event)


def test_right_drag_reports_movement_in_map_pixels(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_pixmap(_plain_pixmap(400, 400))  # 1 Fensterpixel = 2 Kartenpixel
    moves: list[tuple[float, float]] = []
    view.pan_dragged.connect(lambda dx, dy: moves.append((dx, dy)))
    brushes: list[tuple[float, float]] = []
    view.brush_point.connect(lambda x, y: brushes.append((x, y)))

    _right_mouse(view, QMouseEvent.Type.MouseButtonPress, 100, 100)
    _right_mouse(view, QMouseEvent.Type.MouseMove, 110, 80)
    _right_mouse(view, QMouseEvent.Type.MouseMove, 115, 80)
    _right_mouse(view, QMouseEvent.Type.MouseButtonRelease, 115, 80)
    _right_mouse(view, QMouseEvent.Type.MouseMove, 150, 150)  # losgelassen: nichts mehr

    assert moves == [(20, -40), (10, 0)]
    assert brushes == []  # rechte Taste malt keinen Nebel


def test_beamer_ignores_right_drag(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_pixmap(_plain_pixmap())
    moves: list[tuple[float, float]] = []
    view.pan_dragged.connect(lambda dx, dy: moves.append((dx, dy)))

    _right_mouse(view, QMouseEvent.Type.MouseButtonPress, 100, 100)
    _right_mouse(view, QMouseEvent.Type.MouseMove, 120, 100)

    assert moves == []


def test_resize_is_reported(qtbot: QtBot) -> None:
    view = _view(qtbot)
    with qtbot.waitExposed(view):
        view.show()

    with qtbot.waitSignal(view.resized, timeout=1000):
        view.resize(300, 250)


# --- Kalibrierbild ---------------------------------------------------------


def test_beamer_calibration_line(qtbot: QtBot) -> None:
    beamer = BeamerWindow()
    qtbot.addWidget(beamer)
    beamer.resize(1000, 400)
    beamer.show()

    line_px = beamer.show_calibration()

    assert line_px == round(1000 * LINE_FRACTION)
    assert beamer.is_calibrating
    image = beamer.grab().toImage()
    middle = 200
    assert image.pixelColor(500, middle) == QColor("white")
    assert image.pixelColor(100 + 5, middle) == QColor("white")  # Linie beginnt bei x 100
    assert image.pixelColor(100 - 5, middle) == BLACK
    assert image.pixelColor(900 + 5, middle) == BLACK  # und endet bei x 900

    beamer.hide_calibration()
    assert not beamer.is_calibrating


def test_calibration_line_length_stays_fixed(qtbot: QtBot) -> None:
    beamer = BeamerWindow()
    qtbot.addWidget(beamer)
    beamer.resize(1000, 400)
    beamer.show()
    line_px = beamer.show_calibration()

    beamer.resize(500, 400)

    assert beamer.calibration.line_px == line_px


# --- Werkzeugleiste --------------------------------------------------------


def _toolbar(qtbot: QtBot) -> tuple[DmWindow, GridPanel]:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    return window, window.grid_panel


def test_toolbar_reports_grid_values(qtbot: QtBot) -> None:
    _window, toolbar = _toolbar(qtbot)
    seen: list[tuple[float, float, float]] = []
    toolbar.grid_changed.connect(lambda c, x, y: seen.append((c, x, y)))

    toolbar.cell_size.setValue(70.5)
    toolbar.offset_y.setValue(12)

    assert seen == [(70.5, 0, 0), (70.5, 0, 12)]


def test_toolbar_spin_boxes_cover_allowed_grid_range(qtbot: QtBot) -> None:
    _window, toolbar = _toolbar(qtbot)

    toolbar.cell_size.setValue(0)
    assert GridSpec(toolbar.cell_size.value())  # kleinster Wert ist gültig
    toolbar.cell_size.setValue(99999)
    assert GridSpec(toolbar.cell_size.value())  # größter auch


def test_true_scale_is_locked_until_calibrated(qtbot: QtBot) -> None:
    _window, toolbar = _toolbar(qtbot)

    assert not toolbar.true_scale_action.isEnabled()
    assert "nicht kalibriert" in toolbar.calibration_label.text()

    toolbar.set_calibration(100)  # ganze Zahl, wie sie aus settings.json kommen kann
    assert "100" in toolbar.calibration_label.text()
    toolbar.set_calibration(41.25)
    assert toolbar.true_scale_action.isEnabled()
    assert "41" in toolbar.calibration_label.text()
    toolbar.true_scale_action.setChecked(True)
    toolbar.set_calibration(None)

    assert not toolbar.true_scale_action.isEnabled()
    assert not toolbar.true_scale_action.isChecked()
    assert "nicht kalibriert" in toolbar.calibration_label.text()


def _active(qtbot: QtBot) -> tuple[DmWindow, GridPanel]:
    window, toolbar = _toolbar(qtbot)
    # waitExposed/waitActive warten nur als Kontextmanager (pytest-qt-Doku).
    with qtbot.waitExposed(window):
        window.show()
    # Tastenkürzel wirken nur im aktiven Fenster.
    with qtbot.waitActive(window):
        window.activateWindow()
    assert window.isActiveWindow()
    return window, toolbar


def test_grid_shortcut_toggles_grid(qtbot: QtBot) -> None:
    window, toolbar = _active(qtbot)

    QTest.keyClick(window, Qt.Key.Key_G)

    assert toolbar.grid_action.isChecked()


def test_spin_boxes_do_not_grab_focus_on_start(qtbot: QtBot) -> None:
    window, toolbar = _active(qtbot)

    focused = QApplication.focusWidget()
    assert focused not in (toolbar.cell_size, toolbar.offset_x, toolbar.offset_y)
    assert toolbar.cell_size.focusPolicy() == Qt.FocusPolicy.ClickFocus
    assert window.isActiveWindow()  # Fokus wurde wirklich vergeben, nur nicht ans Feld


def test_digits_go_into_spin_box_and_focus_returns_after_enter(qtbot: QtBot) -> None:
    window, toolbar = _active(qtbot)
    window.fog_panel.setEnabled(True)
    tools = window.fog_panel.actions()[:4]
    box = toolbar.cell_size
    box.setFocus()
    box.selectAll()

    # "3" und "4" sind auch Nebel-Tasten: im Feld müssen sie als Ziffern ankommen.
    QTest.keyClicks(box, "34")
    QTest.keyClick(box, Qt.Key.Key_Return)

    assert box.value() == 34
    assert tools[0].isChecked()  # Werkzeug unverändert
    assert not box.hasFocus()

    # Danach wirken die Nebel-Tasten wieder.
    QTest.keyClick(window, Qt.Key.Key_2)
    assert tools[1].isChecked()


def test_ask_calibration_cm(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    window, _unused = _toolbar(qtbot)
    monkeypatch.setattr(QInputDialog, "getDouble", lambda *_a: (42.5, True))
    assert window.ask_calibration_cm() == 42.5
    monkeypatch.setattr(QInputDialog, "getDouble", lambda *_a: (42.5, False))
    assert window.ask_calibration_cm() is None


# --- Ganzer Ablauf ---------------------------------------------------------


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def _start(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    settings: AppSettings,
) -> tuple[DmWindow, BeamerWindow, SettingsService, list[str]]:
    service = SettingsService(settings, JsonSettingsRepository(tmp_path / "s.json"))
    dm, beamer = start_ui(qapp, service, MapSession(_SizeReader()), _NoUpdates())
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    beamer.resize(1000, 500)
    beamer.show()
    messages: list[str] = []
    monkeypatch.setattr(dm, "show_info", messages.append)
    monkeypatch.setattr(dm, "show_error", lambda text: messages.append("FEHLER " + text))
    return dm, beamer, service, messages


class _SizeReader:
    def read_size(self, path: Path) -> tuple[int, int]:
        image = QImage(str(path))
        return image.width(), image.height()


def _map_file(tmp_path: Path) -> Path:
    path = tmp_path / "karte.png"
    assert _split_pixmap().save(str(path))
    return path


def test_calibration_flow_saves_and_unlocks_true_scale(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, service, messages = _start(
        qtbot, qapp, tmp_path, monkeypatch, AppSettings(check_for_updates=False)
    )
    calibrating_while_asked: list[bool] = []

    def measure() -> float:
        calibrating_while_asked.append(beamer.is_calibrating)
        return 20.32  # 800 px Linie (80 % von 1000) auf 8 Zoll -> 100 px/Zoll

    monkeypatch.setattr(dm, "ask_calibration_cm", measure)

    dm.grid_panel.calibrate_action.trigger()

    assert calibrating_while_asked == [True]
    assert not beamer.is_calibrating
    (profile,) = service.current.display_profiles.values()
    assert profile.pixels_per_inch == pytest.approx(100)
    assert dm.grid_panel.true_scale_action.isEnabled()
    assert messages and "100.0" in messages[0]
    # Gespeichert, also auch nach einem Neustart da.
    reloaded = JsonSettingsRepository(tmp_path / "s.json").load()
    (profile,) = reloaded.display_profiles.values()
    assert profile.pixels_per_inch == pytest.approx(100)


def test_cancelled_calibration_changes_nothing(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, service, messages = _start(
        qtbot, qapp, tmp_path, monkeypatch, AppSettings(check_for_updates=False)
    )
    monkeypatch.setattr(dm, "ask_calibration_cm", lambda: None)

    dm.grid_panel.calibrate_action.trigger()

    assert not beamer.is_calibrating
    assert service.current.display_profiles == {}
    assert not dm.grid_panel.true_scale_action.isEnabled()
    assert messages == []


def test_implausible_calibration_shows_error(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, service, messages = _start(
        qtbot, qapp, tmp_path, monkeypatch, AppSettings(check_for_updates=False)
    )
    monkeypatch.setattr(dm, "ask_calibration_cm", lambda: 0.1)

    dm.grid_panel.calibrate_action.trigger()

    assert not beamer.is_calibrating
    assert service.current.display_profiles == {}
    assert len(messages) == 1
    assert messages[0].startswith("FEHLER")


def test_true_scale_flow_with_grid_and_panning(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, _service, _messages = _start(
        qtbot,
        qapp,
        tmp_path,
        monkeypatch,
        AppSettings(check_for_updates=False, beamer_pixels_per_inch=100),
    )
    toolbar = dm.grid_panel
    assert toolbar.true_scale_action.isEnabled()  # gespeicherte Kalibrierung gilt sofort

    dm.map_file_chosen.emit(str(_map_file(tmp_path)))
    toolbar.cell_size.setValue(100)  # 100 Kartenpixel = 1 Feld = 100 Beamerpixel
    assert beamer.map_view.map_rect() == Rect(250, 0, 500, 500)  # noch eingepasst

    toolbar.true_scale_action.trigger()

    # Maßstab 1, Kartenmitte (200, 200) in Beamermitte (500, 250).
    assert beamer.map_view.map_rect() == Rect(300, 50, 400, 400)
    assert dm.map_view.viewport_outline == beamer.map_view.visible_map_area()

    dm.map_view.pan_dragged.emit(50, -20)
    assert beamer.map_view.map_rect() == Rect(250, 70, 400, 400)

    toolbar.true_scale_action.trigger()  # aus: wieder einpassen, Verschieben wirkungslos
    dm.map_view.pan_dragged.emit(1000, 1000)
    assert beamer.map_view.map_rect() == Rect(250, 0, 500, 500)
    assert dm.map_view.viewport_outline is None

    # Wieder an: Der Ausschnitt steht noch da, wo er vorher war.
    toolbar.true_scale_action.trigger()
    assert beamer.map_view.map_rect() == Rect(250, 70, 400, 400)


def test_grid_toggle_reaches_both_views(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, _service, _messages = _start(
        qtbot, qapp, tmp_path, monkeypatch, AppSettings(check_for_updates=False)
    )
    dm.map_file_chosen.emit(str(_map_file(tmp_path)))
    dm.reveal_all_requested.emit()  # sonst verdeckt der Nebel das Raster auf dem Beamer
    toolbar = dm.grid_panel
    toolbar.cell_size.setValue(100)
    dm_before = dm.map_view.grab().toImage()
    beamer_before = beamer.map_view.grab().toImage()

    toolbar.grid_action.trigger()

    assert dm.map_view.grab().toImage() != dm_before
    assert beamer.map_view.grab().toImage() != beamer_before
    toolbar.grid_action.trigger()
    assert dm.map_view.grab().toImage() == dm_before
    assert beamer.map_view.grab().toImage() == beamer_before


def test_beamer_resize_updates_outline(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, _service, _messages = _start(
        qtbot,
        qapp,
        tmp_path,
        monkeypatch,
        AppSettings(check_for_updates=False, beamer_pixels_per_inch=100),
    )
    dm.map_file_chosen.emit(str(_map_file(tmp_path)))
    dm.grid_panel.true_scale_action.trigger()

    beamer.resize(600, 300)
    qtbot.waitUntil(lambda: beamer.map_view.width() == 600)

    assert dm.map_view.viewport_outline == beamer.map_view.visible_map_area()


def test_grid_color_is_opaque_for_speed() -> None:
    # Halbdurchsichtige Linien machen das Zeichnen großer Karten ~7-mal langsamer.
    assert GRID_COLOR.alpha() == 255


def test_true_scale_key_without_calibration_offers_to_calibrate(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer, _service, _messages = _start(
        qtbot, qapp, tmp_path, monkeypatch, AppSettings(check_for_updates=False)
    )
    panel = dm.grid_panel
    locked = panel.locked_scale_action
    assert locked in panel.actions()
    assert locked.shortcut() == panel.true_scale_action.shortcut()
    assert locked.isEnabled()
    assert not panel.true_scale_action.isEnabled()
    assert not dm.table_panel.scale_hint.isHidden()
    questions: list[str] = []
    answer = [False]

    def ask(_title: str, text: str, _details: str = "") -> bool:
        questions.append(text)
        return answer[0]

    monkeypatch.setattr(dm, "ask_yes_no", ask)
    asked_cm: list[bool] = []

    def measured() -> float:
        asked_cm.append(beamer.is_calibrating)
        return 10.0

    monkeypatch.setattr(dm, "ask_calibration_cm", measured)

    locked.trigger()  # "Nein": nichts passiert
    assert questions == [NEED_CALIBRATION_TEXT]
    assert asked_cm == []

    answer[0] = True
    locked.trigger()
    assert asked_cm == [True]
    assert panel.true_scale_action.isEnabled()
    assert not locked.isEnabled()  # jetzt schaltet M wieder den Maßstab

    panel.true_scale_action.trigger()
    assert dm.table_panel.scale_hint.isHidden()
    panel.true_scale_action.trigger()
    assert not dm.table_panel.scale_hint.isHidden()
