"""Tests: Themes werden auf Qt angewendet, das Beamer-Bild bleibt schwarz."""

from collections.abc import Iterator

import pytest
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES, Theme, get_theme
from mapcaster.ui.beamer_window import BACKGROUND_COLOR, BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.theming import BASE_STYLE, apply_theme, build_stylesheet, init_style


@pytest.fixture(autouse=True)
def reset_stylesheet(qapp: QApplication) -> Iterator[None]:
    # Das Stylesheet gilt anwendungsweit; nach jedem Test zurücksetzen.
    yield
    qapp.setStyleSheet("")


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.theme_id)
def test_stylesheet_uses_all_theme_colors(theme: Theme) -> None:
    sheet = build_stylesheet(theme)

    for color in (
        theme.background,
        theme.surface,
        theme.text,
        theme.muted_text,
        theme.accent,
        theme.selection,
        theme.selection_text,
    ):
        assert color in sheet


def test_init_style_sets_fusion(qapp: QApplication) -> None:
    init_style(qapp)

    assert qapp.style().name().lower() == BASE_STYLE.lower()


def test_apply_theme_sets_stylesheet_and_can_switch(qapp: QApplication) -> None:
    apply_theme(qapp, get_theme("mitternacht"))
    apply_theme(qapp, get_theme("pergament"))

    assert qapp.styleSheet() == build_stylesheet(get_theme("pergament"))


def test_dm_window_paints_theme_background(qtbot: QtBot, qapp: QApplication) -> None:
    theme = get_theme("pergament")
    apply_theme(qapp, theme)
    window = DmWindow(THEMES, theme.theme_id)
    qtbot.addWidget(window)
    window.resize(800, 500)

    image = window.grab().toImage()

    # Kartenbereich rechts der Seitenleiste (unter dem Hinweistext) hat die Theme-Farbe.
    assert image.pixelColor(700, 450) == QColor(theme.background)


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.theme_id)
def test_beamer_stays_black_with_every_theme(
    qtbot: QtBot, qapp: QApplication, theme: Theme
) -> None:
    apply_theme(qapp, theme)
    window = BeamerWindow()
    qtbot.addWidget(window)
    window.resize(40, 30)

    assert window.grab().toImage().pixelColor(20, 15) == BACKGROUND_COLOR


def test_theme_menu_lists_all_themes_and_checks_current(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, "mitternacht")
    qtbot.addWidget(window)

    actions = _theme_actions(window)

    assert [a.data() for a in actions] == [t.theme_id for t in THEMES]
    assert [a.text() for a in actions] == [t.display_name for t in THEMES]
    assert [a.data() for a in actions if a.isChecked()] == ["mitternacht"]


def test_choosing_theme_emits_signal_and_moves_check(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)
    target = next(a for a in _theme_actions(window) if a.data() == "pergament")

    with qtbot.waitSignal(window.theme_selected, timeout=1000) as blocker:
        target.trigger()

    assert blocker.args == ["pergament"]
    assert [a.data() for a in _theme_actions(window) if a.isChecked()] == ["pergament"]


def test_set_current_theme_does_not_emit(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)

    with qtbot.assertNotEmitted(window.theme_selected):
        window.set_current_theme("pergament")

    assert [a.data() for a in _theme_actions(window) if a.isChecked()] == ["pergament"]


def _theme_actions(window: DmWindow) -> list[QAction]:
    # Nur die Theme-Einträge (es gibt weitere Gruppen, z. B. die Nebel-Werkzeuge).
    ids = {theme.theme_id for theme in THEMES}
    return [a for a in window.findChildren(QAction) if a.data() in ids]


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.theme_id)
def test_spin_boxes_use_theme_colors(qtbot: QtBot, qapp: QApplication, theme: Theme) -> None:
    apply_theme(qapp, theme)
    window = DmWindow(THEMES, theme.theme_id)
    qtbot.addWidget(window)
    # Im echten, angezeigten Fenster prüfen: Die Leiste bestimmt die Größe.
    with qtbot.waitExposed(window):
        window.show()
    box = window.grid_panel.cell_size

    # Das Textfeld muss fast die ganze Breite haben, sonst ist die Zahl unsichtbar.
    assert box.lineEdit().width() > box.width() * 0.8
    image = box.grab().toImage()
    pixels = [image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())]

    # Hintergrund in Theme-Farbe (nicht das helle Standardweiß) ...
    background = QColor(theme.background)
    assert sum(1 for p in pixels if p == background) > len(pixels) / 2
    # ... und die Zahl ist in Textfarbe gezeichnet. Schrift wird geglättet,
    # deshalb genügt ein Pixel nahe an der Textfarbe.
    text = QColor(theme.text)
    assert min(_distance(p, text) for p in pixels) <= TEXT_TOLERANCE


TEXT_TOLERANCE = 12


def _distance(a: QColor, b: QColor) -> int:
    return abs(a.red() - b.red()) + abs(a.green() - b.green()) + abs(a.blue() - b.blue())


@pytest.mark.parametrize("theme", THEMES, ids=lambda t: t.theme_id)
def test_sidebar_cards_use_surface_color(qtbot: QtBot, qapp: QApplication, theme: Theme) -> None:
    apply_theme(qapp, theme)
    window = DmWindow(THEMES, theme.theme_id)
    qtbot.addWidget(window)
    with qtbot.waitExposed(window):
        window.show()

    for card in (window.fog_panel, window.grid_panel):
        image = card.grab().toImage()
        # Ecke innen neben der Überschrift: dort ist nur die Fläche zu sehen.
        assert image.pixelColor(image.width() - 8, 6) == QColor(theme.surface)


def test_inputs_and_scrollbars_are_themed() -> None:
    # Ohne diese Regeln zeigt Qt helle Standardfelder mit heller Theme-Schrift (unlesbar).
    css = build_stylesheet(THEMES[0])

    for selector in (
        "QLineEdit",
        "QComboBox",
        "QComboBox QAbstractItemView",
        "QScrollBar:vertical",
    ):
        assert selector in css


@pytest.mark.parametrize("theme", THEMES, ids=lambda theme: theme.theme_id)
def test_lists_follow_the_theme(theme: Theme) -> None:
    # Die Initiative-Liste war im dunklen Theme hellgrau auf Weiß.
    sheet = build_stylesheet(theme)
    block = sheet[: sheet.index("}", sheet.index("QListWidget {"))]
    assert f"background-color: {theme.background}" in block
    assert f"color: {theme.text}" in block
