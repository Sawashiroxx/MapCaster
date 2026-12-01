"""Tests für den Zoom im DM-Fenster."""

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QPixmap, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.map_view import MAX_ZOOM, MapView

NO_MODIFIER = Qt.KeyboardModifier.NoModifier


def _view(qtbot: QtBot, *, interactive: bool = True) -> MapView:
    view = MapView(interactive=interactive)
    qtbot.addWidget(view)
    view.resize(400, 400)
    view.set_pixmap(QPixmap(1000, 1000))
    with qtbot.waitExposed(view):
        view.show()
    return view


def _wheel(view: MapView, x: float, y: float, notches: int) -> None:
    position = QPointF(x, y)
    event = QWheelEvent(
        position,
        view.mapToGlobal(position),
        QPoint(),
        QPoint(0, 120 * notches),
        Qt.MouseButton.NoButton,
        NO_MODIFIER,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(view, event)


def _map_point(view: MapView, x: float, y: float) -> tuple[float, float]:
    transform = view.view_transform()
    assert transform is not None
    return transform.to_map(x, y)


def test_wheel_zooms_around_the_mouse(qtbot: QtBot) -> None:
    view = _view(qtbot)
    before = _map_point(view, 250, 150)

    _wheel(view, 250, 150, 3)

    assert view.zoom == pytest.approx(1.25**3)
    assert _map_point(view, 250, 150) == pytest.approx(before)


def test_zoom_is_limited(qtbot: QtBot) -> None:
    view = _view(qtbot)

    _wheel(view, 200, 200, 100)
    assert view.zoom == MAX_ZOOM
    _wheel(view, 200, 200, -200)
    assert view.zoom == 1
    assert _map_point(view, 0, 0) == pytest.approx((0, 0))


def test_middle_button_moves_the_zoomed_view_up_to_the_border(qtbot: QtBot) -> None:
    view = _view(qtbot)
    _wheel(view, 200, 200, 4)
    start = _map_point(view, 200, 200)
    painted: list[float] = []
    view.brush_point.connect(lambda x, _y: painted.append(x))

    QTest.mousePress(view, Qt.MouseButton.MiddleButton, NO_MODIFIER, QPoint(200, 200))
    QTest.mouseMove(view, QPoint(220, 200))
    assert _map_point(view, 220, 200) == pytest.approx(start)
    QTest.mouseMove(view, QPoint(5000, 200))
    QTest.mouseRelease(view, Qt.MouseButton.MiddleButton, NO_MODIFIER, QPoint(5000, 200))

    assert _map_point(view, 0, 200)[0] == pytest.approx(0)
    assert painted == []


def test_control_and_right_button_also_move_the_view(qtbot: QtBot) -> None:
    view = _view(qtbot)
    _wheel(view, 200, 200, 4)
    start = _map_point(view, 200, 200)
    panned: list[float] = []
    view.pan_dragged.connect(lambda dx, _dy: panned.append(dx))
    control = Qt.KeyboardModifier.ControlModifier

    QTest.mousePress(view, Qt.MouseButton.RightButton, control, QPoint(200, 200))
    QTest.mouseMove(view, QPoint(210, 210))
    QTest.mouseRelease(view, Qt.MouseButton.RightButton, control, QPoint(210, 210))

    assert _map_point(view, 210, 210) == pytest.approx(start)
    assert panned == []


def test_painting_hits_the_right_spot_when_zoomed(qtbot: QtBot) -> None:
    view = _view(qtbot)
    _wheel(view, 100, 100, 5)
    expected = _map_point(view, 300, 120)
    points: list[tuple[float, float]] = []
    view.brush_point.connect(lambda x, y: points.append((x, y)))

    QTest.mouseClick(view, Qt.MouseButton.LeftButton, NO_MODIFIER, QPoint(300, 120))

    assert points[0] == pytest.approx(expected)


def test_no_zoom_while_dragging_and_not_on_the_beamer(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_brush_mode(brush=False)
    QTest.mousePress(view, Qt.MouseButton.LeftButton, NO_MODIFIER, QPoint(50, 50))
    view.zoom_in()
    assert view.zoom == 1
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, NO_MODIFIER, QPoint(90, 90))

    beamer = _view(qtbot, interactive=False)
    _wheel(beamer, 200, 200, 3)
    beamer.zoom_in()
    assert beamer.zoom == 1


def test_new_map_and_menu_reset_the_zoom(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    window.show_map(QPixmap(1000, 1000))
    window.show()
    view = window.map_view

    view.zoom_in()
    view.zoom_in()
    view.zoom_out()
    assert view.zoom == pytest.approx(1.25)
    view.reset_zoom()
    assert view.zoom == 1
    view.zoom_in()
    window.show_map(QPixmap(500, 500))
    assert view.zoom == 1


def _send(
    view: MapView, kind: QEvent.Type, x: float, button: Qt.MouseButton, held: Qt.MouseButton
) -> None:
    position = QPointF(x, 200)
    QApplication.sendEvent(
        view, QMouseEvent(kind, position, view.mapToGlobal(position), button, held, NO_MODIFIER)
    )


def test_lost_mouse_release_does_not_leave_anything_stuck(qtbot: QtBot) -> None:
    view = _view(qtbot)
    view.set_tokens((Token(7, "Ork", 500, 500),), GridSpec(100))
    moved: list[float] = []
    painted: list[float] = []
    view.token_dragged.connect(lambda _i, x, _y: moved.append(x))
    view.brush_point.connect(lambda x, _y: painted.append(x))
    none, left = Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton
    middle = Qt.MouseButton.MiddleButton

    # Figur angefasst, Loslassen kommt nie an.
    _send(view, QEvent.Type.MouseButtonPress, 200, left, left)
    _send(view, QEvent.Type.MouseMove, 300, none, none)
    assert moved == []

    # Ansicht geschoben, Loslassen kommt nie an: Der Pinsel geht trotzdem wieder.
    _send(view, QEvent.Type.MouseButtonPress, 200, middle, middle)
    _send(view, QEvent.Type.MouseButtonPress, 50, left, left)
    assert len(painted) == 1

    # Mitten im Pinselstrich wird nicht gezoomt.
    view.zoom_in()
    assert view.zoom == 1
    _send(view, QEvent.Type.MouseButtonRelease, 50, left, none)
    view.zoom_in()
    assert view.zoom > 1
