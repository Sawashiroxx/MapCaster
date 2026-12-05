"""Handout: ein Bild groß am Tisch, mit Drehung und Rand wie die Karte."""

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.table_setup import TableController
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow

RED = QColor("#c0392b")


@pytest.fixture
def desk(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> tuple[DmWindow, BeamerWindow]:
    del qapp
    dm = DmWindow(THEMES, DEFAULT_THEME_ID)
    beamer = BeamerWindow()
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    beamer.resize(800, 500)
    service = SettingsService(AppSettings(), JsonSettingsRepository(tmp_path / "s.json"))
    TableController(dm, beamer, TableView(), service)
    white = QPixmap(1000, 600)
    white.fill(QColor("white"))
    dm.show_map(white)
    beamer.show_map(white)
    return dm, beamer


def _letter(tmp_path: Path) -> str:
    image = QImage(400, 600, QImage.Format.Format_RGB32)
    image.fill(RED)
    path = tmp_path / "brief.png"
    assert image.save(str(path))
    return str(path)


def test_handout_shows_turned_with_margins_and_goes_away(
    desk: tuple[DmWindow, BeamerWindow], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer = desk
    beamer.map_view.set_rotation(90)
    beamer.map_view.set_margins(0, 0, 0, 40)
    monkeypatch.setattr(dm, "ask_handout_file", lambda: _letter(tmp_path))
    action = dm.table_panel.handout_action
    action.trigger()
    assert beamer.is_showing_handout
    image = beamer.grab().toImage()
    assert image.pixelColor(400, 250) == RED  # Mitte: der Brief
    assert image.pixelColor(10, 250) == QColor("black")  # links 40 px Rand
    assert beamer.handout_view.margins == (0, 0, 0, 40)

    dm.table_panel.blackout_action.trigger()  # Schwarz geht vor
    assert beamer.grab().toImage().pixelColor(400, 250) == QColor("black")
    dm.table_panel.blackout_action.trigger()
    assert beamer.is_showing_handout

    action.trigger()  # nochmal: weg
    assert not beamer.is_showing_handout
    assert beamer.grab().toImage().pixelColor(400, 250) == QColor("white")


def test_cancel_or_broken_file_leaves_the_map(
    desk: tuple[DmWindow, BeamerWindow], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer = desk
    action = dm.table_panel.handout_action
    monkeypatch.setattr(dm, "ask_handout_file", lambda: None)
    action.trigger()
    assert not action.isChecked()
    assert not beamer.is_showing_handout

    broken = tmp_path / "kaputt.png"
    broken.write_text("kein Bild", encoding="utf-8")
    errors: list[str] = []
    monkeypatch.setattr(dm, "ask_handout_file", lambda: str(broken))
    monkeypatch.setattr(dm, "show_error", errors.append)
    action.trigger()
    assert errors
    assert not action.isChecked()
    assert not beamer.is_showing_handout


def test_handout_follows_margins_brightness_and_frame_while_shown(
    desk: tuple[DmWindow, BeamerWindow], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dm, beamer = desk
    monkeypatch.setattr(dm, "ask_handout_file", lambda: _letter(tmp_path))
    dm.table_panel.handout_action.trigger()
    assert beamer.grab().toImage().pixelColor(400, 60) == RED

    # Erst jetzt den Rand und die Helligkeit ändern: Das Handout zieht mit.
    beamer.map_view.set_margins(120, 0, 0, 0)
    assert beamer.grab().toImage().pixelColor(400, 60) == QColor("black")
    beamer.map_view.set_brightness(50)
    dimmed = beamer.grab().toImage().pixelColor(400, 250)
    assert dimmed.red() < RED.red() - 50
    beamer.map_view.show_margin_frame(True)  # Rand einstellen: Rahmen auch übers Handout
    assert beamer.grab().toImage().pixelColor(400, 121) == QColor("white")
    beamer.map_view.set_rotation(180)
    assert beamer.handout_view._rotation == 180
