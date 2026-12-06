"""Steckt Szenen zusammen (Teil der Composition Root wie ``app.py``).

- *Datei → Szene speichern/öffnen*: ``.mcscene``-Dateien. Strg+S schreibt in die
  offene Szene, *Speichern unter* fragt nach einer neuen Datei.
- Auto-Speichern: Nach jeder Änderung wird der Stand kurz verzögert in
  ``zuletzt.mcscene`` gesichert, beim Schließen sofort.
- Vor jedem Kartenwechsel geht ein Stand, der sonst verloren wäre, in den
  Ordner ``fruehere-staende`` (*Datei → Wiederherstellen → Frühere Stände*).
- Beim Start: Gibt es eine gesicherte Sitzung, fragt MapCaster, ob sie
  fortgesetzt werden soll.

Karten aus dem Baukasten ("Auf den Tisch") liegen im Temp-Ordner und werden
jedes Mal überschrieben. Deshalb kopiert das Speichern solche Karten
neben die Szene. Dasselbe gilt für die Kopie der automatischen Sicherung:
Auch sie wird von der nächsten Baukasten-Karte überschrieben.
"""

import dataclasses
import filecmp
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer

from mapcaster.application.map_session import MapSession
from mapcaster.application.scenes import SceneError, SceneKeeper
from mapcaster.application.settings_service import SettingsService
from mapcaster.builder_setup import table_map_path
from mapcaster.domain.scene import Scene
from mapcaster.persistence.scene_file import SceneFileError, load_scene, save_scene
from mapcaster.persistence.scene_history import SceneHistory
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace

logger = logging.getLogger(__name__)

# Nach der letzten Änderung so lange warten, dann sichern. Beim Malen mit dem
# Pinsel kommen viele Änderungen pro Sekunde; gesichert wird erst danach.
AUTOSAVE_DELAY_MS = 2000
# Nach dem Start kurz warten, damit das Fenster steht, bevor gefragt wird.
RESTORE_QUESTION_DELAY_MS = 300
# Beim Start abgelehnte Sitzung, liegt neben der automatischen Sicherung.
PREVIOUS_FILE_NAME = "abgelehnt.mcscene"
# Gesicherte Weltkarte, während ein Ort von ihr offen ist.
RETURN_FILE_NAME = "weltkarte-rueckweg.mcscene"
HISTORY_FOLDER_NAME = "fruehere-staende"
# Endung für eine Sicherung, die sich nicht lesen ließ.
BROKEN_SUFFIX = ".kaputt"


def history_folder(autosave_file: Path) -> Path:
    """Ordner der früheren Stände, neben der automatischen Sicherung."""
    return autosave_file.with_name(HISTORY_FOLDER_NAME)


def _is_builder_output(path: Path) -> bool:
    return path.resolve().parent == table_map_path().parent.resolve()


def _map_copy_path(scene_path: Path, suffix: str) -> Path:
    return scene_path.with_name(f"{scene_path.stem}-karte{suffix}")


def _is_own_copy(source: Path, autosave_file: Path | None) -> bool:
    """Ob die Karte eine Kopie ist, die MapCaster später selbst überschreibt.

    Das sind die Kopien der automatischen Sicherung, der abgelehnten Sitzung
    und der gesicherten Weltkarte.
    """
    if autosave_file is None:
        return False
    scene_files = (
        autosave_file,
        autosave_file.with_name(PREVIOUS_FILE_NAME),
        autosave_file.with_name(RETURN_FILE_NAME),
    )
    if source.parent == history_folder(autosave_file).resolve():
        return True
    return any(source == _map_copy_path(f, source.suffix).resolve() for f in scene_files)


