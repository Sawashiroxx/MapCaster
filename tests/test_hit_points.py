"""Trefferpunkte: Regeln, Speichern, Bedienung und dass Spieler sie nie sehen."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.token_board import TokenBoard
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import MAX_HP, Condition, Token, TokenKind
from mapcaster.domain.token_template import BUILTIN_TEMPLATES, TokenTemplate
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.persistence.template_file import JsonTemplateRepository
from mapcaster.ui.map_view import MapView
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.token_dialog import TokenDialog

ORK = Token(1, "Ork 1", 100, 100, kind=TokenKind.MONSTER, hp=15, hp_max=15)


def test_damage_and_healing_follow_the_rules() -> None:
    hurt = ORK.damaged(10)
    assert hurt.hp == 5
    assert hurt.conditions == ()
    dead = hurt.damaged(99)
    assert (dead.hp, dead.conditions) == (0, (Condition.DEAD,))
    assert dead.damaged(3).conditions == (Condition.DEAD,)  # bleibt tot, kein Doppel
    alive = dead.damaged(-4)
    assert (alive.hp, alive.conditions) == (4, ())
    assert alive.damaged(-100).hp == 15  # nie über den Höchstwert

    hero = Token(2, "Ayla", 0, 0, hp=8, hp_max=8, conditions=(Condition.PRONE,))
    down = hero.damaged(8)
    assert set(down.conditions) == {Condition.PRONE, Condition.UNCONSCIOUS}
    assert hero.damaged(3).conditions == (Condition.PRONE,)
    assert Token(3, "Ohne TP", 0, 0).damaged(5) == Token(3, "Ohne TP", 0, 0)


@pytest.mark.parametrize(("hp", "hp_max"), [(-1, 5), (6, 5), (0, MAX_HP + 1), (True, 5)])
def test_invalid_hit_points_are_rejected(hp: int, hp_max: int) -> None:
    with pytest.raises(ValueError, match="Trefferpunkte"):
        Token(1, "X", 0, 0, hp=hp, hp_max=hp_max)


def test_monsters_come_with_hit_points() -> None:
    monsters = [t for t in BUILTIN_TEMPLATES if t.kind is TokenKind.MONSTER]
    assert all(t.hp_max > 0 for t in monsters)
    goblin = next(t for t in monsters if t.name == "Goblin 1").to_token(1, 0, 0)
    assert (goblin.hp, goblin.hp_max) == (7, 7)
    assert all(t.hp_max == 0 for t in BUILTIN_TEMPLATES if t.kind is not TokenKind.MONSTER)


def test_board_damage_is_one_undo_step() -> None:
    board = TokenBoard()
    board.start_new_map(BattleMap(Path("k.png"), 500, 500))
    ork = board.place(TokenTemplate("Ork 1", TokenKind.MONSTER, hp_max=15), 100, 100)
    assert board.damage(ork.token_id, 20) is not None
    assert board.tokens[0].conditions == (Condition.DEAD,)
    assert board.undo()
    restored = board.tokens[0]
    assert restored.hp == 15
    assert not restored.conditions
    assert board.damage(999, 3) is None


def test_hit_points_are_saved_only_when_used(tmp_path: Path) -> None:
    repository = JsonTemplateRepository(tmp_path / "vorlagen.json")
    troll = TokenTemplate("Troll", TokenKind.MONSTER, 2.0, hp_max=84)
    repository.save((troll, TokenTemplate("Held", TokenKind.FIGURE)))
    data = json.loads((tmp_path / "vorlagen.json").read_text(encoding="utf-8"))
    assert data["templates"][0]["hp_max"] == 84
    assert "hp_max" not in data["templates"][1]
    assert repository.load()[0] == troll


def test_dialog_keeps_current_hit_points_below_the_maximum(qtbot: QtBot) -> None:
    dialog = TokenDialog(replace(ORK, hp=9))
    qtbot.addWidget(dialog)
    assert (dialog.values().hp, dialog.values().hp_max) == (9, 15)
    dialog.hp_max_box.setValue(6)
    assert (dialog.values().hp, dialog.values().hp_max) == (6, 6)
    dialog.hp_box.setValue(0)
    dialog.hp_max_box.setValue(20)
    assert dialog.values().hp == 0  # wer TP hatte und am Boden liegt, bleibt dort

    fresh = TokenDialog(replace(ORK, hp=0, hp_max=0))
    qtbot.addWidget(fresh)
    fresh.hp_max_box.setValue(20)
    assert fresh.values().hp == 20  # erstmals TP ohne Angabe: voll


def test_renaming_a_dead_monster_keeps_it_dead(qtbot: QtBot) -> None:
    dead = ORK.damaged(99)
    dialog = TokenDialog(dead)
    qtbot.addWidget(dialog)
    assert dialog.hp_box.text() == "0"
    dialog.name_edit.setText("Ork-Anführer")
    assert (dialog.values().hp, dialog.values().hp_max) == (0, 15)


def test_a_dead_hero_stays_dead_when_hit_again() -> None:
    hero = Token(2, "Ayla", 0, 0, hp=0, hp_max=8, conditions=(Condition.DEAD,))
    assert hero.damaged(4).conditions == (Condition.DEAD,)
    down = Token(3, "Brom", 0, 0, hp=0, hp_max=8, conditions=(Condition.UNCONSCIOUS,))
    assert down.damaged(4).conditions == (Condition.UNCONSCIOUS,)
    assert down.damaged(-2).conditions == ()


def test_players_never_see_the_hit_point_bar(qtbot: QtBot) -> None:
    pixmap = QPixmap(1000, 1000)
    pixmap.fill(QColor("#3cb44a"))
    views = {}
    for interactive in (True, False):
        view = MapView(interactive=interactive)
        qtbot.addWidget(view)
        view.resize(400, 400)
        view.set_pixmap(pixmap)
        views[interactive] = view
    grid = GridSpec(100)

    def look(view: MapView, token: Token) -> QImage:
        view.set_tokens((token,), grid)
        return view.grab().toImage()

    full, hurt = replace(ORK, x=500, y=500), replace(ORK, x=500, y=500, hp=3)
    assert look(views[True], full) != look(views[True], hurt)  # am Laptop zu sehen
    assert look(views[False], full) == look(views[False], hurt)  # am Tisch nicht


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


def test_place_damage_and_see_it_on_the_laptop(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = QImage(800, 600, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    assert image.save(str(tmp_path / "k.png"))
    tools = Workspace()
    service = SettingsService(
        AppSettings(check_for_updates=False, show_combat=True),
        JsonSettingsRepository(tmp_path / "s.json"),
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    dm.map_file_chosen.emit(str(tmp_path / "k.png"))
    panel = dm.token_panel
    panel.kind_box.setCurrentIndex(panel.kind_box.findData(TokenKind.MONSTER))
    panel.template_box.setCurrentIndex(panel.template_box.findText("Goblin 1"))
    panel.template_box.activated.emit(panel.template_box.currentIndex())
    assert panel.hp_box.value() == 7
    panel.add_action.trigger()
    goblin = tools.tokens.tokens[0]
    assert (goblin.hp, goblin.hp_max) == (7, 7)
    assert "TP 7 / 7" in panel.selection_label.text()
    assert panel.damage_action.shortcut().toString() == "P"

    answers = iter([5, None, 9])
    monkeypatch.setattr(dm, "ask_damage", lambda _token: next(answers))
    panel.damage_action.trigger()
    assert tools.tokens.tokens[0].hp == 2
    panel.damage_action.trigger()  # abgebrochen
    assert tools.tokens.tokens[0].hp == 2
    tools.initiative.set_score(goblin.token_id, 12)
    assert "2/7 TP" in dm.initiative_panel.order_list.item(0).text()
    panel.damage_action.trigger()
    assert tools.tokens.tokens[0].conditions == (Condition.DEAD,)

    tools.tokens.select(None)
    assert not panel.damage_action.isEnabled()
