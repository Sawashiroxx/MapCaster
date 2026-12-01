"""Tests für die Beamer-Verwaltung."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster import screen_setup
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.domain.display import Display
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.screen_setup import ScreenController
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow

LAPTOP = Display("Laptop", 0, 0, 1536, 864, is_primary=True)
BEAMER = Display("HDMI & Co", 1536, 0, 1920, 1080, is_primary=False)


class Desk:
    """DM-Fenster, Beamer-Fenster und vorgetäuschte Bildschirme."""

    def __init__(
        self, qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.displays: list[Display] = [LAPTOP]
        self.shown: list[tuple[str, bool]] = []
        self.dm = DmWindow(THEMES, DEFAULT_THEME_ID)
        beamer = BeamerWindow()
        qtbot.addWidget(self.dm)
        qtbot.addWidget(beamer)
        self.service = SettingsService(AppSettings(), JsonSettingsRepository(tmp_path / "s.json"))
        self._wanted = ""

        def find(display: Display) -> QScreen:
            self._wanted = display.name
            return QGuiApplication.primaryScreen()

        def show_on(_screen: QScreen, *, fullscreen: bool) -> None:
            self.shown.append((self._wanted, fullscreen))

        monkeypatch.setattr(screen_setup, "current_displays", lambda: list(self.displays))
        monkeypatch.setattr(screen_setup, "find_screen", find)
        monkeypatch.setattr(beamer, "show_on", show_on)
        self.controller = ScreenController(qapp, self.dm, beamer, self.service)

    def menu(self) -> list[tuple[str, bool]]:
        return [(a.text(), a.isChecked()) for a in self.dm.display_menu.actions()]

    def choose(self, name: str) -> None:
        next(a for a in self.dm.display_menu.actions() if a.data() == name).trigger()


@pytest.fixture
def desk(qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Desk:
    return Desk(qtbot, qapp, tmp_path, monkeypatch)


def test_plugging_and_unplugging_moves_the_beamer(desk: Desk) -> None:
    desk.controller.place()
    assert desk.shown == [("Laptop", False)]

    desk.displays = [LAPTOP, BEAMER]
    desk.controller.on_screens_changed()
    assert desk.shown[-1] == ("HDMI & Co", True)

    desk.displays = [LAPTOP]
    desk.controller.on_screens_changed()
    assert desk.shown[-1] == ("Laptop", False)


def test_unchanged_placement_leaves_the_window_alone(desk: Desk) -> None:
    desk.controller.place()

    desk.controller.on_screens_changed()

    assert len(desk.shown) == 1


def test_menu_shows_the_window_again(desk: Desk) -> None:
    desk.controller.place()

    desk.dm.beamer_show_requested.emit()

    assert desk.shown == [("Laptop", False)] * 2


def test_choosing_a_screen_is_saved_and_shown_in_the_menu(desk: Desk) -> None:
    desk.displays = [LAPTOP, BEAMER]
    desk.controller.place()
    assert desk.menu() == [
        ("Automatisch", True),
        ("Laptop (1536 x 864), Hauptbildschirm", False),
        ("HDMI && Co (1920 x 1080)", False),
    ]

    desk.choose("HDMI & Co")
    assert desk.service.current.beamer_display_name == "HDMI & Co"
    assert desk.menu()[2] == ("HDMI && Co (1920 x 1080)", True)

    desk.displays = [LAPTOP]
    desk.controller.on_screens_changed()
    assert desk.menu()[-1] == ("HDMI && Co (nicht angeschlossen)", True)

    desk.choose("")
    assert desk.service.current.beamer_display_name is None


@pytest.mark.parametrize("answer", [True, False])
def test_covering_the_dm_window_needs_confirmation(
    desk: Desk, monkeypatch: pytest.MonkeyPatch, answer: bool
) -> None:
    here = Display("DM", 0, 0, 800, 600, is_primary=True)
    monkeypatch.setattr(desk.dm, "screen", lambda: SimpleNamespace(name=lambda: here.name))
    desk.displays = [here, BEAMER]
    monkeypatch.setattr(desk.dm, "ask_yes_no", lambda *_a: answer)
    desk.controller.place()

    desk.choose(here.name)

    assert (desk.service.current.beamer_display_name == here.name) is answer
    assert desk.menu()[0] == ("Automatisch", not answer)


def test_screens_without_a_name_cannot_be_chosen(desk: Desk) -> None:
    desk.displays = [Display("", 0, 0, 800, 600, is_primary=True)]

    desk.controller.place()

    assert desk.menu() == [("Automatisch", True)]


def test_no_screen_for_a_moment_is_no_crash(desk: Desk) -> None:
    desk.controller.place()
    desk.displays = []

    desk.controller.on_screens_changed()

    assert len(desk.shown) == 1


def test_screen_signals_are_handled_once_after_a_delay(
    qtbot: QtBot, qapp: QApplication, desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(screen_setup, "SCREEN_CHANGE_DELAY_MS", 0)
    desk.controller.place()
    desk.displays = [LAPTOP, BEAMER]

    screen = QGuiApplication.primaryScreen()
    qapp.screenAdded.emit(screen)
    qapp.primaryScreenChanged.emit(screen)

    qtbot.waitUntil(lambda: len(desk.shown) == 2, timeout=3000)
    qtbot.wait(50)
    assert len(desk.shown) == 2