def keep_map_with_scene(scene: Scene, scene_path: Path, autosave_file: Path | None = None) -> Scene:
    """Kopiert eine Karte, die später überschrieben wird, neben die Szene.

    Das sind Baukasten-Karten ("Auf den Tisch") und die Kartenkopien der
    automatischen Sicherung und der abgelehnten Sitzung.

    Args:
        scene: Die Szene, die gespeichert werden soll.
        scene_path: Wohin sie gespeichert wird.
        autosave_file: Datei der automatischen Sicherung, falls es eine gibt.

    Returns:
        Die Szene mit dem Pfad der Kopie, oder unverändert bei anderen Karten.
    """
    source = scene.map_path.resolve()
    if not _is_own_copy(source, autosave_file) and not _is_builder_output(source):
        return scene
    copy = _map_copy_path(scene_path, scene.map_path.suffix)
    if source == copy.resolve():
        return scene
    # Inhalt vergleichen, nicht nur das Datum: Unter diesem Namen kann schon
    # eine andere, neuere Karte liegen.
    if not copy.is_file() or not filecmp.cmp(source, copy):
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(scene.map_path, copy)
    return dataclasses.replace(scene, map_path=copy)


class SceneController:
    """Speichern, Öffnen, Auto-Speichern und Fortsetzen von Szenen."""

    def __init__(
        self,
        dm_window: DmWindow,
        keeper: SceneKeeper,
        service: SettingsService,
        autosave_file: Path | None,
    ) -> None:
        """Verbindet das Menü des DM-Fensters.

        Args:
            dm_window: Meldet die Wünsche des DM.
            keeper: Holt und setzt den Stand der Sitzung.
            service: Merkt sich die zuletzt benutzten Szenen.
            autosave_file: Datei für das automatische Sichern; ``None`` = aus.
        """
        self._window = dm_window
        self._service = service
        self._keeper = keeper
        self._autosave_file = autosave_file
        self._history = (
            None if autosave_file is None else SceneHistory(history_folder(autosave_file))
        )
        # Stand, der schon in einer Datei des DM steht oder unberührt ist.
        self._safe: Scene | None = None
        # Ort der Weltkarte, der gerade offen ist.
        self._visited: Path | None = None
        # Zuletzt beiseitegelegt, damit nichts doppelt landet.
        self._kept: Scene | None = None
        self._opening = False
        # Datei, die gerade geöffnet wird: Das Aufräumen alter Stände lässt sie stehen.
        self._opening_file: Path | None = None
        self._warned = False
        # Szenendatei des DM, in die Strg+S speichert; ``None``: erst fragen.
        self._file: Path | None = None
        self._timer = QTimer(dm_window)
        self._timer.setSingleShot(True)
        self._timer.setInterval(AUTOSAVE_DELAY_MS)
        self._timer.timeout.connect(self.autosave_now)
        dm_window.scene_save_requested.connect(self.save_current)
        dm_window.scene_save_chosen.connect(lambda path: self.save_to(Path(path)))
        dm_window.scene_open_chosen.connect(lambda path: self.open_chosen(Path(path)))
        dm_window.restore_last_requested.connect(self.restore_last)
        dm_window.restore_previous_requested.connect(self.restore_previous)
        dm_window.closed.connect(self.autosave_at_exit)
        dm_window.history_chosen.connect(lambda path: self.open_unsaved(Path(path)))
        dm_window.show_recent_scenes(service.current.recent_scenes)
        self._show_history()

    @property
    def autosave_pending(self) -> bool:
        """Ob eine Sicherung geplant, aber noch nicht geschrieben ist."""
        return self._timer.isActive()

    def schedule_autosave(self, *_changed: object) -> None:
        """Nach einer Änderung: Sichern planen (startet die Wartezeit neu)."""
        self._timer.start()

    def autosave_now(self) -> None:
        """Sichert sofort. Klappt es nicht, erfährt der DM das einmal."""
        error = self._autosave()
        if error is not None and not self._warned:
            self._warned = True
            self._window.show_error(
                f"Das automatische Sichern klappt nicht:\n{error}\n\n"
                "Bitte die Szene selbst speichern (Strg+S)."
            )

    def autosave_at_exit(self) -> None:
        """Sichert beim Beenden, ohne das Schließen mit einer Meldung aufzuhalten."""
        self._autosave()

    def _autosave(self) -> Exception | None:
        self._timer.stop()
        scene = self._keeper.capture()
        if scene is None or self._autosave_file is None:
            return None
        try:
            file = self._autosave_file
            save_scene(file, keep_map_with_scene(scene, file, file))
        except (SceneFileError, OSError) as error:
            logger.exception("Automatisches Sichern fehlgeschlagen.")
            return error
        return None

    def keep_before_change(self) -> None:
        """Vor einem Kartenwechsel: legt den Stand beiseite, wenn er sonst verloren wäre."""
        scene = self._keeper.capture()
        if scene is None or scene in (self._safe, self._kept):
            return
        error = self._put_into_history(scene)
        if error is not None:
            self._window.show_error(f"Der bisherige Stand konnte nicht gesichert werden:\n{error}")

    def _put_into_history(self, scene: Scene) -> Exception | None:
        if self._history is None:
            return None
        try:
            path = self._history.new_path(scene.map_path, datetime.now())
            save_scene(path, keep_map_with_scene(scene, path, self._autosave_file))
        except (SceneFileError, OSError) as error:
            logger.exception("Stand nicht beiseitegelegt.")
            return error
        self._kept = scene
        self._history.prune(scene.map_path, self._opening_file)
        self._show_history()
        return None

    def on_map_changed(self, *_map: object) -> None:
        """Nach einem Kartenwechsel: Eine frisch geöffnete Karte ist noch unberührt."""
        if not self._opening:
            self._visited = None
            # Neue Karte: Strg+S darf keine fremde Szene überschreiben.
            self._set_file(None)
            self._mark_safe()

    def _mark_safe(self) -> None:
        self._safe = self._keeper.capture()

    def _show_history(self) -> None:
        if self._history is not None:
            self._window.show_history(
                [
                    (f"{entry.map_name} ({entry.saved_at:%d.%m., %H:%M})", str(entry.path))
                    for entry in self._history.entries()
                ]
            )

    def _set_file(self, path: Path | None) -> None:
        self._file = path
        self._window.show_scene_file(None if path is None else str(path))

    def save_current(self) -> bool:
        """Strg+S: in die offene Szene speichern; ohne Szenendatei erst fragen."""
        if self._keeper.capture() is None:
            self._window.show_error("Es ist keine Karte geöffnet, die gespeichert werden kann.")
            return False
        path = self._file
        if path is None:
            chosen = self._window.ask_scene_save_path()
            if chosen is None:
                return False
            path = Path(chosen)
        return self.save_to(path)

    def save_to(self, path: Path) -> bool:
        """Speichert die Szene in eine Datei, die der DM gewählt hat."""
        scene = self._keeper.capture()
        if scene is None:
            self._window.show_error("Es ist keine Karte geöffnet, die gespeichert werden kann.")
            return False
        try:
            save_scene(path, keep_map_with_scene(scene, path, self._autosave_file))
        except (SceneFileError, OSError) as error:
            logger.warning("Szene nicht gespeichert: %s", error)
            self._window.show_error(f"Die Szene wurde nicht gespeichert.\n\n{error}")
            return False
        logger.info("Szene gespeichert: %s", path)
        self._safe = scene
        self._set_file(path)
        self._remember(path)
        return True

    def open_chosen(self, path: Path) -> bool:
        """Öffnet eine Szene, die der DM gewählt hat, und merkt sie sich."""
        opened = self.open_file(path)
        if opened:
            self._visited = None
            self._mark_safe()
            self._set_file(path)
            self._remember(path)
        elif not path.is_file():
            self._service.forget_recent_scene(str(path.absolute()))
            self._window.show_recent_scenes(self._service.current.recent_scenes)
        return opened

    def visit(self, target: Path, return_file: Path) -> bool:
        """Sichert den jetzigen Stand nach ``return_file`` und öffnet ``target``.

        Für Orte auf der Weltkarte: Nebel und Reiseweg der Weltkarte bleiben
        erhalten, bis der DM zurückkehrt.
        """
        scene = self._keeper.capture()
        if scene is None:
            return False
        if not target.is_file():
            self._window.show_error(f"Die verknüpfte Szene fehlt:\n{target}")
            return False
        self._keep_old_return(return_file)
        try:
            save_scene(return_file, keep_map_with_scene(scene, return_file, self._autosave_file))
        except (SceneFileError, OSError) as error:
            self._window.show_error(f"Die Weltkarte konnte nicht gesichert werden:\n{error}")
            return False
        # Gesichert: Vor dem Kartenwechsel muss nichts mehr beiseitegelegt werden.
        self._safe = scene
        opened = self.open_chosen(target)
        if opened:
            self._visited = target
        return opened

    def _keep_old_return(self, return_file: Path) -> None:
        """Ein noch offener Rückweg (Ort in einem Ort) kommt unter die früheren Stände."""
        if not return_file.is_file():
            return
        try:
            old = load_scene(return_file)
        except SceneFileError:
            logger.exception("Alter Rückweg zur Weltkarte ist nicht lesbar.")
            return
        self._put_into_history(old)

    def come_back(self, return_file: Path) -> bool:
        """Zurück zur gesicherten Weltkarte.

        Hat sich im Ort etwas getan (Nebel, Figuren ...), fragt MapCaster, ob es
        in die Szene des Ortes soll. Sonst öffnet der nächste Besuch wieder den
        alten Stand; der neue liegt dann nur unter den früheren Ständen.
        """
        visited = self._visited
        scene = self._keeper.capture()
        if (
            visited is not None
            and scene is not None
            and scene != self._safe
            and self._window.ask_yes_no(
                "Ort speichern",
                f"Was sich in „{visited.stem}“ getan hat (Nebel, Figuren …), in dessen "
                "Szene speichern?\n\nNein: Beim nächsten Besuch ist alles wie vorher; "
                "der jetzige Stand liegt dann nur unter „Frühere Stände“.",
            )
            and not self.save_to(visited)
        ):
            return False
        opened = self.open_unsaved(return_file)
        if opened:
            self._visited = None
        return opened

    def _remember(self, path: Path) -> None:
        self._service.add_recent_scene(str(path.absolute()))
        self._window.show_recent_scenes(self._service.current.recent_scenes)

    def open_unsaved(self, path: Path) -> bool:
        """Öffnet einen Stand, der in keiner Datei des DM steht."""
        opened = self.open_file(path)
        if opened:
            self._safe = None
            # Sicherungen sind keine Datei des DM: Strg+S fragt nach einer.
            self._set_file(None)
        return opened

    def open_file(self, path: Path) -> bool:
        """Öffnet eine Szene; bei Fehlern bleibt alles, wie es war."""
        self._opening = True
        self._opening_file = path
        try:
            scene = load_scene(path)
            fog_restored = self._keeper.apply(scene)
        except (SceneFileError, SceneError) as error:
            logger.warning("Szene nicht geöffnet: %s", error)
            self._window.show_error(str(error))
            return False
        finally:
            self._opening = False
            self._opening_file = None
        if not fog_restored:
            self._window.show_info(
                "Die Karte hat sich seit dem Speichern verändert.\n"
                "Raster und Ausschnitt sind wiederhergestellt, der Nebel ist wieder ganz zu."
            )
        return True

    def restore_last(self) -> bool:
        """Lädt die automatisch gesicherte Sitzung (Menü)."""
        if self._autosave_file is None or not self._autosave_file.is_file():
            self._window.show_info("Es gibt noch keine gesicherte Sitzung.")
            return False
        return self.open_unsaved(self._autosave_file)

    def restore_previous(self) -> bool:
        """Lädt die Sitzung, die beim Start nicht fortgesetzt wurde (Menü)."""
        if self._previous_file is None or not self._previous_file.is_file():
            self._window.show_info("Es gibt keine abgelehnte Sitzung.")
            return False
        return self.open_unsaved(self._previous_file)

    @property
    def _previous_file(self) -> Path | None:
        if self._autosave_file is None:
            return None
        return self._autosave_file.with_name(PREVIOUS_FILE_NAME)

    def _set_broken_aside(self, file: Path) -> None:
        """Eine unlesbare Sicherung aufheben, bevor die nächste sie überschreibt."""
        try:
            file.replace(file.with_name(file.name + BROKEN_SUFFIX))
        except OSError:
            logger.exception("Unlesbare Sicherung konnte nicht umbenannt werden.")
        self._window.show_error(
            "Die gesicherte letzte Sitzung ist nicht lesbar.\n"
            "Vielleicht hilft ein Stand unter Datei → Frühere Stände."
        )

    def _keep_declined(self, scene: Scene) -> None:
        """Hebt eine abgelehnte Sitzung auf, bevor die nächste Karte sie überschreibt."""
        self._put_into_history(scene)
        previous = self._previous_file
        if previous is None:
            return
        try:
            save_scene(previous, keep_map_with_scene(scene, previous, self._autosave_file))
        except SceneFileError, OSError:
            logger.exception("Abgelehnte Sitzung konnte nicht aufgehoben werden.")

    def offer_restore(self) -> None:
        """Fragt beim Start, ob die gesicherte letzte Sitzung weitergehen soll.

        Ist schon eine Karte offen (z. B. per Doppelklick), wird nicht gefragt.
        """
        if self._autosave_file is None or not self._autosave_file.is_file():
            return
        if self._keeper.capture() is not None:
            return
        try:
            scene = load_scene(self._autosave_file)
        except SceneFileError:
            logger.exception("Gesicherte Sitzung ist nicht lesbar.")
            self._set_broken_aside(self._autosave_file)
            return
        wanted = self._window.ask_yes_no(
            "Letzte Sitzung",
            f"Mit der letzten Sitzung weitermachen?\n\nKarte: {scene.map_path.name}",
        )
        if wanted and self.open_unsaved(self._autosave_file):
            return
        # Abgelehnt oder nicht zu öffnen (z. B. Karte fehlt): aufheben, bevor die
        # nächste Karte die Sicherung überschreibt.
        self._keep_declined(scene)


