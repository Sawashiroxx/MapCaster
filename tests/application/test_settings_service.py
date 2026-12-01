"""Tests für das Ändern und Speichern der Einstellungen im Betrieb."""

import logging

import pytest

from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.themes import UnknownThemeError, get_theme


class FakeStore:
    """Merkt sich, was gespeichert werden sollte. Kann einen Schreibfehler simulieren."""

    def __init__(self, *, fail: bool = False) -> None:
        self.saved: list[AppSettings] = []
        self._fail = fail

    def save(self, settings: AppSettings) -> None:
        if self._fail:
            msg = "Platte voll"
            raise OSError(msg)
        self.saved.append(settings)


def test_current_theme_matches_settings() -> None:
    service = SettingsService(AppSettings(theme="pergament"), FakeStore())

    assert service.current_theme is get_theme("pergament")


def test_change_theme_updates_and_saves() -> None:
    store = FakeStore()
    original = AppSettings(log_level="DEBUG", beamer_display_name="HDMI-1")
    service = SettingsService(original, store)

    theme = service.change_theme("mitternacht")

    assert theme is get_theme("mitternacht")
    assert service.current.theme == "mitternacht"
    # Andere Einstellungen bleiben unverändert.
    assert service.current.log_level == "DEBUG"
    assert service.current.beamer_display_name == "HDMI-1"
    assert store.saved == [service.current]


def test_unknown_theme_changes_nothing() -> None:
    store = FakeStore()
    service = SettingsService(AppSettings(), store)

    with pytest.raises(UnknownThemeError):
        service.change_theme("neon")

    assert service.current == AppSettings()
    assert store.saved == []


def test_save_error_is_logged_and_theme_still_applies(caplog: pytest.LogCaptureFixture) -> None:
    service = SettingsService(AppSettings(), FakeStore(fail=True))

    with caplog.at_level(logging.ERROR):
        theme = service.change_theme("pergament")

    assert theme.theme_id == "pergament"
    assert service.current.theme == "pergament"
    assert "nicht gespeichert" in caplog.text
    assert caplog.records[0].exc_info is not None


def test_set_check_for_updates_saves_and_keeps_rest() -> None:
    store = FakeStore()
    service = SettingsService(AppSettings(theme="pergament"), store)

    service.set_check_for_updates(False)

    assert service.current.check_for_updates is False
    assert service.current.theme == "pergament"
    assert store.saved == [service.current]


def test_set_beamer_pixels_per_inch_saves() -> None:
    store = FakeStore()
    service = SettingsService(AppSettings(theme="pergament"), store)

    service.set_beamer_pixels_per_inch(41.5)

    assert service.current.beamer_pixels_per_inch == 41.5
    assert service.current.theme == "pergament"
    assert store.saved == [service.current]


def test_invalid_pixels_per_inch_changes_nothing() -> None:
    store = FakeStore()
    service = SettingsService(AppSettings(), store)

    with pytest.raises(ValueError, match="unplausibel"):
        service.set_beamer_pixels_per_inch(0.1)

    assert service.current.beamer_pixels_per_inch is None
    assert store.saved == []


def test_beamer_display_is_saved_and_can_be_automatic_again() -> None:
    store = FakeStore()
    service = SettingsService(AppSettings(), store)

    service.set_beamer_display_name("HDMI-1")
    assert service.current.beamer_display_name == "HDMI-1"
    service.set_beamer_display_name(None)

    assert service.current.beamer_display_name is None
    assert [s.beamer_display_name for s in store.saved] == ["HDMI-1", None]
