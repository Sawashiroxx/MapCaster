"""Tests für den Startpunkt: Einstellungen laden und Fenster zusammenstecken."""

import logging
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

import mapcaster.app
from mapcaster.app import load_settings, start_ui
from mapcaster.application.settings import AppSettings
from mapcaster.persistence.settings_repository import JsonSettingsRepository


def test_valid_settings_are_loaded(tmp_path: Path) -> None:
    repository = JsonSettingsRepository(tmp_path / "settings.json")
    repository.save(AppSettings(log_level="DEBUG"))

    assert load_settings(repository) == AppSettings(log_level="DEBUG")


def test_broken_settings_fall_back_to_defaults_and_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    settings_file = tmp_path / "settings.json"
    settings_file.write_text("{kaputt", encoding="utf-8")

    with caplog.at_level(logging.ERROR):
        settings = load_settings(JsonSettingsRepository(settings_file))

    assert settings == AppSettings()
    assert "Standardwerte" in caplog.text
    # Die Ursache muss mitgeloggt werden (kein verschluckter Fehler).
    assert caplog.records[0].exc_info is not None


def test_start_ui_shows_both_windows(qtbot: QtBot, qapp: QApplication) -> None:
    dm_window, beamer_window = start_ui(qapp, AppSettings())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    assert dm_window.isVisible()
    assert beamer_window.isVisible()


def test_closing_dm_window_closes_beamer_and_quits(
    qtbot: QtBot, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    quit_calls: list[bool] = []
    # quit() würde die Test-Anwendung beenden, deshalb nur mitschreiben.
    monkeypatch.setattr(qapp, "quit", lambda: quit_calls.append(True))
    dm_window, beamer_window = start_ui(qapp, AppSettings())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    dm_window.close()

    assert not beamer_window.isVisible()
    assert quit_calls == [True]


def test_missing_screen_is_logged_and_beamer_stays_hidden(
    qtbot: QtBot,
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Bildschirm wird genau beim Start abgesteckt.
    monkeypatch.setattr(mapcaster.app, "find_screen", lambda _display: None)

    with caplog.at_level(logging.ERROR):
        dm_window, beamer_window = start_ui(qapp, AppSettings())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    assert dm_window.isVisible()
    assert not beamer_window.isVisible()
    assert "verschwunden" in caplog.text