def connect_scenes(
    dm_window: DmWindow, session: MapSession, tools: Workspace, service: SettingsService
) -> SceneController:
    """Richtet Szenen ein. Ohne ``tools.autosave_file`` gibt es kein Auto-Speichern.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    keeper = SceneKeeper(
        session,
        tools.fog,
        tools.table,
        tools.tokens,
        tools.walls,
        initiative=tools.initiative,
        notices=tools.notices,
        travel=tools.travel,
        effects=tools.effects,
    )
    controller = SceneController(dm_window, keeper, service, tools.autosave_file)
    # Nach den Zuhörern, die Nebel, Figuren und Wände der neuen Karte setzen.
    # Auch ohne Auto-Speichern: Eine neue Karte löst Strg+S von der alten Szene.
    session.add_listener(controller.on_map_changed)
    session.add_ready_listener(controller.on_map_changed)
    if tools.autosave_file is None:
        return controller
    session.add_before_change(controller.keep_before_change)
    session.add_listener(controller.schedule_autosave)
    tools.fog.add_listener(controller.schedule_autosave)
    tools.table.add_listener(controller.schedule_autosave)
    tools.tokens.add_listener(controller.schedule_autosave)
    tools.walls.add_listener(controller.schedule_autosave)
    tools.initiative.add_listener(controller.schedule_autosave)
    tools.notices.add_listener(controller.schedule_autosave)
    tools.travel.add_listener(controller.schedule_autosave)
    tools.effects.add_listener(controller.schedule_autosave)
    QTimer.singleShot(RESTORE_QUESTION_DELAY_MS, controller.offer_restore)
    return controller
