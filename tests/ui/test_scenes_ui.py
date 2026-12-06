"""UI-Tests für Szenen: Speichern, Öffnen, Auto-Speichern, Fortsetzen nach Neustart."""

import os
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster import scene_setup
from mapcaster.app import Workspace, start_ui
from mapcaster.application.fog_tools import FogEditor
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.table_view import TableView
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.scene import Scene
from mapcaster.domain.token import TokenKind
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.domain.version import Version
from mapcaster.domain.wall import Wall
from mapcaster.persistence.scene_file import load_scene, save_scene
from mapcaster.persistence.scene_history import MAX_ENTRIES
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.builder_window import BuilderWindow
from mapcaster.ui.dm_window import NO_HISTORY_TEXT, NO_RECENT_TEXT, DmWindow
from mapcaster.ui.qt_images import QtImageSizeReader


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


class Messages:
    """Fängt Rückfragen und Meldungen des DM-Fensters ab."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *, answer: bool = True) -> None:
        self.questions: list[str] = []
        self.errors: list[str] = []
        self.infos: list[str] = []

        def ask(_window: DmWindow, _title: str, text: str, _details: str = "") -> bool:
            self.questions.append(text)
            return answer

        monkeypatch.setattr(DmWindow, "ask_yes_no", ask)
        monkeypatch.setattr(DmWindow, "show_error", lambda _w, m: self.errors.append(m))
        monkeypatch.setattr(DmWindow, "show_info", lambda _w, m: self.infos.append(m))


class Table:
    """Ein Start von MapCaster mit eigener Autosave-Datei."""

    def __init__(self, qtbot: QtBot, qapp: QApplication, tmp_path: Path, autosave: Path) -> None:
        self.fog = FogEditor()
        self.table = TableView(40.0)
        self.session = MapSession(QtImageSizeReader())
        self.tools = Workspace(fog=self.fog, table=self.table, autosave_file=autosave)
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp,
            service,
            self.session,
            _NoUpdates(),
            self.tools,
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "gruft.png"
    image = QImage(300, 200, QImage.Format.Format_RGB32)
    image.fill(QColor("#3cb44a"))
    assert image.save(str(path))
    return path


@pytest.fixture(autouse=True)
def fast_autosave(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scene_setup, "AUTOSAVE_DELAY_MS", 50)
    monkeypatch.setattr(scene_setup, "RESTORE_QUESTION_DELAY_MS", 0)


def _play(table: Table, map_file: Path) -> None:
    table.dm.map_file_chosen.emit(str(map_file))
    table.fog.brush_at(150, 100)
    table.table.set_grid(60, 2, 3)
    table.table.set_show_grid(True)


def test_autosave_and_restore_after_restart(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    autosave = tmp_path / "config" / "zuletzt.mcscene"
    first = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.wait(20)
    assert messages.questions == []  # Noch nichts gesichert: keine Frage.

    _play(first, map_file)
    qtbot.waitUntil(autosave.is_file, timeout=2000)
    assert first.fog.fog is not None
    played_fog = first.fog.fog.cells

    second = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.waitUntil(lambda: second.session.current_map is not None, timeout=2000)

    assert "gruft.png" in messages.questions[0]
    assert second.fog.fog is not None
    assert second.fog.fog.cells == played_fog
    assert second.table.state.grid.cell_px == 60
    # Die Raster-Fläche zeigt die wiederhergestellten Werte.
    assert second.dm.grid_panel.cell_size.value() == 60
    assert second.dm.grid_panel.grid_action.isChecked()


def test_declined_restore_keeps_empty_table(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch, answer=False)
    autosave = tmp_path / "zuletzt.mcscene"
    first = Table(qtbot, qapp, tmp_path, autosave)
    _play(first, map_file)
    qtbot.waitUntil(autosave.is_file, timeout=2000)

    second = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.wait(50)

    assert second.session.current_map is None

    # Die nächste Karte überschreibt die Sicherung, nicht die abgelehnte Sitzung.
    qtbot.waitUntil((tmp_path / "abgelehnt.mcscene").is_file, timeout=2000)
    autosave.unlink()
    second.dm.restore_previous_requested.emit()
    assert second.session.current_map is not None
    assert second.session.current_map.source.name == map_file.name


def test_closing_saves_immediately(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    monkeypatch.setattr(scene_setup, "AUTOSAVE_DELAY_MS", 60_000)
    autosave = tmp_path / "zuletzt.mcscene"
    table = Table(qtbot, qapp, tmp_path, autosave)
    _play(table, map_file)
    assert not autosave.exists()

    table.dm.closed.emit()

    assert load_scene(autosave).grid.cell_px == 60


def test_save_and_open_scene_via_menu_signals(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    _play(table, map_file)
    scene_path = tmp_path / "abend.mcscene"

    table.dm.scene_save_chosen.emit(str(scene_path))
    table.fog.hide_all()
    table.table.set_grid(100, 0, 0)
    table.dm.scene_open_chosen.emit(str(scene_path))

    assert messages.errors == []
    assert table.fog.fog is not None
    assert table.fog.fog.revealed_fraction() > 0
    assert table.table.state.grid.cell_px == 60


class SaveDialog:
    """Ersetzt den Dateidialog von *Speichern unter*; zählt, wie oft er kam."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, answer: Path | None) -> None:
        self.asked = 0
        self.answer = answer

        def ask(_window: DmWindow) -> str | None:
            self.asked += 1
            return None if self.answer is None else str(self.answer)

        monkeypatch.setattr(DmWindow, "ask_scene_save_path", ask)


