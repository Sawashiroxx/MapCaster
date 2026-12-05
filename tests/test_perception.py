"""Fallen entdecken: SG, Suchen mit Wurf, passive Wahrnehmung. Aufdecken nur durch den DM."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.perception import search
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import MAX_DC, Token, TokenKind
from mapcaster.domain.token_template import BUILTIN_TEMPLATES, TokenTemplate
from mapcaster.domain.version import Version
from mapcaster.domain.wall import Wall
from mapcaster.persistence.scene_file import load_scene
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.persistence.template_file import JsonTemplateRepository
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.token_dialog import TokenDialog

GRID = GridSpec(100)
HERO = Token(1, "Ayla", 150, 150, perception=13)


def _trap(token_id: int, x: float, dc: int, *, hidden: bool = True) -> Token:
    return Token(token_id, f"Falle {token_id}", x, 150, kind=TokenKind.TRAP, hidden=hidden, dc=dc)


def _find(tokens: list[Token], walls: tuple[Wall, ...] = (), roll: int = 13) -> list[str]:
    result = search(HERO, tokens, walls, GRID, roll=roll, radius_fields=3)
    return [t.name for t in result.found]


def test_search_finds_hidden_traps_up_to_the_roll_nearest_first() -> None:
    tokens = [HERO, _trap(2, 450, 10), _trap(3, 250, 13), _trap(4, 350, 14)]
    assert _find(tokens) == ["Falle 3", "Falle 2"]
    assert _find(tokens, roll=20) == ["Falle 3", "Falle 4", "Falle 2"]


def test_search_ignores_far_visible_and_figures() -> None:
    far = _trap(2, 150 + 400, 5)  # 4 Felder Mitte, Rand bei 3,5: zu weit
    shown = _trap(3, 250, 5, hidden=False)
    monster = Token(4, "Goblin", 250, 150, kind=TokenKind.MONSTER, hidden=True)
    assert _find([HERO, far, shown, monster]) == []


def test_walls_and_closed_doors_stop_the_search() -> None:
    trap = _trap(2, 350, 5)
    wall = Wall(250, 0, 250, 300)
    assert _find([HERO, trap], (wall,)) == []
    door = Wall(250, 0, 250, 300, door=True)
    assert _find([HERO, trap], (door,)) == []
    assert _find([HERO, trap], (replace(door, open=True),)) == ["Falle 2"]


def test_mechanism_on_a_wall_is_found_from_the_front() -> None:
    mechanism = Token(2, "Hebel", 250, 150, kind=TokenKind.PUZZLE, hidden=True, dc=10)
    assert _find([HERO, mechanism], (Wall(250, 0, 250, 300),)) == ["Hebel"]


def test_traps_without_dc_are_reported_separately() -> None:
    result = search(HERO, [HERO, _trap(2, 250, 0)], (), GRID, roll=20, radius_fields=3)
    assert (result.found, [t.name for t in result.without_dc]) == ((), ["Falle 2"])


@pytest.mark.parametrize("value", [-1, MAX_DC + 1, True])
def test_invalid_dc_is_rejected(value: int) -> None:
    with pytest.raises(ValueError, match="SG"):
        Token(1, "X", 0, 0, dc=value)
    with pytest.raises(ValueError, match="Wahrnehmung"):
        Token(1, "X", 0, 0, perception=value)


def test_builtin_traps_know_their_dc() -> None:
    by_name = {t.name: t for t in BUILTIN_TEMPLATES}
    assert by_name["Fallgrube"].dc == 15
    assert by_name["Fallendes Netz"].dc == 10
    assert by_name["Geheimer Mechanismus"].dc == 15
    assert by_name["Held 1"].perception == 10
    assert by_name["Gruppe"].to_token(1, 0, 0).perception == 10


def test_dc_and_perception_are_saved_only_when_set(tmp_path: Path) -> None:
    repository = JsonTemplateRepository(tmp_path / "vorlagen.json")
    pit = TokenTemplate("Grube", TokenKind.TRAP, dc=12)
    repository.save((pit, TokenTemplate("Held", TokenKind.FIGURE, perception=14)))
    data = json.loads((tmp_path / "vorlagen.json").read_text(encoding="utf-8"))
    assert data["templates"][0]["dc"] == 12
    assert "perception" not in data["templates"][0]
    assert data["templates"][1]["perception"] == 14
    assert repository.load()[0] == pit


def test_dialog_shows_dc_for_traps_and_perception_for_figures(qtbot: QtBot) -> None:
    trap = TokenDialog(_trap(2, 250, 12))
    qtbot.addWidget(trap)
    trap.dc_box.setValue(17)
    assert trap.values().dc == 17
    assert trap.dc_box.isVisibleTo(trap)
    assert not trap.perception_box.isVisibleTo(trap)
    hero = TokenDialog(HERO)
    qtbot.addWidget(hero)
    assert hero.values().perception == 13
    assert not hero.dc_box.isVisibleTo(hero)


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


@pytest.fixture
def table(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> tuple[DmWindow, Workspace]:
    image = QImage(1000, 1000, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    assert image.save(str(tmp_path / "k.png"))
    tools = Workspace()
    service = SettingsService(
        AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
    )
    dm, beamer = start_ui(qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), tools)
    qtbot.addWidget(dm)
    qtbot.addWidget(beamer)
    dm.map_file_chosen.emit(str(tmp_path / "k.png"))
    return dm, tools


def _place(tools: Workspace, template: TokenTemplate, x: float, y: float) -> Token:
    return tools.tokens.place(template, x, y)


def test_passive_perception_hints_on_the_laptop_only(
    table: tuple[DmWindow, Workspace], tmp_path: Path
) -> None:
    dm, tools = table
    by_name = {t.name: t for t in BUILTIN_TEMPLATES}
    net = _place(tools, by_name["Fallendes Netz"], 450, 150)  # SG 10
    pit = _place(tools, by_name["Fallgrube"], 450, 250)  # SG 15
    assert not dm.notice_panel.shown
    hero = _place(tools, by_name["Held 1"], 150, 150)  # passiv 10, 3 Felder
    tools.tokens.move(hero.token_id, 250, 150)
    assert dm.notice_panel.shown
    assert "Fallendes Netz" in dm.notice_panel.text_label.text()
    assert "Fallgrube" not in dm.notice_panel.text_label.text()
    assert all(t.hidden for t in tools.tokens.tokens if t.kind is TokenKind.TRAP)

    # Weitergehen meldet dieselbe Falle nicht noch einmal.
    dm.notice_panel.dismiss_action.trigger()
    tools.tokens.move(hero.token_id, 260, 160)
    assert not dm.notice_panel.shown

    tools.tokens.edit(hero.token_id, name="Ayla", size=1.0, color=hero.color, perception=16)
    assert "Fallgrube" in dm.notice_panel.text_label.text()
    dm.notice_panel.reveal_action.trigger()
    shown = {t.token_id: not t.hidden for t in tools.tokens.tokens}
    assert shown[pit.token_id]
    assert not shown[net.token_id]  # ignoriert: bleibt versteckt
    assert not dm.notice_panel.shown
    assert tools.tokens.undo()  # Aufdecken ist ein Schritt
    assert all(t.hidden for t in tools.tokens.tokens if t.kind is TokenKind.TRAP)

    dm.scene_save_chosen.emit(str(tmp_path / "a.mcscene"))
    loaded = {t.name: t for t in load_scene(tmp_path / "a.mcscene").tokens}
    assert (loaded["Fallgrube"].dc, loaded["Ayla"].perception) == (15, 16)


def test_search_with_a_roll_offers_what_can_be_found(
    table: tuple[DmWindow, Workspace], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    dm, tools = table
    panel = dm.token_panel
    by_name = {t.name: t for t in BUILTIN_TEMPLATES}
    pit = _place(tools, by_name["Fallgrube"], 450, 150)  # SG 15
    rune = _place(tools, by_name["Feuerrune"], 150, 450)  # SG 15
    _place(tools, by_name["Hebelrätsel"], 250, 250)  # ohne SG
    goblin = _place(tools, TokenTemplate("Goblin 1", TokenKind.MONSTER), 150, 150)
    assert panel.search_action.shortcut().toString() == "I"
    assert panel.search_action.isEnabled()

    asked: list[tuple[str, list[tuple[int, str]]]] = []

    def reveal(text: str, rows: list[tuple[int, str]]) -> tuple[int, ...]:
        asked.append((text, rows))
        return (rows[0][0],)

    infos: list[str] = []
    monkeypatch.setattr(dm, "ask_search", lambda _name, radius: (12, radius))
    monkeypatch.setattr(dm, "ask_reveal", reveal)
    monkeypatch.setattr(dm, "show_info", infos.append)
    panel.search_action.trigger()
    assert "findet nichts" in infos[-1]
    assert "Hebelrätsel" in infos[-1]  # ohne SG: Hinweis

    monkeypatch.setattr(dm, "ask_search", lambda _name, _radius: (15, 4))
    panel.search_action.trigger()
    assert [row for _id, row in asked[-1][1]] == [
        "Fallgrube (Falle, SG 15)",
        "Feuerrune (Falle, SG 15)",
    ]
    hidden = {t.token_id: t.hidden for t in tools.tokens.tokens}
    assert not hidden[pit.token_id]
    assert hidden[rune.token_id]
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))["search_radius"] == 4

    tools.tokens.select(pit.token_id)
    assert not panel.search_action.isEnabled()  # Fallen suchen nicht
    tools.tokens.select(goblin.token_id)
    monkeypatch.setattr(dm, "ask_search", lambda _name, _radius: None)
    panel.search_action.trigger()  # abgebrochen
    assert len(asked) == 1


def test_walls_count_after_loading_and_open_doors_count_at_once(
    table: tuple[DmWindow, Workspace], tmp_path: Path
) -> None:
    dm, tools = table
    tools.walls.restore([Wall(250, 0, 250, 300, door=True)])
    _place(tools, TokenTemplate("Netz", TokenKind.TRAP, hidden=True, dc=10), 350, 150)
    _place(tools, TokenTemplate("Ayla", TokenKind.FIGURE, perception=20), 150, 150)
    assert not dm.notice_panel.shown  # geschlossene Tür dazwischen

    dm.scene_save_chosen.emit(str(tmp_path / "gang.mcscene"))
    dm.map_file_chosen.emit(str(tmp_path / "k.png"))
    dm.scene_open_chosen.emit(str(tmp_path / "gang.mcscene"))
    assert len(tools.walls.walls) == 1
    assert not dm.notice_panel.shown  # auch nach dem Laden nicht (Wände zuerst)

    tools.walls.toggle_door_near(250, 150, 10)
    assert dm.notice_panel.shown  # Tür auf: jetzt schon
    assert "Netz" in dm.notice_panel.text_label.text()


def test_ignored_traps_stay_quiet_after_loading_and_fights_come_back(
    table: tuple[DmWindow, Workspace], tmp_path: Path
) -> None:
    dm, tools = table
    _place(tools, TokenTemplate("Netz", TokenKind.TRAP, hidden=True, dc=10), 350, 150)
    ayla = _place(tools, TokenTemplate("Ayla", TokenKind.FIGURE, perception=20), 150, 150)
    ork = _place(tools, TokenTemplate("Ork 1", TokenKind.MONSTER), 600, 600)
    assert dm.notice_panel.shown
    dm.notice_panel.dismiss_action.trigger()
    tools.initiative.set_score(ayla.token_id, 12)
    tools.initiative.set_score(ork.token_id, 17)
    tools.initiative.next_turn()  # Ayla ist dran
    tools.initiative.next_turn()  # Runde 2, Ork
    fight = tools.initiative.state

    dm.scene_save_chosen.emit(str(tmp_path / "kampf.mcscene"))
    dm.map_file_chosen.emit(str(tmp_path / "k.png"))
    assert not tools.initiative.state.entries
    dm.scene_open_chosen.emit(str(tmp_path / "kampf.mcscene"))
    assert not dm.notice_panel.shown  # ignoriert bleibt ignoriert
    assert tools.initiative.state == fight
    assert (fight.round, fight.current) == (2, ork.token_id)


def test_a_new_map_lets_every_trap_speak_again(
    table: tuple[DmWindow, Workspace], tmp_path: Path
) -> None:
    dm, tools = table
    net = TokenTemplate("Netz", TokenKind.TRAP, hidden=True, dc=10)
    hero = TokenTemplate("Ayla", TokenKind.FIGURE, perception=12)
    _place(tools, net, 350, 150)
    _place(tools, hero, 150, 150)
    assert dm.notice_panel.shown
    dm.notice_panel.dismiss_action.trigger()

    dm.map_file_chosen.emit(str(tmp_path / "k.png"))  # neue Karte, gleiche Lage
    assert not dm.notice_panel.shown
    _place(tools, net, 350, 150)
    _place(tools, hero, 150, 150)
    assert dm.notice_panel.shown


def test_a_new_trap_with_a_reused_number_still_speaks(
    table: tuple[DmWindow, Workspace], tmp_path: Path
) -> None:
    dm, tools = table
    hero = _place(tools, TokenTemplate("Ayla", TokenKind.FIGURE, perception=20), 150, 150)
    old = _place(tools, TokenTemplate("Netz", TokenKind.TRAP, hidden=True, dc=10), 350, 150)
    assert dm.notice_panel.shown
    dm.notice_panel.dismiss_action.trigger()
    tools.tokens.remove(old.token_id)  # entschärft und weg
    dm.scene_save_chosen.emit(str(tmp_path / "gang.mcscene"))
    dm.scene_open_chosen.emit(str(tmp_path / "gang.mcscene"))
    new = _place(tools, TokenTemplate("Grube", TokenKind.TRAP, hidden=True, dc=10), 350, 150)
    assert new.token_id == old.token_id  # die Nummer wird wieder vergeben
    assert dm.notice_panel.shown  # trotzdem gemeldet
    assert hero.token_id in {t.token_id for t in tools.tokens.tokens}


def test_long_traps_are_found_from_their_far_end() -> None:
    # Falle 1 x 8 Felder, senkrecht: Die Mitte ist 4 Felder entfernt, das Ende nur 1.
    trap = Token(2, "Gang", 150, 650, kind=TokenKind.TRAP, hidden=True, dc=10, length=8)
    result = search(HERO, [HERO, trap], (), GRID, roll=20, radius_fields=1)
    assert [t.name for t in result.found] == ["Gang"]
    # Gegenprobe: dieselbe Falle, nur ein Feld lang, liegt außer Reichweite.
    short = replace(trap, length=1)
    assert not search(HERO, [HERO, short], (), GRID, roll=20, radius_fields=1).found
    # Eine Wand vor dem nahen Ende hält die Suche auf.
    wall = Wall(0, 280, 400, 280)
    assert not search(HERO, [HERO, trap], (wall,), GRID, roll=20, radius_fields=1).found


def test_notices_of_removed_traps_are_neither_saved_nor_loaded(
    table: tuple[DmWindow, Workspace], tmp_path: Path
) -> None:
    dm, tools = table
    net = next(t for t in BUILTIN_TEMPLATES if t.name == "Fallendes Netz")
    kept = _place(tools, net, 200, 200)
    gone = _place(tools, net, 600, 600)
    tools.notices.restore({kept.token_id, gone.token_id})
    tools.tokens.remove(gone.token_id)
    file = tmp_path / "szene.mcscene"
    dm.scene_save_chosen.emit(str(file))
    assert load_scene(file).noticed == (kept.token_id,)

    # Eine Datei mit einer Meldung zu einer fehlenden Falle: wird nicht übernommen.
    data = json.loads(file.read_text(encoding="utf-8"))
    data["noticed"] = [kept.token_id, 999]
    file.write_text(json.dumps(data), encoding="utf-8")
    dm.scene_open_chosen.emit(str(file))
    assert tools.notices.noticed == {kept.token_id}
