"""Integrationstests: Einstellungen wirklich auf die Platte schreiben und lesen."""

import json
import logging
from pathlib import Path

import pytest

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.settings import AppSettings
from mapcaster.persistence.settings_repository import JsonSettingsRepository, SettingsFileError


@pytest.fixture
def settings_file(tmp_path: Path) -> Path:
    # Unterordner, damit auch das Anlegen fehlender Ordner geprüft wird.
    return tmp_path / "config" / "settings.json"


def test_missing_file_gives_defaults(settings_file: Path) -> None:
    assert JsonSettingsRepository(settings_file).load() == AppSettings()


def test_save_then_load_returns_same_settings(settings_file: Path) -> None:
    repository = JsonSettingsRepository(settings_file)
    original = AppSettings(log_level="DEBUG", beamer_display_name="HDMI-1", theme="pergament")

    repository.save(original)

    assert repository.load() == original
    assert repository.file_path == settings_file


def test_save_creates_missing_parent_directories(tmp_path: Path) -> None:
    deep_file = tmp_path / "a" / "b" / "c" / "settings.json"

    JsonSettingsRepository(deep_file).save(AppSettings())

    assert deep_file.is_file()


def test_save_overwrites_existing_file(settings_file: Path) -> None:
    repository = JsonSettingsRepository(settings_file)
    repository.save(AppSettings(beamer_display_name="HDMI-1"))

    repository.save(AppSettings(log_level="ERROR"))

    assert repository.load() == AppSettings(log_level="ERROR")


def test_explicit_null_means_automatic_display(settings_file: Path) -> None:
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text('{"beamer_display_name": null}', encoding="utf-8")

    assert JsonSettingsRepository(settings_file).load().beamer_display_name is None


def test_unreadable_path_raises_settings_file_error(settings_file: Path) -> None:
    # Ein Ordner an Stelle der Datei: Lesen schlägt mit OSError fehl.
    settings_file.mkdir(parents=True)

    with pytest.raises(SettingsFileError, match="nicht lesbar"):
        JsonSettingsRepository(settings_file).load()


def test_saved_file_is_readable_json(settings_file: Path) -> None:
    JsonSettingsRepository(settings_file).save(AppSettings(beamer_display_name="Büro-Beamer"))

    content = json.loads(settings_file.read_text(encoding="utf-8"))

    assert content == {
        "log_level": "INFO",
        "beamer_display_name": "Büro-Beamer",
        "theme": "drachenhort",
        "check_for_updates": True,
        "beamer_pixels_per_inch": None,
        "display_profiles": {},
        "auto_reveal": False,
        "show_combat": False,
        "units": "metrisch",
        "recent_scenes": [],
        "search_radius": 3,
    }


def test_partial_file_fills_in_defaults(settings_file: Path) -> None:
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text('{"log_level": "WARNING"}', encoding="utf-8")

    settings = JsonSettingsRepository(settings_file).load()

    assert settings == AppSettings(log_level="WARNING")


def test_unknown_keys_are_ignored_with_warning(
    settings_file: Path, caplog: pytest.LogCaptureFixture
) -> None:
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text('{"log_level": "INFO", "farbe": "rot"}', encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        settings = JsonSettingsRepository(settings_file).load()

    assert settings == AppSettings()
    assert "farbe" in caplog.text


@pytest.mark.parametrize(
    "content",
    [
        "{kaputt",  # kein gültiges JSON
        "[1, 2, 3]",  # JSON, aber kein Objekt
        '{"log_level": "LAUT"}',  # ungültiger Wert
        '{"log_level": 5}',  # falscher Typ
        '{"theme": "neon"}',  # unbekanntes Theme
    ],
)
def test_invalid_file_raises_settings_file_error(settings_file: Path, content: str) -> None:
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text(content, encoding="utf-8")

    with pytest.raises(SettingsFileError):
        JsonSettingsRepository(settings_file).load()


def test_back_up_broken_file_renames_and_replaces_old_backup(settings_file: Path) -> None:
    settings_file.parent.mkdir(parents=True)
    old_backup = settings_file.with_name("settings.json.kaputt")
    old_backup.write_text("alt", encoding="utf-8")
    settings_file.write_text("neu kaputt", encoding="utf-8")

    backup = JsonSettingsRepository(settings_file).back_up_broken_file()

    assert backup == old_backup
    assert backup.read_text(encoding="utf-8") == "neu kaputt"
    assert not settings_file.exists()


def test_back_up_without_file_does_nothing(settings_file: Path) -> None:
    assert JsonSettingsRepository(settings_file).back_up_broken_file() is None


def test_file_that_is_not_utf8_is_a_settings_error(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_bytes('{"beamer_display_name": "Küche"}'.encode("cp1252"))

    with pytest.raises(SettingsFileError):
        JsonSettingsRepository(path).load()


def test_display_profiles_survive(settings_file: Path) -> None:
    corners = ((0.0, 0.0), (0.9, 0.05), (1.0, 1.0), (0.0, 1.0))
    settings = AppSettings(display_profiles={"TV 1920x1080": DisplayProfile(41.5, 90, 70, corners)})
    repository = JsonSettingsRepository(settings_file)

    repository.save(settings)

    assert repository.load() == settings


@pytest.mark.parametrize(
    "profiles",
    [
        "x",
        [],
        {"TV": 5},
        {"TV": {"unbekannt": 1}},
        {"TV": {"rotation": 45}},
        {"TV": {"rotation": "90"}},
        {"TV": {"rotation": True}},
        {"TV": {"brightness": 0}},
        {"TV": {"pixels_per_inch": 1}},
        {"TV": {"pixels_per_inch": "40"}},
        {"TV": {"corners": 5}},
        {"TV": {"corners": [[0, 0], [1, 0], [1, 1]]}},
        {"TV": {"corners": [[0, 0], [1, 0], [1, 1], [0]]}},
        {"TV": {"corners": [["0", 0], [1, 0], [1, 1], [0, 1]]}},
        {"TV": {"corners": [[0.6, 0], [1, 0], [1, 1], [0, 1]]}},
    ],
)
def test_invalid_display_profiles_are_rejected(settings_file: Path, profiles: object) -> None:
    settings_file.parent.mkdir(parents=True)
    settings_file.write_text(json.dumps({"display_profiles": profiles}), encoding="utf-8")

    with pytest.raises(SettingsFileError):
        JsonSettingsRepository(settings_file).load()
