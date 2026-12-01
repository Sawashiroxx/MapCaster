"""Steckt Szenen zusammen (Teil der Composition Root wie ``app.py``).

- *Datei → Szene speichern/öffnen*: ``.mcscene``-Dateien.
- Auto-Speichern: Nach jeder Änderung wird der Stand kurz verzögert in
  ``zuletzt.mcscene`` gesichert, beim Schließen sofort.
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
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer

from mapcaster.application.map_session import MapSession
from mapcaster.application.scenes import SceneError, SceneKeeper
from mapcaster.application.settings_service import SettingsService
from mapcaster.builder_setup import table_map_path
from mapcaster.domain.scene import Scene
from mapcaster.persistence.scene_file import SceneFileError, load_scene, save_scene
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


def _is_builder_output(path: Path) -> bool:
    return path.resolve().parent == table_map_path().parent.resolve()


def _map_copy_path(scene_path: Path, suffix: str) -> Path:
    return scene_path.with_name(f"{scene_path.stem}-karte{suffix}")


def _is_own_copy(source: Path, autosave_file: Path | None) -> bool:
    """Ob die Karte eine Kopie der automatischen Sicherung oder der abgelehnten Sitzung ist."""
    if autosave_file is None:
        return False
    scene_files = (autosave_file, autosave_file.with_name(PREVIOUS_FILE_NAME))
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
        self._timer = QTimer(dm_window)
        self._timer.setSingleShot(True)
        self._timer.setInterval(AUTOSAVE_DELAY_MS)
        self._timer.timeout.connect(self.autosave_now)
        dm_window.scene_save_chosen.connect(lambda path: self.save_to(Path(path)))
        dm_window.scene_open_chosen.connect(lambda path: self.open_chosen(Path(path)))
        dm_window.restore_last_requested.connect(self.restore_last)
        dm_window.restore_previous_requested.connect(self.restore_previous)
        dm_window.closed.connect(self.autosave_now)
        dm_window.show_recent_scenes(service.current.recent_scenes)

    @property
    def autosave_pending(self) -> bool:
        """Ob eine Sicherung geplant, aber noch nicht geschrieben ist."""
        return self._timer.isActive()

    def schedule_autosave(self, *_changed: object) -> None:
        """Nach einer Änderung: Sichern planen (startet die Wartezeit neu)."""
        self._timer.start()

    def autosave_now(self) -> None:
        """Sichert sofort. Fehler landen im Log, stören aber das Spiel nicht."""
        self._timer.stop()
        scene = self._keeper.capture()
        if scene is None or self._autosave_file is None:
            return
        try:
            file = self._autosave_file
            save_scene(file, keep_map_with_scene(scene, file, file))
        except SceneFileError, OSError:
            logger.exception("Automatisches Sichern fehlgeschlagen.")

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
        self._remember(path)
        return True

    def open_chosen(self, path: Path) -> bool:
        """Öffnet eine Szene, die der DM gewählt hat, und merkt sie sich."""
        opened = self.open_file(path)
        if opened:
            self._remember(path)
        elif not path.is_file():
            self._service.forget_recent_scene(str(path.absolute()))
            self._window.show_recent_scenes(self._service.current.recent_scenes)
        return opened

    def _remember(self, path: Path) -> None:
        self._service.add_recent_scene(str(path.absolute()))
        self._window.show_recent_scenes(self._service.current.recent_scenes)

    def open_file(self, path: Path) -> bool:
        """Öffnet eine Szene; bei Fehlern bleibt alles, wie es war."""
        try:
            scene = load_scene(path)
            fog_restored = self._keeper.apply(scene)
        except (SceneFileError, SceneError) as error:
            logger.warning("Szene nicht geöffnet: %s", error)
            self._window.show_error(str(error))
            return False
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
        return self.open_file(self._autosave_file)

    def restore_previous(self) -> bool:
        """Lädt die Sitzung, die beim Start nicht fortgesetzt wurde (Menü)."""
        if self._previous_file is None or not self._previous_file.is_file():
            self._window.show_info("Es gibt keine abgelehnte Sitzung.")
            return False
        return self.open_file(self._previous_file)

    @property
    def _previous_file(self) -> Path | None:
        if self._autosave_file is None:
            return None
        return self._autosave_file.with_name(PREVIOUS_FILE_NAME)

    def _keep_declined(self, scene: Scene) -> None:
        """Hebt eine abgelehnte Sitzung auf, bevor die nächste Karte sie überschreibt."""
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
            logger.exception("Gesicherte Sitzung ist nicht lesbar, wird ignoriert.")
            return
        wanted = self._window.ask_yes_no(
            "Letzte Sitzung",
            f"Mit der letzten Sitzung weitermachen?\n\nKarte: {scene.map_path.name}",
        )
        if wanted and self.open_file(self._autosave_file):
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
    keeper = SceneKeeper(session, tools.fog, tools.table, tools.tokens, tools.walls)
    controller = SceneController(dm_window, keeper, service, tools.autosave_file)
    if tools.autosave_file is None:
        return controller
    session.add_listener(controller.schedule_autosave)
    tools.fog.add_listener(controller.schedule_autosave)
    tools.table.add_listener(controller.schedule_autosave)
    tools.tokens.add_listener(controller.schedule_autosave)
    tools.walls.add_listener(controller.schedule_autosave)
    QTimer.singleShot(RESTORE_QUESTION_DELAY_MS, controller.offer_restore)
    return controller
