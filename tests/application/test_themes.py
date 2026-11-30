"""Tests für die Theme-Daten, inklusive Lesbarkeit (Kontrast)."""

import dataclasses

import pytest

from mapcaster.application.themes import (
    DEFAULT_THEME_ID,
    THEMES,
    Theme,
    UnknownThemeError,
    get_theme,
    theme_ids,
)

# WCAG 2.x: mindestens 4,5:1 für normalen Text (Stufe AA).
MIN_TEXT_CONTRAST = 4.5
# Gedämpfter Text und Akzente: mindestens 3:1 (WCAG-Wert für große Schrift / Bedienelemente).
MIN_SECONDARY_CONTRAST = 3.0


def _relative_luminance(hex_color: str) -> float:
    # Formel aus WCAG 2.x, Abschnitt "relative luminance".
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_relative_luminance(a), _relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_contrast_helper_matches_known_values() -> None:
    # Bekannte Werte: Schwarz auf Weiß = 21:1, gleiche Farbe = 1:1.
    assert _contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert _contrast("#777777", "#777777") == pytest.approx(1.0)


def test_theme_ids_are_unique_and_default_exists() -> None:
    ids = [theme.theme_id for theme in THEMES]

    assert len(ids) == len(set(ids))
    assert DEFAULT_THEME_ID in ids
    assert theme_ids() == frozenset(ids)


def test_default_is_the_dark_dnd_theme() -> None:
    assert DEFAULT_THEME_ID == "drachenhort"


def test_there_is_at_least_one_light_and_one_dark_theme() -> None:
    brightness = [_relative_luminance(theme.background) for theme in THEMES]

    assert min(brightness) < 0.05
    assert max(brightness) > 0.5


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.theme_id)
def test_text_is_readable(theme: Theme) -> None:
    assert _contrast(theme.text, theme.background) >= MIN_TEXT_CONTRAST
    assert _contrast(theme.text, theme.surface) >= MIN_TEXT_CONTRAST
    assert _contrast(theme.selection_text, theme.selection) >= MIN_TEXT_CONTRAST


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.theme_id)
def test_secondary_colors_are_visible(theme: Theme) -> None:
    assert _contrast(theme.muted_text, theme.background) >= MIN_SECONDARY_CONTRAST
    assert _contrast(theme.accent, theme.background) >= MIN_SECONDARY_CONTRAST


def test_get_theme_finds_each_theme() -> None:
    for theme in THEMES:
        assert get_theme(theme.theme_id) is theme


def test_get_theme_rejects_unknown_id() -> None:
    with pytest.raises(UnknownThemeError, match="neon"):
        get_theme("neon")


@pytest.mark.parametrize("bad", ["red", "#fff", "#12345g", "123456", "#1234567"])
def test_theme_rejects_invalid_colors(bad: str) -> None:
    with pytest.raises(ValueError, match="keine Farbe"):
        dataclasses.replace(THEMES[0], accent=bad)
