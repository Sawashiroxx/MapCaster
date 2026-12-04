"""UI-Tests für Figuren: Ziehen mit der Maus, Beamer-Pixel, Figuren-Fläche."""

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.template_library import TemplateError, TemplateLibrary
from mapcaster.application.themes import DEFAULT_THEME_ID, THEMES
from mapcaster.application.token_board import TokenBoard
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Condition, Token, TokenIcon, TokenKind
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.persistence.template_file import JsonTemplateRepository
from mapcaster.ui.condition_dialog import ConditionDialog
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.fog_image import fog_to_image
from mapcaster.ui.map_view import CIRCLE_CORNERS, MapView, token_label, token_shape
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.token_dialog import TokenDialog, TokenValues

MAP_COLOR = QColor("#3cb44a")
RED = "#c0392b"
GRID = GridSpec(100)


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def _view(qtbot: QtBot, *, interactive: bool) -> MapView:
    view = MapView(interactive=interactive)
    qtbot.addWidget(view)
    view.resize(400, 400)
    pixmap = QPixmap(1000, 1000)  # Faktor 2,5 zwischen Karte und Fenster
    pixmap.fill(MAP_COLOR)
    view.set_pixmap(pixmap)
    return view


def _pixel(view: MapView, x: int, y: int) -> QColor:
    return view.grab().toImage().pixelColor(x, y)


def _press_drag_release(view: MapView, start: QPoint, end: QPoint) -> None:
    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(view, end)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)


def test_dragging_a_token_moves_it_instead_of_painting_fog(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(7, "Ork", 500, 500),), GRID)
    with qtbot.waitExposed(view):
        view.show()
    events: list[tuple[object, ...]] = []
    view.token_pressed.connect(lambda i: events.append(("press", i)))
    view.token_dragged.connect(lambda i, x, y: events.append(("drag", i, x, y)))
    view.token_dropped.connect(lambda i, x, y: events.append(("drop", i, x, y)))
    view.brush_point.connect(lambda x, y: events.append(("brush", x, y)))

    _press_drag_release(view, QPoint(200, 200), QPoint(240, 200))

    assert events[0] == ("press", 7)
    assert ("drag", 7, pytest.approx(600), pytest.approx(500)) in events
    assert events[-1] == ("drop", 7, pytest.approx(600), pytest.approx(500))
    assert not [e for e in events if e[0] == "brush"]


def test_clicking_a_token_does_not_move_it_and_dragging_keeps_the_grip(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(7, "Drache", 500, 500, size=4.0),), GRID)
    with qtbot.waitExposed(view):
        view.show()
    drops: list[tuple[float, float]] = []
    view.token_dropped.connect(lambda _i, x, y: drops.append((x, y)))

    # Angefasst 50 Kartenpixel rechts der Mitte.
    _press_drag_release(view, QPoint(220, 200), QPoint(220, 200))
    assert drops == []

    _press_drag_release(view, QPoint(220, 200), QPoint(260, 200))
    assert len(drops) == 1
    assert drops[0] == pytest.approx((600, 500))


def test_click_next_to_tokens_deselects_and_paints(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(7, "Ork", 500, 500),), GRID)
    with qtbot.waitExposed(view):
        view.show()
    pressed: list[int] = []
    brushed: list[tuple[float, float]] = []
    view.token_pressed.connect(pressed.append)
    view.brush_point.connect(lambda x, y: brushed.append((x, y)))

    _press_drag_release(view, QPoint(20, 20), QPoint(20, 20))

    assert pressed == [-1]
    assert brushed


