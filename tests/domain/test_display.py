"""Unit-Tests für die Auswahl des Beamer-Bildschirms."""

import pytest

from mapcaster.domain.display import Display, NoDisplayError, select_beamer_display

LAPTOP = Display(name="eDP-1", x=0, y=0, width=1920, height=1080, is_primary=True)
BEAMER = Display(name="HDMI-1", x=1920, y=0, width=1280, height=800, is_primary=False)
MONITOR = Display(name="DP-2", x=3200, y=0, width=2560, height=1440, is_primary=False)


def test_without_displays_raises() -> None:
    with pytest.raises(NoDisplayError):
        select_beamer_display([])


def test_single_display_is_used_in_window_mode() -> None:
    placement = select_beamer_display([LAPTOP])

    assert placement.display == LAPTOP
    assert placement.fullscreen is False


def test_second_display_is_used_fullscreen() -> None:
    placement = select_beamer_display([LAPTOP, BEAMER])

    assert placement.display == BEAMER
    assert placement.fullscreen is True


def test_order_of_displays_does_not_matter() -> None:
    placement = select_beamer_display([BEAMER, LAPTOP])

    assert placement.display == BEAMER


def test_first_non_primary_display_wins_with_several_candidates() -> None:
    placement = select_beamer_display([LAPTOP, BEAMER, MONITOR])

    assert placement.display == BEAMER
    assert placement.fullscreen is True


def test_preferred_primary_display_is_respected_with_several_displays() -> None:
    # Bewusste Wahl des Nutzers: auch der Hauptbildschirm geht, dann im Vollbild.
    placement = select_beamer_display([LAPTOP, BEAMER], preferred_name="eDP-1")

    assert placement.display == LAPTOP
    assert placement.fullscreen is True


def test_preferred_display_wins_over_automatic_choice() -> None:
    placement = select_beamer_display([LAPTOP, BEAMER, MONITOR], preferred_name="DP-2")

    assert placement.display == MONITOR
    assert placement.fullscreen is True


def test_unknown_preferred_display_falls_back_to_automatic_choice() -> None:
    placement = select_beamer_display([LAPTOP, BEAMER], preferred_name="gibt-es-nicht")

    assert placement.display == BEAMER


def test_preferred_display_alone_stays_in_window_mode() -> None:
    placement = select_beamer_display([LAPTOP], preferred_name="eDP-1")

    assert placement.display == LAPTOP
    assert placement.fullscreen is False


@pytest.mark.parametrize(("width", "height"), [(0, 800), (1280, 0), (-1, 800)])
def test_display_rejects_invalid_size(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="Ungültige Bildschirmgröße"):
        Display(name="X", x=0, y=0, width=width, height=height, is_primary=False)


def test_profile_key_prefers_the_device_over_the_port() -> None:
    tv = Display("DISPLAY2", 0, 0, 1920, 1080, is_primary=False, device="Acme TV 42")
    moved = Display("DISPLAY3", 900, 0, 1920, 1080, is_primary=True, device="Acme TV 42")
    scaled = Display("DISPLAY2", 0, 0, 1536, 864, is_primary=False, device="Acme TV 42")

    assert tv.profile_key == moved.profile_key
    assert tv.profile_key != scaled.profile_key
    assert BEAMER.profile_key == "HDMI-1 1280x800"
