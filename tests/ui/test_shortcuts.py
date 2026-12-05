"""Jede Taste hat genau eine Bedeutung: im DM-Fenster und möglichst auch im Baukasten."""

from collections import Counter

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from mapcaster.application.map_builder import MapBuilder
from mapcaster.application.themes import THEMES
from mapcaster.ui.builder_window import BuilderWindow
from mapcaster.ui.dm_window import DmWindow

# Schon länger in beiden Fenstern belegt; die Fenster sind getrennt, Qt verwechselt nichts.
# Baukasten: Pinsel (P), Füllen (F). DM-Fenster: Schaden (P), Sicht der Figuren (F).
KNOWN_IN_BOTH = frozenset({"P", "F"})


def _keys(window: QWidget) -> list[str]:
    return [
        sequence.toString()
        for action in window.findChildren(QAction)
        for sequence in action.shortcuts()
        if not sequence.isEmpty()
    ]


def test_no_key_is_used_twice_in_the_dm_window(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, THEMES[0].theme_id)
    qtbot.addWidget(window)
    doubled = [key for key, count in Counter(_keys(window)).items() if count > 1]
    # M: "Echter Maßstab" und, solange nicht kalibriert, dieselbe Taste mit der
    # Frage nach dem Kalibrieren. Es ist immer nur eine der beiden an.
    assert doubled == ["M"]
    panel = window.grid_panel
    for pixels_per_inch in (None, 96.0):
        panel.set_calibration(pixels_per_inch)
        enabled = [panel.true_scale_action.isEnabled(), panel.locked_scale_action.isEnabled()]
        assert enabled.count(True) == 1


def test_no_new_key_means_something_else_in_the_builder(qtbot: QtBot) -> None:
    dm = DmWindow(THEMES, THEMES[0].theme_id)
    builder = BuilderWindow(MapBuilder())
    qtbot.addWidget(dm)
    qtbot.addWidget(builder)
    both = set(_keys(dm)) & set(_keys(builder))
    # Strg+Z, Strg+S usw. bedeuten in beiden Fenstern dasselbe.
    single = {key for key in both if "+" not in key}
    assert single == KNOWN_IN_BOTH
    assert "I" in _keys(dm)
