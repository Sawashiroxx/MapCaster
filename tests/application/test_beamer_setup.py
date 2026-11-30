"""Tests für den Anwendungsfall "Beamer-Bildschirm festlegen"."""

import logging

import pytest

from mapcaster.application.beamer_setup import plan_beamer_placement
from mapcaster.application.settings import AppSettings
from mapcaster.domain.display import Display

LAPTOP = Display(name="eDP-1", x=0, y=0, width=1920, height=1080, is_primary=True)
BEAMER = Display(name="HDMI-1", x=1920, y=0, width=1280, height=800, is_primary=False)


def test_uses_configured_display() -> None:
    settings = AppSettings(beamer_display_name="HDMI-1")

    placement = plan_beamer_placement(settings, [LAPTOP, BEAMER])

    assert placement.display == BEAMER


def test_logs_all_display_names(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        plan_beamer_placement(AppSettings(), [LAPTOP, BEAMER])

    assert "'eDP-1', 'HDMI-1'" in caplog.text


def test_warns_when_configured_display_is_missing(caplog: pytest.LogCaptureFixture) -> None:
    settings = AppSettings(beamer_display_name="HDMI-2")

    with caplog.at_level(logging.WARNING):
        placement = plan_beamer_placement(settings, [LAPTOP, BEAMER])

    assert placement.display == BEAMER
    assert "HDMI-2" in caplog.text


def test_logs_window_mode_with_single_display(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        placement = plan_beamer_placement(AppSettings(), [LAPTOP])

    assert placement.fullscreen is False
    assert "Fenstermodus" in caplog.text
