"""UI-Tests für den Fog of War: echte Pixel, echte Mausaktionen, Werkzeugleiste."""

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QAction, QColor, QImage, QMouseEvent, QPalette, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QSlider
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.fog_tools import FogEditor, FogTool
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.updates import ReleaseInfo
from mapcaster.application.wall_board import WallBoard
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.token import TokenKind
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.map_view import MapView
from mapcaster.ui.qt_images import QtImageSizeReader

MAP_COLOR = QColor("#3cb44a")
BLACK = QColor("black")


def _pixmap(width: int = 200, height: int = 200) -> QPixmap:
    pixmap = QPixmap(width, height)
    pixmap.fill(MAP_COLOR)
    return pixmap


def _pixel(widget: MapView | BeamerWindow, x: int, y: int) -> QColor:
    return widget.grab().toImage().pixelColor(x, y)


def test_fog_image_has_one_pixel_per_cell() -> None:
    fog = FogLayer(4, 2)
    fog.reveal_rect(0, 0, 2, 2)

    image = fog_to_image(fog)

    assert (image.width(), image.height()) == (4, 2)
    assert image.format() == QImage.Format.Format_Alpha8
    assert image.pixelColor(0, 0).alpha() == 0  # aufgedeckt
    assert image.pixelColor(3, 1).alpha() == 255  # verdeckt


def test_beamer_hides_fogged_parts_completely(qtbot: QtBot) -> None:
    view = MapView()
    qtbot.addWidget(view)
    view.resize(200, 200)
    view.set_pixmap(_pixmap())
    fog = FogLayer(200, 200)
    fog.reveal_rect(0, 0, 100, 200)  # linke Hälfte aufgedeckt
    view.set_fog(fog_to_image(fog), fog.cell_size)

    assert _pixel(view, 50, 100) == MAP_COLOR
    assert _pixel(view, 150, 100) == BLACK


def test_dm_sees_fogged_parts_dimmed_not_hidden(qtbot: QtBot) -> None:
    view = MapView(interactive=True)
    qtbot.addWidget(view)
    view.resize(200, 200)
    view.set_pixmap(_pixmap())
    fog = FogLayer(200, 200)
    view.set_fog(fog_to_image(fog), fog.cell_size)

    color = _pixel(view, 100, 100)

    # Gedimmt: dunkler als die Karte, aber nicht schwarz.
    assert color != MAP_COLOR
    assert color != BLACK
    assert 0 < color.green() < MAP_COLOR.green()


def test_fog_follows_letterboxed_map(qtbot: QtBot) -> None:
    view = MapView()
    qtbot.addWidget(view)
    view.resize(400, 200)  # Karte 200x200 liegt mittig bei x 100..300
    view.set_pixmap(_pixmap())
    fog = FogLayer(200, 200)
    fog.reveal_rect(0, 0, 100, 200)
    view.set_fog(fog_to_image(fog), fog.cell_size)

    assert _pixel(view, 150, 100) == MAP_COLOR  # linke Kartenhälfte
    assert _pixel(view, 250, 100) == BLACK  # rechte Kartenhälfte


def test_new_map_drops_old_fog(qtbot: QtBot) -> None:
    view = MapView()
    qtbot.addWidget(view)
    fog = FogLayer(10, 10)
    view.set_pixmap(_pixmap())
    view.set_fog(fog_to_image(fog), 1)

    view.set_pixmap(_pixmap())

    assert not view.has_fog


def test_brush_click_and_drag_emit_map_coordinates(qtbot: QtBot) -> None:
    view = MapView(interactive=True)
    qtbot.addWidget(view)
    view.resize(400, 400)
    view.set_pixmap(_pixmap(1000, 1000))  # Faktor 2,5 zwischen Fenster und Karte
    with qtbot.waitExposed(view):
        view.show()
    points: list[tuple[float, float]] = []
    view.brush_point.connect(lambda x, y: points.append((x, y)))

    QTest.mousePress(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(200, 200)
    )
    QTest.mouseMove(view, QPoint(240, 200))
    QTest.mouseRelease(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(240, 200)
    )

    assert points[0] == pytest.approx((500, 500))
    assert points[-1] == pytest.approx((600, 500))


