"""Tests für den Startpunkt: Einstellungen laden und Fenster zusammenstecken."""

import logging
from pathlib import Path

import pytest
from PySide6.QtGui import QAction, QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

import mapcaster.app
import mapcaster.app as app_module
from mapcaster.app import load_settings, release_feed, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import get_theme
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.version import Version
from mapcaster.infrastructure.github_releases import GitHubReleaseFeed
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.qt_images import QtImageSizeReader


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


def test_broken_settings_are_backed_up_and_not_overwritten(tmp_path: Path) -> None:
    settings_file = tmp_path / "settings.json"
    original = '{"theme": "pergament", "beamer_pixels_per_inch": 1}'  # 1 ist unplausibel
    settings_file.write_text(original, encoding="utf-8")
    repository = JsonSettingsRepository(settings_file)

    assert load_settings(repository) == AppSettings()
    repository.save(AppSettings())  # z. B. weil der DM das Theme wechselt

    backup = tmp_path / "settings.json.kaputt"
    assert backup.read_text(encoding="utf-8") == original


def test_failed_backup_is_logged_and_start_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    settings_file = tmp_path / "settings.json"
    settings_file.write_text("{kaputt", encoding="utf-8")
    repository = JsonSettingsRepository(settings_file)

    def refuse() -> None:
        raise PermissionError("gesperrt")

    monkeypatch.setattr(repository, "back_up_broken_file", refuse)

    with caplog.at_level(logging.ERROR):
        assert load_settings(repository) == AppSettings()

    assert "nicht gesichert" in caplog.text


class _UpToDateFeed:
    """Liefert immer die laufende Version: kein Update, kein Netzwerk."""

    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(
            version=Version.parse("0.0.1"),
            page_url="https://example.invalid",
            notes="",
            download_url="https://example.invalid/x.zip",
            download_size=1,
            sha256="0" * 64,
        )


def _feed() -> _UpToDateFeed:
    return _UpToDateFeed()


def _session() -> MapSession:
    return MapSession(QtImageSizeReader())


def _service(tmp_path: Path) -> SettingsService:
    return SettingsService(AppSettings(), JsonSettingsRepository(tmp_path / "settings.json"))


def test_start_ui_shows_both_windows(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    dm_window, beamer_window = start_ui(qapp, _service(tmp_path), _session(), _feed())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    assert dm_window.isVisible()
    assert beamer_window.isVisible()


def test_closing_dm_window_closes_beamer_and_quits(
    qtbot: QtBot, qapp: QApplication, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    quit_calls: list[bool] = []
    # quit() würde die Test-Anwendung beenden, deshalb nur mitschreiben.
    monkeypatch.setattr(qapp, "quit", lambda: quit_calls.append(True))
    dm_window, beamer_window = start_ui(qapp, _service(tmp_path), _session(), _feed())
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
    tmp_path: Path,
) -> None:
    # Bildschirm wird genau beim Start abgesteckt.
    monkeypatch.setattr(mapcaster.app, "find_screen", lambda _display: None)

    with caplog.at_level(logging.ERROR):
        dm_window, beamer_window = start_ui(qapp, _service(tmp_path), _session(), _feed())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    assert dm_window.isVisible()
    assert not beamer_window.isVisible()
    assert "verschwunden" in caplog.text


def test_start_ui_applies_saved_theme(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    service = SettingsService(
        AppSettings(theme="pergament"), JsonSettingsRepository(tmp_path / "settings.json")
    )

    dm_window, beamer_window = start_ui(qapp, service, _session(), _feed())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    assert get_theme("pergament").background in qapp.styleSheet()


def test_choosing_theme_in_menu_applies_and_saves_it(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    repository = JsonSettingsRepository(tmp_path / "settings.json")
    dm_window, beamer_window = start_ui(
        qapp, SettingsService(AppSettings(), repository), _session(), _feed()
    )
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    action = next(a for a in dm_window.findChildren(QAction) if a.data() == "mitternacht")

    action.trigger()

    assert get_theme("mitternacht").background in qapp.styleSheet()
    assert repository.load().theme == "mitternacht"


def _png(path: Path, width: int, height: int) -> Path:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#3c8f4a"))
    assert image.save(str(path))
    return path


def test_chosen_map_appears_on_both_windows(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    session = _session()
    dm_window, beamer_window = start_ui(qapp, _service(tmp_path), session, _feed())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    map_file = _png(tmp_path / "gruft.png", 300, 200)

    dm_window.map_file_chosen.emit(str(map_file))

    assert session.current_map is not None
    assert (session.current_map.width, session.current_map.height) == (300, 200)
    assert dm_window.map_view.has_map
    assert beamer_window.map_view.has_map


def test_broken_map_shows_error_and_keeps_windows_unchanged(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session = _session()
    dm_window, beamer_window = start_ui(qapp, _service(tmp_path), session, _feed())
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    errors: list[str] = []
    monkeypatch.setattr(dm_window, "show_error", errors.append)
    broken = tmp_path / "kaputt.png"
    broken.write_text("kein Bild", encoding="utf-8")

    dm_window.map_file_chosen.emit(str(broken))

    assert len(errors) == 1
    assert "kaputt.png" in errors[0]
    assert session.current_map is None
    assert not dm_window.map_view.has_map
    assert not beamer_window.map_view.has_map


def test_auto_update_switch_in_menu_is_saved(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    repository = JsonSettingsRepository(tmp_path / "settings.json")
    dm_window, beamer_window = start_ui(
        qapp, SettingsService(AppSettings(), repository), _session(), _feed()
    )
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)
    switch = next(
        a for a in dm_window.findChildren(QAction) if a.text() == "Beim &Start nach Updates suchen"
    )
    assert switch.isChecked()

    switch.trigger()

    assert repository.load().check_for_updates is False


def test_store_version_has_no_own_updater(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        dm_window, beamer_window = start_ui(qapp, _service(tmp_path), _session(), None)
    qtbot.addWidget(dm_window)
    qtbot.addWidget(beamer_window)

    actions = {a.text(): a for a in dm_window.findChildren(QAction)}
    store_entry = actions["Updates kommen über den Microsoft Store"]
    assert not store_entry.isEnabled()
    assert not actions["Beim &Start nach Updates suchen"].isEnabled()
    assert "Nach &Updates suchen …" not in actions
    assert "Microsoft Store" in caplog.text


def test_release_feed_depends_on_store_package(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_module, "is_packaged", lambda: True)
    assert release_feed() is None

    monkeypatch.setattr(app_module, "is_packaged", lambda: False)
    assert isinstance(release_feed(), GitHubReleaseFeed)