def test_topmost_token_wins(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    view.set_tokens((Token(1, "A", 500, 500), Token(2, "B", 520, 500)), GRID)

    assert view.token_at(510, 500) == 2
    assert view.token_at(900, 900) is None


def test_beamer_shows_tokens_but_not_hidden_or_fogged_ones(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    fog = FogLayer(1000, 1000)
    fog.reveal_rect(0, 0, 500, 1000)  # linke Hälfte frei
    view.set_fog(fog_to_image(fog), fog.cell_size)
    view.set_tokens(
        (
            Token(1, "Held", 200, 200, color=RED),
            Token(2, "Falle", 200, 700, color=RED, hidden=True),
            Token(3, "Ork", 800, 200, color=RED),
        ),
        GRID,
    )

    # Je 14 px unter der Mitte: Figurfläche, nicht die weiße Schrift.
    assert _pixel(view, 80, 94) == QColor(RED)  # sichtbar
    assert _pixel(view, 80, 294) == MAP_COLOR  # versteckt: nur Karte
    assert _pixel(view, 320, 94) == QColor("black")  # unter dem Nebel


def test_dm_sees_tokens_above_fog(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=True)
    fog = FogLayer(1000, 1000)
    view.set_fog(fog_to_image(fog), fog.cell_size)
    view.set_tokens((Token(3, "Ork", 800, 200, color=RED),), GRID)

    assert _pixel(view, 320, 94) == QColor(RED)


class Table:
    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
        self.tokens = TokenBoard()
        self.table = TableView()
        self.templates = TemplateLibrary(JsonTemplateRepository(tmp_path / "vorlagen.json"))
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp,
            service,
            MapSession(QtImageSizeReader()),
            _NoUpdates(),
            Workspace(table=self.table, tokens=self.tokens, templates=self.templates),
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.beamer.resize(400, 400)
        self.panel = self.dm.token_panel


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "gruft.png"
    image = QImage(1000, 800, QImage.Format.Format_RGB32)
    image.fill(MAP_COLOR)
    assert image.save(str(path))
    return path


def test_panel_flow_add_hide_remove(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    assert not t.panel.isEnabled()
    t.dm.map_file_chosen.emit(str(map_file))
    assert t.panel.isEnabled()
    t.table.set_show_grid(True)

    t.panel.name_edit.setText("Goblin 1")
    t.panel.size_box.setCurrentIndex(2)  # Groß
    t.panel.color_box.setCurrentIndex(1)  # Blau
    t.panel.add_action.trigger()

    token = t.tokens.tokens[0]
    assert (token.name, token.size, token.color) == ("Goblin 1", 2.0, "#2e6fd8")
    # Kartenmitte (500, 400) auf eine Linienkreuzung eingerastet (große Figur).
    assert (token.x, token.y) == (500, 400)
    assert t.panel.name_edit.text() == "Goblin 2"
    assert "Goblin 1" in t.panel.selection_label.text()

    t.panel.hide_action.trigger()
    assert t.tokens.tokens[0].hidden
    assert "versteckt" in t.panel.selection_label.text()

    t.panel.remove_action.trigger()
    assert t.tokens.tokens == ()
    assert not t.panel.remove_action.isEnabled()


def test_drag_on_dm_moves_token_on_beamer(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()
    token_id = t.tokens.tokens[0].token_id

    t.dm.map_view.token_pressed.emit(-1)
    assert t.tokens.selected is None
    t.dm.map_view.token_pressed.emit(token_id)
    t.dm.map_view.token_dragged.emit(token_id, 120.0, 130.0)
    t.dm.map_view.token_dropped.emit(token_id, 120.0, 130.0)

    assert (t.tokens.tokens[0].x, t.tokens.tokens[0].y) == (120, 130)
    assert t.beamer.map_view.token_at(120, 130) == token_id


def test_grid_size_changes_token_size(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()

    t.table.set_grid(300, 0, 0)

    # Mitte (500, 400), Radius jetzt 150 statt 50.
    assert t.beamer.map_view.token_at(640, 400) is not None


def test_add_error_is_shown(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    errors: list[str] = []
    monkeypatch.setattr(DmWindow, "show_error", lambda _w, m: errors.append(m))
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.color_box.setItemData(t.panel.color_box.currentIndex(), "kaputt")

    t.panel.add_action.trigger()

    assert "ungültig" in errors[0]
    assert t.tokens.tokens == ()


def test_empty_name_uses_default(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.name_edit.setText("   ")

    t.panel.name_edit.returnPressed.emit()

    assert t.tokens.tokens[0].name == "Held 1"


def test_hide_and_remove_without_selection_do_nothing(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()
    t.tokens.select(None)

    t.panel.hide_toggled.emit(True)
    t.panel.remove_requested.emit()

    assert len(t.tokens.tokens) == 1
    assert not t.tokens.tokens[0].hidden


def test_token_panel_is_in_dm_window(qtbot: QtBot) -> None:
    window = DmWindow(THEMES, DEFAULT_THEME_ID)
    qtbot.addWidget(window)

    assert window.token_panel.hide_action.shortcut().toString() == "H"
    assert window.token_panel.remove_action.shortcut().toString() == "Del"


class Messages:
    def __init__(self, monkeypatch: pytest.MonkeyPatch, answers: list[bool] | None = None) -> None:
        self.errors: list[str] = []
        self.infos: list[str] = []
        self.texts: list[str | None] = []
        pending = list(answers or [])
        monkeypatch.setattr(DmWindow, "show_error", lambda _w, m: self.errors.append(m))
        monkeypatch.setattr(DmWindow, "show_info", lambda _w, m: self.infos.append(m))
        monkeypatch.setattr(DmWindow, "ask_yes_no", lambda *_a: pending.pop(0))
        monkeypatch.setattr(DmWindow, "ask_text", lambda *_a: self.texts.pop(0))


def test_kind_change_applies_first_template(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    panel = t.panel
    assert panel.template_box.currentText() == "Held 1"

    panel.kind_box.setCurrentIndex(panel.kind_box.findData(TokenKind.TRAP))

    assert panel.template_box.currentText() == "Fallgrube"
    assert panel.name_edit.text() == "Fallgrube"
    assert "SG 15" in panel.notes_edit.toPlainText()
    assert panel.hidden_check.isChecked()
    assert not panel.delete_template_action.isEnabled()  # eingebaut


def test_choosing_template_fills_fields(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
    t = Table(qtbot, qapp, tmp_path)
    panel = t.panel
    panel.kind_box.setCurrentIndex(panel.kind_box.findData(TokenKind.MONSTER))
    index = panel.template_box.findText("Oger 1")

    panel.template_box.setCurrentIndex(index)
    panel.template_box.activated.emit(index)

    assert panel.size_box.currentData() == 2.0
    assert panel.color_box.currentData() == "#c0392b"
    panel.template_box.setCurrentIndex(0)
    panel.template_box.activated.emit(0)  # "(frei)" lässt die Felder in Ruhe
    assert panel.name_edit.text() == "Oger 1"


def test_place_trap_hidden_with_notes(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.kind_box.setCurrentIndex(t.panel.kind_box.findData(TokenKind.TRAP))

    t.panel.add_action.trigger()

    trap = t.tokens.tokens[0]
    assert (trap.kind, trap.hidden, trap.name) == (TokenKind.TRAP, True, "Fallgrube")
    assert "SG 15" in trap.notes
    assert trap.icon is TokenIcon.PIT  # Bild der Vorlage kommt mit
    assert "Falle, versteckt" in t.panel.selection_label.text()
    assert "SG 15" in t.panel.selection_label.text()


def test_own_template_save_reload_delete(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch, answers=[False, True])
    t = Table(qtbot, qapp, tmp_path)
    panel = t.panel
    panel.kind_box.setCurrentIndex(panel.kind_box.findData(TokenKind.PUZZLE))
    panel.name_edit.setText("Glockenspiel")
    panel.notes_edit.setPlainText("Töne: C-E-G")

    panel.save_template_action.trigger()

    assert "Glockenspiel" in messages.infos[0]
    assert panel.template_box.currentText() == "★ Glockenspiel"
    assert panel.delete_template_action.isEnabled()
    # Neu gestartet: Die eigene Vorlage ist noch da.
    again = Table(qtbot, qapp, tmp_path)
    again.panel.kind_box.setCurrentIndex(again.panel.kind_box.findData(TokenKind.PUZZLE))
    assert again.panel.template_box.findText("★ Glockenspiel") > 0

    panel.delete_template_action.trigger()  # abgelehnt
    assert t.templates.custom
    panel.delete_template_action.trigger()  # bestätigt
    assert t.templates.custom == ()
    assert panel.template_box.findText("★ Glockenspiel") < 0


def test_template_errors_are_shown(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch, answers=[True])
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.color_box.setItemData(t.panel.color_box.currentIndex(), "kaputt")
    t.panel.save_template_action.trigger()
    assert "ungültig" in messages.errors[-1]

    def broken(*_args: object) -> None:
        raise TemplateError("Platte voll")

    t.panel.color_box.setItemData(t.panel.color_box.currentIndex(), "#c0392b")
    monkeypatch.setattr(t.templates, "save_custom", broken)
    t.panel.save_template_action.trigger()
    assert "Platte voll" in messages.errors[-1]

    monkeypatch.setattr(t.templates, "remove_custom", broken)
    t.panel.delete_template_requested.emit(TokenTemplate("X", TokenKind.MONSTER))
    assert "Platte voll" in messages.errors[-1]


def test_own_color_from_template_file_is_added(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.templates.save_custom(TokenTemplate("Eisgeist", TokenKind.MONSTER, 1.0, "#00ffff"))
    panel = t.panel
    panel.kind_box.setCurrentIndex(panel.kind_box.findData(TokenKind.MONSTER))
    index = panel.template_box.findText("★ Eisgeist")

    panel.template_box.setCurrentIndex(index)
    panel.template_box.activated.emit(index)

    assert panel.color_box.currentData() == "#00ffff"


def test_edit_notes_of_selected(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()

    messages.texts = ["Hat den Schlüssel", None, "x" * 600, "x" * 500]
    t.panel.notes_action.trigger()
    assert t.tokens.tokens[0].notes == "Hat den Schlüssel"
    t.panel.notes_action.trigger()  # abgebrochen
    assert t.tokens.tokens[0].notes == "Hat den Schlüssel"
    t.panel.notes_action.trigger()  # zu lang: Meldung, dann noch einmal gefragt
    assert "Notizen" in messages.errors[-1]
    assert t.tokens.tokens[0].notes == "x" * 500

    t.tokens.select(None)
    t.panel.edit_notes_requested.emit()  # nichts ausgewählt: nichts passiert
    assert messages.texts == []


def test_shapes_and_labels_per_kind() -> None:
    def shape(kind: TokenKind) -> int:
        return token_shape(Token(1, "Goblin 3", 0, 0, kind=kind), 10).size()

    assert shape(TokenKind.FIGURE) == CIRCLE_CORNERS
    assert shape(TokenKind.MONSTER) == 8
    assert shape(TokenKind.TRAP) == 3
    assert shape(TokenKind.PUZZLE) == 4
    assert token_label(Token(1, "Goblin 3", 0, 0, kind=TokenKind.MONSTER)) == "G3"
    assert token_label(Token(1, "Fallgrube", 0, 0, kind=TokenKind.TRAP)) == "!"
    assert token_label(Token(1, "Statue", 0, 0, kind=TokenKind.PUZZLE)) == "?"


def test_new_objects_do_not_stack(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))

    for _ in range(4):
        t.panel.add_action.trigger()

    positions = {(token.x, token.y) for token in t.tokens.tokens}
    assert len(positions) == 4


def test_edit_selected_token_resizes_and_snaps(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    assert not t.panel.edit_action.isEnabled()
    t.panel.add_action.trigger()
    token = t.tokens.tokens[0]
    answers: list[TokenValues | None] = [
        TokenValues("Oger 1", 2.0, "#1e9e57"),
        None,
        TokenValues("", 1.0, "#1e9e57"),
    ]
    monkeypatch.setattr(DmWindow, "ask_token_values", lambda *_a: answers.pop(0))

    t.panel.edit_action.trigger()
    changed = t.tokens.tokens[0]
    assert (changed.name, changed.size, changed.color) == ("Oger 1", 2.0, "#1e9e57")
    assert changed.token_id == token.token_id
    t.panel.edit_action.trigger()  # abgebrochen
    assert t.tokens.tokens[0] == changed
    t.panel.edit_action.trigger()  # ungültig
    assert "Name" in messages.errors[-1]
    assert t.tokens.tokens[0] == changed

    t.tokens.select(None)
    t.panel.edit_requested.emit()  # nichts ausgewählt: nichts passiert
    assert answers == []


def test_token_dialog_shows_and_returns_values(qtbot: QtBot) -> None:
    dialog = TokenDialog(Token(1, "Ork 1", 0, 0, size=2.0, color="#123456"))
    qtbot.addWidget(dialog)
    assert dialog.values() == TokenValues("Ork 1", 2.0, "#123456")  # eigene Farbe bleibt

    ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)
    dialog.name_edit.setText("  ")
    assert not ok.isEnabled()
    dialog.name_edit.setText(" Ork 2 ")
    dialog.size_box.setCurrentIndex(1)
    dialog.color_box.setCurrentIndex(0)
    assert ok.isEnabled()
    dialog.sight_box.setValue(6)
    dialog.light_box.setValue(4)
    assert dialog.values() == TokenValues("Ork 2", 1.0, "#c0392b", 6, 4)


def test_conditions_of_selected_token(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    t = Table(qtbot, qapp, tmp_path)
    t.dm.map_file_chosen.emit(str(map_file))
    t.panel.add_action.trigger()
    answers: list[tuple[Condition, ...] | None] = [(Condition.POISONED,), None]
    monkeypatch.setattr(DmWindow, "ask_conditions", lambda *_a: answers.pop(0))

    t.panel.conditions_action.trigger()
    assert t.tokens.tokens[0].conditions == (Condition.POISONED,)
    assert "Vergiftet" in t.panel.selection_label.text()
    t.panel.conditions_action.trigger()  # abgebrochen
    assert t.tokens.tokens[0].conditions == (Condition.POISONED,)

    t.tokens.select(None)
    t.panel.conditions_requested.emit()  # nichts ausgewählt: nichts passiert
    assert answers == []


def test_condition_dialog(qtbot: QtBot) -> None:
    dialog = ConditionDialog(Token(1, "Ork", 0, 0, conditions=(Condition.DEAD,)))
    qtbot.addWidget(dialog)
    assert dialog.conditions() == (Condition.DEAD,)

    dialog.boxes[Condition.DEAD].setChecked(False)
    dialog.boxes[Condition.PRONE].setChecked(True)

    assert dialog.conditions() == (Condition.PRONE,)


def test_conditions_are_painted(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    plain = Token(1, "Ork", 500, 500, size=4.0, color=RED)
    view.set_tokens((plain,), GRID)
    before = view.grab().toImage()

    for condition in Condition:
        view.set_tokens((replace(plain, conditions=(condition,)),), GRID)
        assert view.grab().toImage() != before


def test_token_dialog_offers_icons_only_for_traps_and_puzzles(qtbot: QtBot) -> None:
    figure = TokenDialog(Token(1, "Ork 1", 0, 0))
    qtbot.addWidget(figure)
    assert figure.icon_box.parentWidget() is None  # nicht im Dialog

    trap = TokenDialog(Token(2, "Grube", 0, 0, kind=TokenKind.TRAP, icon=TokenIcon.PIT))
    qtbot.addWidget(trap)
    assert trap.icon_box.parentWidget() is trap
    assert trap.values().icon is TokenIcon.PIT
    trap.icon_box.setCurrentIndex(trap.icon_box.findData(TokenIcon.NET.value))
    assert trap.values().icon is TokenIcon.NET
    assert [trap.icon_box.itemText(i) for i in range(2)] == ["Kein Bild", "Grube"]


def test_icons_are_painted_and_differ(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    trap = Token(1, "Falle", 500, 500, size=4.0, color=RED, kind=TokenKind.TRAP)
    view.set_tokens((trap,), GRID)
    images = [view.grab().toImage()]  # "!" ohne Bild

    for icon in list(TokenIcon)[1:]:
        view.set_tokens((replace(trap, icon=icon),), GRID)
        images.append(view.grab().toImage())

    assert len({image.cacheKey() for image in images}) == len(images)
    assert all(a != b for i, a in enumerate(images) for b in images[i + 1 :])


def test_hidden_trap_with_icon_stays_invisible_on_the_table(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    empty = view.grab().toImage()
    for icon in TokenIcon:
        hidden = Token(1, "Falle", 500, 500, 4.0, RED, hidden=True, kind=TokenKind.TRAP, icon=icon)
        view.set_tokens((hidden,), GRID)
        assert view.grab().toImage() == empty, icon


def test_found_trap_shows_its_fields_on_the_table(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    trap = Token(1, "Grube", 500, 500, size=2.0, color=RED, kind=TokenKind.TRAP)
    view.set_tokens((trap,), GRID)

    # Ecke des 2x2-Quadrats (Karte 410/410 -> Fenster 164/164): weit weg vom Warnzeichen.
    assert _pixel(view, 164, 164) != MAP_COLOR
    assert _pixel(view, 132, 164) == MAP_COLOR  # links daneben: frei

    view.set_tokens((replace(trap, hidden=True),), GRID)
    assert _pixel(view, 164, 164) == MAP_COLOR  # versteckt: nichts


def test_figure_in_a_trap_stays_on_top_and_grabbable(qtbot: QtBot) -> None:
    view = _view(qtbot, interactive=False)
    hero = Token(1, "Held", 500, 500, size=1.0, color="#2e6fd8")
    trap = Token(2, "Grube", 500, 500, size=4.0, color=RED, kind=TokenKind.TRAP)
    view.set_tokens((hero, trap), GRID)  # Falle später gesetzt

    assert view.token_at(500, 530) == hero.token_id
    assert view.token_at(650, 650) is None  # Fläche schluckt keine Klicks
    # Figur liegt über der Schraffur (Fenster 200/212 = Karte 500/530).
    assert _pixel(view, 200, 212) == QColor("#2e6fd8")