def test_rect_drag_emits_corners(qtbot: QtBot) -> None:
    view = MapView(interactive=True)
    qtbot.addWidget(view)
    view.resize(200, 200)
    view.set_pixmap(_pixmap(400, 400))
    view.set_brush_mode(brush=False)
    with qtbot.waitExposed(view):
        view.show()

    with qtbot.waitSignal(view.rect_finished, timeout=1000) as blocker:
        QTest.mousePress(
            view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(10, 20)
        )
        QTest.mouseMove(view, QPoint(60, 70))
        QTest.mouseRelease(
            view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(60, 70)
        )

    assert blocker.args == pytest.approx([20, 40, 120, 140])

    with qtbot.assertNotEmitted(view.rect_finished):
        QTest.mouseClick(
            view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(10, 20)
        )


def test_beamer_view_ignores_mouse(qtbot: QtBot) -> None:
    view = MapView()
    qtbot.addWidget(view)
    view.resize(200, 200)
    view.set_pixmap(_pixmap())
    with qtbot.waitExposed(view):
        view.show()

    with qtbot.assertNotEmitted(view.brush_point):
        QTest.mouseClick(
            view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(100, 100)
        )


def _toolbar_action(window: DmWindow, text: str) -> QAction:
    found = [a for a in window.fog_panel.actions() if a.text() == text]
    assert len(found) == 1, text
    return found[0]


def test_fog_toolbar_is_disabled_until_a_map_is_shown(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)

    assert not window.fog_panel.isEnabled()
    window.show_map(_pixmap())
    assert window.fog_panel.isEnabled()


@pytest.mark.parametrize(
    ("text", "tool", "shortcut"),
    [
        ("Pinsel auf", FogTool.REVEAL_BRUSH, "1"),
        ("Pinsel zu", FogTool.HIDE_BRUSH, "2"),
        ("Rechteck auf", FogTool.REVEAL_RECT, "3"),
        ("Rechteck zu", FogTool.HIDE_RECT, "4"),
    ],
)
def test_tool_buttons_emit_tool_and_have_shortcuts(
    qtbot: QtBot, text: str, tool: FogTool, shortcut: str
) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    window.show_map(_pixmap())
    action = _toolbar_action(window, text)

    assert action.shortcut().toString() == shortcut
    with qtbot.waitSignal(window.fog_tool_selected, timeout=1000) as blocker:
        action.trigger()
    assert blocker.args == [tool.value]
    assert action.isChecked()