def test_ctrl_s_asks_once_then_saves_into_the_same_scene(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    scene_path = tmp_path / "abend.mcscene"
    dialog = SaveDialog(monkeypatch, scene_path)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    _play(table, map_file)

    table.dm.scene_save_requested.emit()
    assert dialog.asked == 1
    assert load_scene(scene_path).grid.cell_px == 60
    assert table.dm.windowTitle().endswith("abend")

    table.table.set_grid(80, 0, 0)
    table.dm.scene_save_requested.emit()

    assert dialog.asked == 1
    assert load_scene(scene_path).grid.cell_px == 80


def test_ctrl_s_saves_into_an_opened_scene_without_asking(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    dialog = SaveDialog(monkeypatch, None)
    first = tmp_path / "erste.mcscene"
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    _play(table, map_file)
    table.dm.scene_save_chosen.emit(str(first))
    table.dm.map_file_chosen.emit(str(map_file))
    table.dm.scene_open_chosen.emit(str(first))

    table.table.set_grid(90, 0, 0)
    table.dm.scene_save_requested.emit()

    assert dialog.asked == 0
    assert load_scene(first).grid.cell_px == 90


def test_ctrl_s_asks_again_after_a_new_map_or_a_restore(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    dialog = SaveDialog(monkeypatch, None)
    autosave = tmp_path / "zuletzt.mcscene"
    scene_path = tmp_path / "abend.mcscene"
    table = Table(qtbot, qapp, tmp_path, autosave)
    _play(table, map_file)
    table.dm.scene_save_chosen.emit(str(scene_path))
    saved = scene_path.read_bytes()

    # Neue Karte: Strg+S darf die alte Szene nicht überschreiben.
    table.dm.map_file_chosen.emit(str(map_file))
    table.dm.scene_save_requested.emit()
    assert dialog.asked == 1
    assert scene_path.read_bytes() == saved
    assert not table.dm.windowTitle().endswith("abend")

    # Abgebrochen: nichts gespeichert, kein Fehler.
    table.dm.scene_open_chosen.emit(str(scene_path))
    table.dm.closed.emit()
    table.dm.restore_last_requested.emit()
    table.dm.scene_save_requested.emit()
    assert dialog.asked == 2


def test_ctrl_s_without_map_reports_instead_of_asking(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages = Messages(monkeypatch)
    dialog = SaveDialog(monkeypatch, tmp_path / "leer.mcscene")
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")

    table.dm.scene_save_requested.emit()

    assert dialog.asked == 0
    assert "keine Karte" in messages.errors[-1]


def test_errors_are_shown_not_raised(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")

    table.dm.scene_save_chosen.emit(str(tmp_path / "leer.mcscene"))
    assert "keine Karte" in messages.errors[-1]

    broken = tmp_path / "kaputt.mcscene"
    broken.write_text("{", encoding="utf-8")
    table.dm.scene_open_chosen.emit(str(broken))
    assert "kaputt.mcscene" in messages.errors[-1]

    table.dm.restore_last_requested.emit()
    assert "noch keine gesicherte" in messages.infos[-1]

    _play(table, map_file)
    blocker = tmp_path / "datei"
    blocker.write_text("kein Ordner")
    table.dm.scene_save_chosen.emit(str(blocker / "abend.mcscene"))
    assert "nicht gespeichert" in messages.errors[-1]


def test_changed_map_is_reported(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    _play(table, map_file)
    scene_path = tmp_path / "abend.mcscene"
    table.dm.scene_save_chosen.emit(str(scene_path))
    bigger = QImage(600, 400, QImage.Format.Format_RGB32)
    bigger.fill(QColor("red"))
    assert bigger.save(str(map_file))

    table.dm.scene_open_chosen.emit(str(scene_path))

    assert "verändert" in messages.infos[-1]


def test_builder_map_is_copied_next_to_scene(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    # Die Testkarte gilt als Ausgabe des Baukastens ("Auf den Tisch").
    monkeypatch.setattr(scene_setup, "table_map_path", lambda: map_file)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    _play(table, map_file)
    scene_path = tmp_path / "szenen" / "abend.mcscene"

    table.dm.scene_save_chosen.emit(str(scene_path))

    copy = tmp_path / "szenen" / "abend-karte.png"
    assert copy.is_file()
    assert load_scene(scene_path).map_path == copy
    # Unveränderte Karte wird beim nächsten Speichern nicht erneut kopiert.
    stamp = copy.stat().st_mtime_ns
    os.utime(map_file, ns=(stamp - 10**9, stamp - 10**9))
    table.dm.scene_save_chosen.emit(str(scene_path))
    assert copy.stat().st_mtime_ns == stamp


@pytest.mark.parametrize("name", ["zuletzt-karte.png", "abgelehnt-karte.png"])
def test_autosaved_builder_map_is_copied_when_saving_a_scene(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, map_file: Path, name: str
) -> None:
    # So liegt die Karte nach "Letzte Sitzung fortsetzen" vor.
    autosave = tmp_path / "zuletzt.mcscene"
    autosaved_map = map_file.rename(tmp_path / name)
    table = Table(qtbot, qapp, tmp_path, autosave)
    _play(table, autosaved_map)
    scene_path = tmp_path / "szenen" / "gruft.mcscene"

    table.dm.scene_save_chosen.emit(str(scene_path))

    copy = tmp_path / "szenen" / "gruft-karte.png"
    before = copy.read_bytes()
    assert load_scene(scene_path).map_path == copy
    # Die nächste Baukasten-Karte überschreibt nur die Sicherung.
    autosaved_map.write_bytes(b"andere Karte")
    assert copy.read_bytes() == before


def test_broken_autosave_is_ignored_at_start(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages = Messages(monkeypatch)
    autosave = tmp_path / "zuletzt.mcscene"
    autosave.write_text("{", encoding="utf-8")

    table = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.wait(50)

    assert messages.questions == []
    assert table.session.current_map is None


def test_recent_scenes_in_the_menu(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    menu = table.dm.recent_menu
    assert [a.text() for a in menu.actions()] == [NO_RECENT_TEXT]
    assert not menu.actions()[0].isEnabled()
    _play(table, map_file)
    first, second = tmp_path / "Höhle & Co.mcscene", tmp_path / "Turm.mcscene"
    table.dm.scene_save_chosen.emit(str(first))
    table.dm.scene_save_chosen.emit(str(second))
    assert [a.text() for a in menu.actions()] == ["Turm", "Höhle && Co"]

    menu.actions()[1].trigger()
    assert [a.text() for a in menu.actions()] == ["Höhle && Co", "Turm"]
    assert messages.errors == []

    second.unlink()
    menu.actions()[1].trigger()
    assert [a.text() for a in menu.actions()] == ["Höhle && Co"]
    assert len(messages.errors) == 1
    # Auch nach einem Neustart noch da.
    saved = JsonSettingsRepository(tmp_path / "s.json").load()
    assert saved.recent_scenes == (str(first),)


# --- Frühere Stände ---------------------------------------------------------------


def _other_map(tmp_path: Path, name: str = "turm.png") -> Path:
    path = tmp_path / name
    image = QImage(300, 200, QImage.Format.Format_RGB32)
    image.fill(QColor("#aa3333"))
    assert image.save(str(path))
    return path


def _titles(table: Table) -> list[str]:
    actions = table.dm.history_menu.actions()
    return [a.text().split(" (")[0] for a in actions if a.isEnabled()]


def test_switching_maps_keeps_the_unsaved_session(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "cfg" / "zuletzt.mcscene")
    _play(table, map_file)
    assert table.fog.fog is not None
    played = table.fog.fog.snapshot()

    table.dm.map_file_chosen.emit(str(_other_map(tmp_path)))
    assert _titles(table) == ["gruft"]

    # Unberührte Karte wechseln: nichts Neues.
    table.dm.map_file_chosen.emit(str(map_file))
    assert _titles(table) == ["gruft"]

    table.dm.history_menu.actions()[0].trigger()
    assert table.fog.fog.snapshot() == played
    assert messages.errors == []
    # Neuer Start: steht noch im Menü.
    again = Table(qtbot, qapp, tmp_path, tmp_path / "cfg" / "zuletzt.mcscene")
    assert _titles(again) == ["gruft"]


def test_saved_scenes_are_not_kept_again_but_changes_are(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    other = _other_map(tmp_path)
    scene = tmp_path / "A.mcscene"
    _play(table, map_file)
    table.dm.scene_save_chosen.emit(str(scene))
    table.dm.map_file_chosen.emit(str(other))
    assert _titles(table) == []

    table.dm.scene_open_chosen.emit(str(scene))
    table.dm.map_file_chosen.emit(str(other))
    assert _titles(table) == []

    table.dm.scene_open_chosen.emit(str(scene))
    table.fog.brush_at(20, 20)
    table.dm.scene_open_chosen.emit(str(scene))  # dieselbe Szene neu: Änderung wäre weg
    assert _titles(table) == ["gruft"]


def test_a_restored_session_is_kept_even_without_changes(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    autosave = tmp_path / "zuletzt.mcscene"
    first = Table(qtbot, qapp, tmp_path, autosave)
    _play(first, map_file)
    first.dm.close()
    second = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.waitUntil(lambda: second.session.current_map is not None)

    second.dm.map_file_chosen.emit(str(_other_map(tmp_path)))

    assert _titles(second) == ["gruft"]


def test_builder_map_is_kept_with_its_own_picture(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    Messages(monkeypatch)
    temp_map = tmp_path / "temp" / "baukasten-karte.png"
    monkeypatch.setattr("mapcaster.builder_setup.table_map_path", lambda: temp_map)
    monkeypatch.setattr(scene_setup, "table_map_path", lambda: temp_map)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "cfg" / "zuletzt.mcscene")
    table.dm.builder_requested.emit()
    window = next(
        w for w in qapp.topLevelWidgets() if isinstance(w, BuilderWindow) and w.isVisible()
    )
    qtbot.addWidget(window)
    window.ask_yes_no = lambda *_a: True  # type: ignore[method-assign]
    window.show_on_table_requested.emit()
    old_picture = temp_map.read_bytes()
    table.fog.brush_at(150, 100)
    window.canvas.rect_drawn.emit(1, 1, 9, 9, False)

    window.show_on_table_requested.emit()

    (kept,) = (tmp_path / "cfg" / "fruehere-staende").glob("*.mcscene")
    copy = load_scene(kept).map_path
    assert copy.parent == kept.parent
    assert copy.read_bytes() == old_picture != temp_map.read_bytes()
    # Aus dem Stand weiterspielen: Die Sicherung hat wieder ihre eigene Kopie.
    table.dm.history_menu.actions()[0].trigger()
    qtbot.waitUntil((tmp_path / "cfg" / "zuletzt-karte.png").is_file)


def test_failed_keeping_and_autosaving_are_shown(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    _play(table, map_file)

    def refuse(*_args: object) -> None:
        raise OSError("Platte voll")

    monkeypatch.setattr(scene_setup, "save_scene", refuse)
    qtbot.waitUntil(lambda: len(messages.errors) == 1)
    assert "Platte voll" in messages.errors[0]
    table.fog.brush_at(10, 10)
    qtbot.wait(150)
    assert len(messages.errors) == 1  # nur einmal

    table.dm.map_file_chosen.emit(str(_other_map(tmp_path)))
    assert len(messages.errors) == 2
    table.dm.close()
    assert len(messages.errors) == 2


def test_unreadable_autosave_is_set_aside(
    qtbot: QtBot, qapp: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages = Messages(monkeypatch)
    autosave = tmp_path / "zuletzt.mcscene"
    autosave.write_text("kaputt", encoding="utf-8")
    Table(qtbot, qapp, tmp_path, autosave)

    qtbot.waitUntil(lambda: len(messages.errors) == 1)
    assert (tmp_path / "zuletzt.mcscene.kaputt").read_text(encoding="utf-8") == "kaputt"
    assert not autosave.exists()


def test_playing_right_after_loading_is_never_taken_for_untouched(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "zuletzt.mcscene")
    table.dm.map_file_chosen.emit(str(map_file))
    table.fog.brush_at(150, 100)
    qtbot.wait(100)

    table.dm.map_file_chosen.emit(str(_other_map(tmp_path)))

    assert _titles(table) == ["gruft"]


def test_untouched_builder_map_is_not_kept(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Messages(monkeypatch)
    temp_map = tmp_path / "temp" / "baukasten-karte.png"
    monkeypatch.setattr("mapcaster.builder_setup.table_map_path", lambda: temp_map)
    table = Table(qtbot, qapp, tmp_path, tmp_path / "cfg" / "zuletzt.mcscene")
    table.dm.builder_requested.emit()
    window = next(
        w for w in qapp.topLevelWidgets() if isinstance(w, BuilderWindow) and w.isVisible()
    )
    qtbot.addWidget(window)
    window.ask_yes_no = lambda *_a: True  # type: ignore[method-assign]
    window.canvas.rect_drawn.emit(1, 1, 9, 9, False)
    window.show_on_table_requested.emit()

    table.dm.map_file_chosen.emit(str(map_file))

    assert _titles(table) == []


def test_empty_history_explains_itself_and_declined_sessions_show_up(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages = Messages(monkeypatch, answer=False)
    autosave = tmp_path / "zuletzt.mcscene"
    first = Table(qtbot, qapp, tmp_path, autosave)
    assert [a.text() for a in first.dm.history_menu.actions()] == [NO_HISTORY_TEXT]
    _play(first, map_file)
    first.dm.close()

    second = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.waitUntil(lambda: len(messages.questions) == 1)

    qtbot.waitUntil(lambda: _titles(second) == ["gruft"])


def test_opening_the_oldest_state_does_not_throw_it_away(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Der älteste Stand wird beim Öffnen nicht als "zu alt" weggeräumt."""
    messages = Messages(monkeypatch)
    autosave = tmp_path / "cfg" / "zuletzt.mcscene"
    folder = scene_setup.history_folder(autosave)
    folder.mkdir(parents=True)
    start = datetime(2026, 1, 1, tzinfo=UTC).replace(tzinfo=None)
    for number in range(MAX_ENTRIES):
        stem = f"stand-{(start + timedelta(minutes=number)):%Y%m%d-%H%M%S-%f}-bau{number}"
        copy = folder / f"{stem}-karte.png"
        shutil.copy(map_file, copy)
        fog = FogLayer(300, 200)
        save_scene(
            folder / f"{stem}.mcscene",
            Scene(
                map_path=copy,
                map_size=(300, 200),
                grid=GridSpec(50),
                show_grid=False,
                true_scale=False,
                center=(150, 100),
                fog=fog.snapshot(),
                tokens=(),
                walls=(),
            ),
        )
    table = Table(qtbot, qapp, tmp_path, autosave)
    table.dm.map_file_chosen.emit(str(_other_map(tmp_path)))
    table.fog.brush_at(150, 100)  # ungesichert: wird beim Wechsel ein neuer Stand
    oldest = [a for a in table.dm.history_menu.actions() if a.isEnabled()][-1]
    oldest.trigger()
    assert not messages.errors
    assert (folder / f"{start:stand-%Y%m%d-%H%M%S-%f}-bau0.mcscene").is_file()
    assert (folder / f"{start:stand-%Y%m%d-%H%M%S-%f}-bau0-karte.png").is_file()


def test_autosave_keeps_figures_walls_and_darkness(
    qtbot: QtBot,
    qapp: QApplication,
    tmp_path: Path,
    map_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nicht nur Nebel und Raster: auch Figuren, Wände und Dunkelheit überleben einen Absturz."""
    Messages(monkeypatch)
    autosave = tmp_path / "config" / "zuletzt.mcscene"
    first = Table(qtbot, qapp, tmp_path, autosave)
    _play(first, map_file)
    qtbot.waitUntil(autosave.is_file, timeout=2000)

    def saved() -> Scene:
        return load_scene(autosave)

    tokens = first.tools.tokens
    ork = tokens.place(
        TokenTemplate("Ork 1", TokenKind.MONSTER, hidden=True, hp_max=15, dc=12), 100, 80
    )
    tokens.damage(ork.token_id, 6)
    qtbot.waitUntil(lambda: bool(saved().tokens) and saved().tokens[0].hp == 9, timeout=2000)
    first.tools.walls.restore(
        [Wall(10, 10, 200, 10), Wall(10, 10, 10, 150, door=True, secret=True)]
    )
    qtbot.waitUntil(lambda: len(saved().walls) == 2, timeout=2000)
    first.table.set_darkness(70)
    qtbot.waitUntil(lambda: saved().darkness == 70, timeout=2000)
    first.tools.initiative.set_score(ork.token_id, 14)
    qtbot.waitUntil(lambda: bool(saved().initiative.entries), timeout=2000)
    before = (tokens.tokens, first.tools.walls.walls)

    second = Table(qtbot, qapp, tmp_path, autosave)
    qtbot.waitUntil(lambda: second.session.current_map is not None, timeout=2000)
    assert (second.tools.tokens.tokens, second.tools.walls.walls) == before
    assert second.table.state.darkness == 70
    assert second.tools.initiative.state == first.tools.initiative.state
