"""UI-Smoke-Tests: Fenster lassen sich erzeugen, anzeigen, bedienen und schließen.

``qtbot`` kommt aus dem Plugin pytest-qt und stellt eine laufende
``QApplication`` bereit.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import QLabel, QMenu, QStackedWidget
from pytestqt.qtbot import QtBot

from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.display import Display
from mapcaster.ui.app_icon import load_app_icon
from mapcaster.ui.beamer_window import BACKGROUND_COLOR, BeamerWindow
from mapcaster.ui.dm_window import PLACEHOLDER_TEXT, DmWindow
from mapcaster.ui.qt_displays import current_displays, find_screen


def _dm_window() -> DmWindow:
    return DmWindow(THEMES, DEFAULT_THEME_ID)


def _quit_action(window: DmWindow) -> QAction:
    menus = window.menuBar().findChildren(QMenu)
    file_menus = [m for m in menus if m.title() == "&Datei"]
    assert len(file_menus) == 1, "Menü 'Datei' fehlt"
    actions = [a for a in file_menus[0].actions() if a.text() == "B&eenden"]
    assert len(actions) == 1, "Eintrag 'Beenden' fehlt"
    return actions[0]


def test_dm_window_shows_placeholder(qtbot: QtBot) -> None:
    window = _dm_window()
    qtbot.addWidget(window)
    window.show()

    pages = window.findChild(QStackedWidget)
    assert isinstance(pages, QStackedWidget)
    label = pages.currentWidget()
    assert isinstance(label, QLabel)
    assert label.text() == PLACEHOLDER_TEXT
    assert window.windowTitle().startswith("MapCaster")


def test_quit_action_has_ctrl_q_and_closes_window(qtbot: QtBot) -> None:
    window = _dm_window()
    qtbot.addWidget(window)
    window.show()
    action = _quit_action(window)

    assert action.shortcut() == QKeySequence("Ctrl+Q")
    with qtbot.waitSignal(window.closed, timeout=1000):
        action.trigger()
    assert not window.isVisible()


def test_beamer_window_is_black_frameless_and_hides_cursor(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)

    window.resize(40, 30)
    # Wirklich gemalte Pixel prüfen, nicht nur eine Einstellung.
    image = window.grab().toImage()
    assert image.pixelColor(20, 15) == BACKGROUND_COLOR
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert window.cursor().shape() == Qt.CursorShape.BlankCursor


def test_beamer_window_window_mode_uses_half_screen(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)
    screen = QGuiApplication.primaryScreen()
    window.move(300, 200)  # absichtlich woanders, show_on muss es zurückholen

    window.show_on(screen, fullscreen=False)

    assert window.isVisible()
    assert not window.isFullScreen()
    assert window.screen() is screen
    assert window.size() == screen.availableGeometry().size() / 2
    assert window.pos() == screen.geometry().topLeft()


def test_beamer_window_fullscreen_on_given_screen(qtbot: QtBot) -> None:
    window = BeamerWindow()
    qtbot.addWidget(window)
    screen = QGuiApplication.primaryScreen()

    window.show_on(screen, fullscreen=True)

    assert window.isVisible()
    assert window.windowState() & Qt.WindowState.WindowFullScreen
    assert window.screen() is screen


def test_displays_match_qt_screens(qtbot: QtBot) -> None:
    displays = current_displays()
    screens = QGuiApplication.screens()

    assert [d.name for d in displays] == [s.name() for s in screens]
    assert sum(d.is_primary for d in displays) == 1
    primary = next(d for d in displays if d.is_primary)
    assert find_screen(primary) is QGuiApplication.primaryScreen()
    geometry = QGuiApplication.primaryScreen().geometry()
    assert (primary.width, primary.height) == (geometry.width(), geometry.height())


def test_find_screen_returns_none_for_unknown_display(qtbot: QtBot) -> None:
    missing = Display(name="abgesteckt", x=0, y=0, width=10, height=10, is_primary=False)

    assert find_screen(missing) is None


def test_app_icon_is_loaded_with_expected_size(qtbot: QtBot) -> None:
    icon = load_app_icon()

    assert not icon.isNull()
    assert 256 in [size.width() for size in icon.availableSizes()]
