"""Jede Taste hat genau eine Bedeutung: im DM-Fenster und möglichst auch im Baukasten."""

from collections import Counter

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu, QWidget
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


def _menu_marks(menu_actions: list[QAction]) -> list[str]:
    marks = []
    for action in menu_actions:
        text = action.text().replace("&&", "")
        if "&" in text:
            marks.append(text[text.index("&") + 1].lower())
    return marks


def test_alt_letters_are_unique_in_every_menu(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, THEMES[0].theme_id)
    qtbot.addWidget(window)
    bar = window.menuBar().actions()
    submenus = [a.menu() for a in bar]
    menus = [bar] + [menu.actions() for menu in submenus if isinstance(menu, QMenu)]
    assert len(menus) == len(bar) + 1
    for actions in menus:
        marks = _menu_marks(actions)
        assert len(marks) == len(set(marks)), marks


def test_delete_in_the_initiative_list_removes_only_the_entry(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, THEMES[0].theme_id)
    qtbot.addWidget(window)
    window.show()
    panel = window.initiative_panel
    panel.setVisible(True)
    panel.setEnabled(True)
    panel.show_order(((7, "15  Goblin"),), 0, 1)
    removed_entries: list[int] = []
    removed_tokens: list[bool] = []
    panel.remove_requested.connect(removed_entries.append)
    window.token_panel.remove_requested.connect(lambda: removed_tokens.append(True))
    window.token_panel.remove_action.setEnabled(True)
    panel.order_list.setCurrentRow(0)
    panel.order_list.setFocus()
    QTest.keyClick(panel.order_list, Qt.Key.Key_Delete)
    assert removed_entries == [7]
    assert removed_tokens == []


def test_dropdowns_and_hit_points_do_not_swallow_the_keys(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, THEMES[0].theme_id)
    builder = BuilderWindow(MapBuilder())
    qtbot.addWidget(window)
    qtbot.addWidget(builder)
    panel = window.token_panel
    for box in (panel.kind_box, panel.template_box, panel.size_box, panel.color_box):
        assert box.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert builder.anchor_box.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert panel.hp_box.focusPolicy() == Qt.FocusPolicy.ClickFocus


def test_combat_keys_wait_for_a_map(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, THEMES[0].theme_id)
    qtbot.addWidget(window)
    actions = window.combat_panel.tool_actions.values()
    assert not any(action.isEnabled() for action in actions)
    window.show_map(QPixmap(10, 10))
    assert all(action.isEnabled() for action in actions)


def test_every_panel_fits_into_the_sidebar(qtbot: QtBot) -> None:
    """Ist eine Fläche breiter als die Leiste, wird die ganze Leiste rechts abgeschnitten."""
    window = DmWindow(THEMES, THEMES[0].theme_id)
    qtbot.addWidget(window)
    window.resize(1400, 900)
    window.show()
    window.set_combat_visible(True)
    window.travel_panel.setVisible(True)
    window.show_notice("Passive Wahrnehmung: bemerkt vielleicht Fallgrube (Falle, SG 15).")
    sidebar = window._sidebar
    room = sidebar.width() - sidebar.verticalScrollBar().sizeHint().width()
    content = sidebar.widget()
    assert content is not None
    widest = content.minimumSizeHint().width()
    assert widest <= room, f"Inhalt {widest} px, Platz {room} px"
