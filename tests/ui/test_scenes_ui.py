"""UI-Tests für Szenen: Speichern, Öffnen, Auto-Speichern, Fortsetzen nach Neustart."""

import os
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
from mapcaster.domain.version import Version
from mapcaster.persistence.scene_file import load_scene
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.dm_window import DmWindow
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
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp,
            service,
            self.session,
            _NoUpdates(),
            Workspace(fog=self.fog, table=self.table, autosave_file=autosave),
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
    assert not menu.isEnabled()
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
