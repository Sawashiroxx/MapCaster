"""Tests für den Startpunkt."""

import logging
from pathlib import Path

import pytest

from mapcaster.app import load_settings
from mapcaster.application.settings import AppSettings
from mapcaster.persistence.settings_repository import JsonSettingsRepository


def test_broken_settings_fall_back_to_defaults_and_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    settings_file = tmp_path / "settings.json"
    settings_file.write_text("{kaputt", encoding="utf-8")

    with caplog.at_level(logging.ERROR):
        settings = load_settings(JsonSettingsRepository(settings_file))

    assert settings == AppSettings()
    assert "Standardwerte" in caplog.text
