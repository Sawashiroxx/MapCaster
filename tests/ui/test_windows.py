"""UI-Smoke-Tests: Fenster lassen sich erzeugen, anzeigen und schließen.

``qtbot`` kommt aus dem Plugin pytest-qt und stellt eine laufende
``QApplication`` bereit.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPalette
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from mapcaster.ui.beamer_window import BACKGROUND_COLOR, BeamerWindow
from mapcaster.ui.dm_window import PLACEHOLDER_TEXT, DmWindow
from mapcaster.ui.qt_displays import current_displays, find_screen


def test_dm_window_shows_placeholder(qtbot: QtBot) -> None:
    window = DmWindow()
    qtbot.addWidget(window)
    window.show()

    label = window.centralWidget()
    assert isinstance(label, QLabel)
    assert label.text() == PLACEHOLDER_TEXT
    assert window.windowTitle().startswith("MapCaster")


def test_dm_window_emits_closed(qtbot: QtBot) -> None:
    window = DmWindow()
    qtbot.addWidget(window)
    window.show()

    with qtbot.waitSignal(window.closed, timeout=1000):
        window.close()


def test_beamer_window_is_black_and_frameless(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)

    assert window.palette().color(QPalette.ColorRole.Window) == BACKGROUND_COLOR
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint


def test_beamer_window_window_mode_on_screen(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)
    screen = QGuiApplication.primaryScreen()

    window.show_on(screen, fullscreen=False)

    assert window.isVisible()
    assert not window.isFullScreen()


def test_beamer_window_fullscreen_on_screen(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)

    window.show_on(QGuiApplication.primaryScreen(), fullscreen=True)

    assert window.isVisible()
    assert window.windowState() & Qt.WindowState.WindowFullScreen


def test_displays_are_translated_and_found_again(qtbot: QtBot) -> None:
    displays = current_displays()

    assert displays, "Qt sollte mindestens einen Bildschirm melden"
    assert sum(d.is_primary for d in displays) == 1
    assert find_screen(displays[0]) is not None
