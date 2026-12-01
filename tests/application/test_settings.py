"""Unit-Tests für die Prüfung der Einstellungen."""

from typing import Any

import pytest

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.settings import AppSettings


def test_defaults() -> None:
    settings = AppSettings()

    assert settings.log_level == "INFO"
    assert settings.beamer_display_name is None
    assert settings.theme == "drachenhort"
    assert settings.check_for_updates is True
    assert settings.beamer_pixels_per_inch is None


@pytest.mark.parametrize("level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
def test_all_standard_log_levels_are_accepted(level: str) -> None:
    assert AppSettings(log_level=level).log_level == level


def test_log_level_is_case_sensitive() -> None:
    # logging erwartet Großbuchstaben; "info" soll nicht stillschweigend durchgehen.
    with pytest.raises(ValueError, match="Ungültige Log-Stufe"):
        AppSettings(log_level="info")


def test_settings_are_immutable() -> None:
    settings = AppSettings()

    with pytest.raises(AttributeError):
        settings.log_level = "DEBUG"  # type: ignore[misc]


def test_valid_values_are_accepted() -> None:
    settings = AppSettings(log_level="DEBUG", beamer_display_name="HDMI-1")

    assert settings.log_level == "DEBUG"
    assert settings.beamer_display_name == "HDMI-1"


def test_unknown_log_level_is_rejected() -> None:
    with pytest.raises(ValueError, match="Ungültige Log-Stufe"):
        AppSettings(log_level="LAUT")


@pytest.mark.parametrize("name", ["", "   "])
def test_blank_display_name_is_rejected(name: str) -> None:
    with pytest.raises(ValueError, match="darf nicht leer sein"):
        AppSettings(beamer_display_name=name)


@pytest.mark.parametrize(
    "values",
    [
        {"log_level": 10},
        {"beamer_display_name": 1},
        {"theme": None},
        {"check_for_updates": "ja"},
        {"beamer_pixels_per_inch": "40"},
        {"beamer_pixels_per_inch": True},
    ],
)
def test_wrong_types_are_rejected(values: dict[str, Any]) -> None:
    with pytest.raises(TypeError):
        AppSettings(**values)


def test_unknown_theme_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unbekanntes Theme"):
        AppSettings(theme="neon")


@pytest.mark.parametrize("theme_id", ["drachenhort", "drachenblut", "mitternacht", "pergament"])
def test_all_themes_are_accepted(theme_id: str) -> None:
    assert AppSettings(theme=theme_id).theme == theme_id


@pytest.mark.parametrize("value", [40, 37.5])
def test_pixels_per_inch_accepts_numbers(value: float) -> None:
    assert AppSettings(beamer_pixels_per_inch=value).beamer_pixels_per_inch == value


@pytest.mark.parametrize("value", [0, -3.0, 4.9, 5000])
def test_pixels_per_inch_rejects_implausible(value: float) -> None:
    with pytest.raises(ValueError, match="unplausibel"):
        AppSettings(beamer_pixels_per_inch=value)


@pytest.mark.parametrize("profiles", [5, {"TV": 5}, {5: DisplayProfile()}])
def test_display_profiles_must_map_devices_to_profiles(profiles: Any) -> None:
    with pytest.raises(TypeError, match="display_profiles"):
        AppSettings(display_profiles=profiles)


def test_auto_reveal_must_be_bool() -> None:
    with pytest.raises(TypeError, match="auto_reveal"):
        AppSettings(auto_reveal="ja")  # type: ignore[arg-type]


@pytest.mark.parametrize("scenes", ["a.mcscene", 5, [5]])
def test_recent_scenes_must_be_a_list_of_texts(scenes: Any) -> None:
    with pytest.raises(TypeError, match="recent_scenes"):
        AppSettings(recent_scenes=scenes)