def test_brush_slider_and_bracket_shortcuts(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    slider = window.findChild(QSlider, "brush_size")
    assert slider is not None
    values: list[int] = []
    window.brush_radius_changed.connect(values.append)
    bigger = window.fog_panel.brush_bigger_action
    smaller = window.fog_panel.brush_smaller_action

    slider.setValue(100)
    bigger.trigger()
    smaller.trigger()

    assert values == [100, 125, 100]
    assert bigger.shortcut().toString() == "]"
    assert smaller.shortcut().toString() == "["


@pytest.mark.parametrize(("answer", "emitted"), [(True, 1), (False, 0)])
def test_reveal_all_and_hide_all_need_confirmation(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, answer: bool, emitted: int
) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    window.show_map(_pixmap())
    monkeypatch.setattr(window, "ask_yes_no", lambda *_args: answer)
    revealed: list[bool] = []
    hidden: list[bool] = []
    window.reveal_all_requested.connect(lambda: revealed.append(True))
    window.hide_all_requested.connect(lambda: hidden.append(True))

    _toolbar_action(window, "Alles auf").trigger()
    _toolbar_action(window, "Alles zu").trigger()

    assert len(revealed) == emitted
    assert len(hidden) == emitted


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def test_whole_flow_from_map_to_beamer(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    map_file = tmp_path / "gruft.png"
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(map_file))
    fog_editor = FogEditor()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm_window, beamer_window = start_ui(
        qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), Workspace(fog=fog_editor)
    )
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    beamer_window.resize(300, 300)

    dm_window.map_file_chosen.emit(str(map_file))
    center = beamer_window.map_view.map_rect()
    assert center is not None
    cx, cy = int(center.x + center.width / 2), int(center.y + center.height / 2)

    # Neue Karte: Spieler sehen nichts.
    assert _pixel(beamer_window, cx, cy) == BLACK

    # DM malt in der Mitte: dort sehen die Spieler jetzt die Karte.
    dm_window.map_view.brush_point.emit(150.0, 150.0)
    assert _pixel(beamer_window, cx, cy) == MAP_COLOR

    # Pinselgröße aus dem Regler kommt im Editor an.
    slider = dm_window.findChild(QSlider, "brush_size")
    assert slider is not None
    slider.setValue(200)
    assert fog_editor.brush_radius == 200

    # Rechteck-Werkzeug: verdeckt die Mitte wieder.
    _toolbar_action(dm_window, "Rechteck zu").trigger()
    dm_window.map_view.rect_finished.emit(100.0, 100.0, 200.0, 200.0)
    assert _pixel(beamer_window, cx, cy) == BLACK


def test_ctrl_z_undoes_the_last_action(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    map_file = tmp_path / "gruft.png"
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(map_file))
    fog_editor = FogEditor()
    walls = WallBoard()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm_window, beamer_window = start_ui(
        qapp,
        service,
        MapSession(QtImageSizeReader()),
        _NoUpdates(),
        Workspace(fog=fog_editor, walls=walls),
    )
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    dm_window.map_file_chosen.emit(str(map_file))
    assert dm_window.undo_action.shortcut().toString() == "Ctrl+Z"

    dm_window.map_view.brush_started.emit()
    dm_window.map_view.brush_point.emit(150.0, 150.0)
    dm_window.map_view.wall_drawn.emit(0.0, 0.0, 200.0, 0.0)
    assert fog_editor.fog is not None
    assert fog_editor.fog.revealed_fraction() > 0

    dm_window.wall_panel.draw_action.trigger()
    dm_window.undo_action.trigger()
    assert walls.walls == ()
    assert fog_editor.fog.revealed_fraction() > 0

    dm_window.wall_panel.release_tool()
    dm_window.undo_action.trigger()
    assert fog_editor.fog.revealed_fraction() == 0.0


def test_pressing_brush_starts_a_stroke(qtbot: QtBot) -> None:
    view = MapView(interactive=True)
    qtbot.addWidget(view)
    view.resize(200, 200)
    view.set_pixmap(_pixmap())
    with qtbot.waitExposed(view):
        view.show()
    started: list[bool] = []
    view.brush_started.connect(lambda: started.append(True))

    QTest.mouseClick(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(50, 50)
    )
    view.set_brush_mode(brush=False)
    QTest.mouseClick(
        view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(50, 50)
    )

    assert started == [True]


