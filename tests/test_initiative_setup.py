"""Tests für die Initiative im Zusammenspiel: Fläche, Tisch-Leiste, Spoiler-Schutz."""

from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.effects import Effect
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.qt_images import QtImageSizeReader


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


class Table:
    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> None:
        image = QImage(1000, 800, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        path = tmp_path / "k.png"
        assert image.save(str(path))
        self.tools = Workspace()
        service = SettingsService(
            AppSettings(check_for_updates=False, show_combat=True),
            JsonSettingsRepository(tmp_path / "s.json"),
        )
        self.dm, self.beamer = start_ui(
            qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), self.tools
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.dm.map_file_chosen.emit(str(path))
        self.beamer.resize(1000, 800)
        self.tools.fog.reveal_all()  # Die Gruppe sieht den Raum.
        self.panel = self.dm.initiative_panel
        self.scores: list[int] = []
        self.dm.ask_initiative = self._ask  # type: ignore[method-assign]

    def _ask(self, name: str, suggestion: int) -> int | None:
        del name, suggestion
        return self.scores.pop(0)

    def bar(self) -> tuple[tuple[str, ...], int, bool]:
        return self.beamer.map_view.initiative_bar

    def ring(self) -> int | None:
        return self.beamer.map_view.turn_token

    def join(self, name: str, score: int, *, hidden: bool = False) -> int:
        token = self.tools.tokens.add(name, size=1.0, color="#2e6fd8", x=100, y=100)
        if hidden:
            self.tools.tokens.set_hidden(token.token_id, True)
        self.tools.tokens.select(token.token_id)
        self.scores.append(score)
        self.panel.add_action.trigger()
        return token.token_id


@pytest.fixture
def table(qtbot: QtBot, qapp: QApplication, tmp_path: Path) -> Table:
    return Table(qtbot, qapp, tmp_path)


def test_fight_shows_order_on_laptop_and_table(table: Table) -> None:
    assert table.panel.isVisibleTo(table.dm)
    assert table.bar()[0] == ()
    ayla = table.join("Ayla", 15)
    ork = table.join("Ork 1", 18)

    texts = [table.panel.order_list.item(i).text() for i in range(table.panel.order_list.count())]
    assert "Ork 1" in texts[0] and texts[0].startswith("▶")
    assert table.bar() == (("Ork 1", "Ayla"), 1, True)
    assert table.ring() == ork

    table.panel.next_action.trigger()
    assert table.bar() == (("Ayla", "Ork 1"), 1, True)
    assert table.dm.map_view.turn_token == ayla
    table.panel.next_action.trigger()
    assert table.bar()[1] == 2  # neue Runde
    table.beamer.map_view.grab()  # Leiste zeichnen geht

    table.tools.tokens.remove(ork)  # von der Karte: auch aus dem Kampf
    assert table.bar()[0] == ("Ayla",)
    table.panel.clear_action.trigger()
    assert table.bar()[0] == ()
    assert table.ring() is None


def test_hidden_monsters_never_show_up_on_the_table(table: Table) -> None:
    table.join("Ayla", 10)
    lurker = table.join("Schatten", 20, hidden=True)

    # Der versteckte Schatten ist dran: am Laptop ja, am Tisch weder Name noch Ring.
    assert table.dm.map_view.turn_token == lurker
    assert table.bar() == (("Ayla",), 1, False)
    assert table.ring() is None
    assert "versteckt" in table.panel.order_list.item(0).text()

    table.tools.tokens.set_hidden(lurker, False)  # aufgedeckt
    assert table.bar() == (("Schatten", "Ayla"), 1, True)
    assert table.ring() == lurker


def test_without_selection_it_explains_and_new_map_ends_the_fight(
    table: Table, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages: list[str] = []
    monkeypatch.setattr(table.dm, "show_info", messages.append)
    table.panel.add_action.trigger()
    assert messages and "anklicken" in messages[0]

    table.join("Ayla", 10)
    other = tmp_path / "b.png"
    image = QImage(500, 500, QImage.Format.Format_RGB32)
    image.fill(QColor("gray"))
    assert image.save(str(other))
    table.dm.map_file_chosen.emit(str(other))
    assert table.tools.initiative.state.entries == ()


def test_monsters_in_the_fog_stay_off_the_bar(table: Table) -> None:
    table.join("Ayla", 10)
    table.tools.fog.hide_all()
    ork = table.join("Ork 1", 18)  # nicht versteckt, aber im Nebel
    assert table.bar() == ((), 1, False)
    assert table.ring() is None

    table.tools.fog.reveal_all()
    assert table.bar() == (("Ork 1", "Ayla"), 1, True)
    assert table.ring() == ork


def test_undo_after_removing_keeps_the_place(table: Table) -> None:
    table.join("Ayla", 10)
    ork = table.join("Ork 1", 18)
    table.tools.tokens.remove(ork)
    assert [e.token_id for e in table.tools.initiative.state.entries] != [ork, 1]

    assert table.tools.tokens.undo()
    assert table.bar()[0] == ("Ork 1", "Ayla")


def test_hidden_combat_tools_take_the_bar_off_the_table(table: Table) -> None:
    table.join("Ayla", 10)
    table.dm.combat_action.trigger()  # aus
    assert table.bar()[0] == ()
    assert table.ring() is None
    table.dm.combat_action.trigger()  # wieder an
    assert table.bar()[0] == ("Ayla",)


def test_marked_row_survives_moving_a_figure(table: Table) -> None:
    ayla = table.join("Ayla", 10)
    table.join("Ork 1", 18)
    table.panel.order_list.setCurrentRow(1)
    table.tools.tokens.move(ayla, 300, 300)
    item = table.panel.order_list.currentItem()
    assert item is not None and "Ayla" in item.text()


def test_monsters_in_the_dark_stay_off_the_bar(table: Table) -> None:
    ayla = table.join("Ayla", 10)
    ork = table.join("Ork 1", 18)
    tokens = table.tools.tokens
    hero = next(t for t in tokens.tokens if t.token_id == ayla)
    tokens.edit(ayla, name="Ayla", size=1.0, color=hero.color, light=2)  # Fackel, 2 Felder
    tokens.move(ork, 900, 700)
    table.tools.table.set_darkness(50)  # Dämmerung: am Tisch noch zu sehen
    assert table.bar()[0] == ("Ork 1", "Ayla")

    table.tools.table.set_darkness(100)  # Nacht: nur, wer im Licht steht
    assert table.bar() == (("Ayla",), 1, False)
    assert table.ring() is None

    tokens.move(ork, 150, 100)  # tritt in den Fackelschein
    assert table.bar() == (("Ork 1", "Ayla"), 1, True)
    assert table.ring() == ork


def test_effects_show_in_the_list_expire_and_survive_a_scene(
    table: Table, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ork = table.join("Ork 1", 18)
    ayla = table.join("Ayla", 10)
    table.tools.tokens.select(ork)
    monkeypatch.setattr(table.dm, "ask_effect", lambda _name: ("Gift", 2))
    table.panel.effect_action.trigger()
    assert "[Gift 2]" in table.panel.order_list.item(0).text()
    assert "Gift" not in table.panel.order_list.item(1).text()
    # Am Tisch: keine Effekte, nur Namen.
    assert table.bar()[0] == ("Ork 1", "Ayla")

    table.dm.scene_save_chosen.emit(str(tmp_path / "kampf.mcscene"))
    for _step in range(4):  # zwei Runden
        table.panel.next_action.trigger()
    assert "Gift" not in table.panel.order_list.item(0).text()
    assert "Abgelaufen: Gift (Ork 1)" in table.panel.expired_label.text()

    table.dm.scene_open_chosen.emit(str(tmp_path / "kampf.mcscene"))
    # Ganz wie gespeichert: Gift läuft bis Runde 3 (in Runde 1 für 2 Runden gesetzt).
    assert table.tools.effects.effects == (Effect(ork, "Gift", 3),)
    assert "[Gift 2]" in table.panel.order_list.item(0).text()
    assert ayla in {e.token_id for e in table.tools.initiative.state.entries}