def test_fog_tool_off_leaves_the_fog_alone(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    map_file = tmp_path / "gruft.png"
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(map_file))
    tools = Workspace()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm_window, beamer_window = start_ui(
        qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools
    )
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    dm_window.map_file_chosen.emit(str(map_file))
    dm_window.grab()
    tools.tokens.add("Held", size=1.0, color="#2e6fd8", x=50, y=50)
    view = dm_window.map_view
    off = next(a for a in dm_window.fog_panel.tool_actions if a.data() == FogTool.OFF.value)
    assert off.shortcut().toString() == "5"
    fog = tools.fog.fog
    assert fog is not None

    def drag(x0: float, y0: float, x1: float, y1: float) -> None:
        transform = view.view_transform()
        assert transform is not None
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        for kind, spot, button, held in (
            (QEvent.Type.MouseButtonPress, (x0, y0), left, left),
            (QEvent.Type.MouseMove, (x1, y1), none, left),
            (QEvent.Type.MouseButtonRelease, (x1, y1), left, none),
        ):
            point = QPointF(*transform.to_view(*spot))
            event = QMouseEvent(
                kind,
                point,
                view.mapToGlobal(point),
                button,
                held,
                Qt.KeyboardModifier.NoModifier,
            )
            QApplication.sendEvent(view, event)

    off.trigger()
    drag(200, 200, 250, 250)
    tools.fog.apply_rect(0, 0, 300, 300)
    tools.fog.brush_at(100, 100)
    assert fog.revealed_fraction() == 0.0
    drag(50, 50, 150, 200)  # Figur lässt sich weiter ziehen
    assert tools.tokens.tokens[0].x > 100
    view.grab()

    dm_window.fog_panel.tool_actions[0].trigger()
    drag(200, 250, 250, 250)
    assert fog.revealed_fraction() > 0.0


def test_fog_can_be_painted_over_a_hidden_big_trap(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    map_file = tmp_path / "gruft.png"
    image = QImage(300, 300, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(map_file))
    tools = Workspace()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm_window, beamer_window = start_ui(
        qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools
    )
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    dm_window.map_file_chosen.emit(str(map_file))
    dm_window.grab()
    pit = TokenTemplate("Grube", TokenKind.TRAP, 4.0, "#d4a017", hidden=True)
    tools.tokens.place(pit, 150, 150)
    tools.tokens.select(None)
    trap_x = tools.tokens.tokens[0].x
    view = dm_window.map_view
    fog = tools.fog.fog
    assert fog is not None
    dm_window.fog_panel.tool_actions[0].trigger()  # Pinsel auf

    transform = view.view_transform()
    assert transform is not None
    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    for kind, spot, button, held in (
        (QEvent.Type.MouseButtonPress, (60, 60), left, left),
        (QEvent.Type.MouseMove, (80, 60), none, left),
        (QEvent.Type.MouseButtonRelease, (80, 60), left, none),
    ):
        point = QPointF(*transform.to_view(*spot))
        event = QMouseEvent(
            kind, point, view.mapToGlobal(point), button, held, Qt.KeyboardModifier.NoModifier
        )
        QApplication.sendEvent(view, event)

    # Auf der Fläche der Falle (nicht am Zeichen) malt der Pinsel, statt die Falle zu greifen.
    assert fog.revealed_fraction() > 0.0
    assert tools.tokens.tokens[0].x == trap_x


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("ratio", [1.25, 1.5, 1.75])
def test_turned_table_hides_the_map_edge_at_any_scaling(
    qtbot: QtBot, rotation: int, ratio: float
) -> None:
    """Windows-Skalierung und gedrehtes Bild: auch am Kartenrand kein Lichtstreif."""
    view = MapView()
    qtbot.addWidget(view)
    view.resize(1536, 864)
    # Wie am Tisch: schwarzer Hintergrund neben der Karte.
    palette = view.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor("black"))
    view.setPalette(palette)
    view.setAutoFillBackground(True)
    white = QPixmap(1000, 700)
    white.fill(QColor("white"))
    view.set_pixmap(white)
    fog = FogLayer(1000, 700)
    view.set_fog(fog_to_image(fog), fog.cell_size)
    view.set_rotation(rotation)
    image = QImage(round(1536 * ratio), round(864 * ratio), QImage.Format.Format_RGB32)
    image.setDevicePixelRatio(ratio)
    image.fill(QColor("black"))
    view.render(image)
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8)
    brightest = max(
        gray.pixelColor(x, y).red()
        for y in range(0, gray.height(), 1)
        for x in range(0, gray.width(), 3)
    )
    assert brightest <= 3
