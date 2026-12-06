"""Steckt den Welt-Baukasten zusammen (Teil der Composition Root wie ``app.py``).

Das Fenster meldet Dateiwünsche per Signal; hier werden sie mit der Datei
(``.mcworld``), dem Zeichner (PNG) und der Kartensitzung verbunden.

"Auf den Tisch" öffnet die Weltkarte wie jede andere Karte: komplett im
Nebel, ohne Raster. Die Gruppe ist eine Figur, die du verschiebst; "Alles
auf" zeigt die ganze Karte, wenn die Spieler eine gefunden haben.
"""

import logging
from pathlib import Path

from PySide6.QtCore import QObject, QTimer

from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.table_view import TableView
from mapcaster.application.travel_board import TravelBoard
from mapcaster.application.world_builder import WorldBuilder
from mapcaster.builder_setup import busy, table_map_path
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.travel import WorldGrid
from mapcaster.persistence.world_file import WorldFileError, load_world, save_world
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.hex_renderer import render_hex_map
from mapcaster.ui.world_window import WorldWindow

logger = logging.getLogger(__name__)

AUTOSAVE_NAME = "weltkarte.mcworld"
PREVIOUS_NAME = "weltkarte-verworfen.mcworld"
AUTOSAVE_DELAY_MS = 2000


class WorldAutosave(QObject):
    """Sichert die Weltkarte im Bau, damit ein Absturz nichts kostet.

    Wie beim Karten-Baukasten: nur solange es Ungespeichertes gibt;
    Verworfenes bleibt einmal als :data:`PREVIOUS_NAME` liegen.
    """

    def __init__(self, window: WorldWindow, builder: WorldBuilder, folder: Path) -> None:
        """Verbindet Fenster und Baukasten; ``folder`` ist der Ordner der Sicherung."""
        super().__init__(window)
        self._window = window
        self._builder = builder
        self._file = folder / AUTOSAVE_NAME
        self._previous = folder / PREVIOUS_NAME
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(AUTOSAVE_DELAY_MS)
        self._timer.timeout.connect(self.save_now)
        builder.add_listener(lambda _map: self._timer.start())
        window.discarding.connect(lambda: self._save(self._previous))
        window.settled.connect(self._clear)

    def save_now(self) -> None:
        """Sichert sofort, wenn es etwas Ungespeichertes gibt."""
        self._timer.stop()
        if self._window.is_dirty:
            self._save(self._file)

    def offer_restore(self) -> None:
        """Fragt, ob eine gesicherte Weltkarte von letztem Mal weitergebaut werden soll."""
        if not self._file.is_file():
            return
        try:
            hex_map = load_world(self._file)
        except WorldFileError:
            logger.exception("Gesicherte Weltkarte ist nicht lesbar.")
            self._set_aside()
            return
        if self._window.ask_yes_no(
            "Letzte Weltkarte", "Die letzte Weltkarte wurde nicht gespeichert. Weiterbauen?"
        ):
            self._builder.load(hex_map)
        else:
            self._set_aside()

    def _set_aside(self) -> None:
        try:
            self._file.replace(self._previous)
        except OSError:
            logger.exception("Gesicherte Weltkarte konnte nicht umbenannt werden.")

    def _save(self, path: Path) -> None:
        try:
            save_world(path, self._builder.hex_map)
        except WorldFileError:
            logger.exception("Weltkarte konnte nicht gesichert werden.")

    def _clear(self) -> None:
        self._timer.stop()
        try:
            self._file.unlink(missing_ok=True)
        except OSError:
            logger.exception("Alte Sicherung der Weltkarte konnte nicht entfernt werden.")


# Waben am Tisch: 48 px von der Mitte zur Spitze (gut 80 px breit).
TABLE_HEX_SIZE = 48.0
WORLD_IMAGE_NAME = "welt-karte.png"


def world_image_path() -> Path:
    """Wohin "Auf den Tisch" die Weltkarte schreibt (neben der Baukasten-Karte).

    Szenen kopieren Bilder aus diesem Ordner neben sich, weil er jedes Mal
    überschrieben wird.
    """
    return table_map_path().with_name(WORLD_IMAGE_NAME)


def create_world_window(session: MapSession, table: TableView, travel: TravelBoard) -> WorldWindow:
    """Welt-Baukasten mit Datei und "Auf den Tisch"."""
    builder = WorldBuilder()
    window = WorldWindow(builder)
    # Raster-Einstellung vor der Weltkarte; gilt wieder für die nächste andere Karte.
    grid_memory: list[bool] = []

    def after_world(battle_map: BattleMap) -> None:
        if grid_memory and battle_map.source != world_image_path():
            table.set_show_grid(grid_memory.pop())

    session.add_listener(after_world)

    def on_open(path: str) -> None:
        try:
            hex_map = load_world(Path(path))
        except WorldFileError as error:
            window.show_error(str(error))
            return
        builder.load(hex_map)
        window.mark_saved(path)

    def on_save(path: str) -> None:
        try:
            save_world(Path(path), builder.hex_map)
        except WorldFileError as error:
            window.show_error(str(error))
            return
        window.mark_saved(path)

    def on_export(path: str) -> None:
        with busy():
            saved = render_hex_map(builder.hex_map, TABLE_HEX_SIZE).save(path)
        if not saved:
            window.show_error(f"'{Path(path).name}' konnte nicht gespeichert werden.")

    def on_table() -> None:
        _put_on_table(builder, window, session, table=table, travel=travel, grid_memory=grid_memory)

    window.open_file_chosen.connect(on_open)
    window.save_file_chosen.connect(on_save)
    window.export_file_chosen.connect(on_export)
    window.show_on_table_requested.connect(on_table)
    return window


def _put_on_table(  # noqa: PLR0913 - alles, was "Auf den Tisch" berührt
    builder: WorldBuilder,
    window: WorldWindow,
    session: MapSession,
    *,
    table: TableView,
    travel: TravelBoard,
    grid_memory: list[bool],
) -> None:
    """Zeichnet die Weltkarte, öffnet sie als Karte und meldet das Wabenraster."""
    target = world_image_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        window.show_error(f"Karte konnte nicht vorbereitet werden: {error}")
        return
    # Vor dem Überschreiben: Liegt die alte Weltkarte gerade auf dem Tisch,
    # wird ihr Stand vorher gesichert.
    session.announce_change()
    with busy():
        saved = render_hex_map(builder.hex_map, TABLE_HEX_SIZE, grid=True).save(str(target))
    if not saved:
        window.show_error("Karte konnte nicht vorbereitet werden.")
        return
    # Nur beim ersten Mal merken: Bei Weltkarte nach Weltkarte ist das Raster schon aus.
    grid_before = grid_memory[0] if grid_memory else table.state.show_grid
    try:
        with busy():
            session.load_map(target)
    except MapLoadError as error:
        window.show_error(str(error))
        return
    # Waben statt Quadraten: Das Quadratraster bliebe nur im Weg. Die nächste
    # andere Karte zeigt es wieder wie vorher.
    table.set_show_grid(False)
    grid_memory[:] = [grid_before]
    # MapCaster weiß jetzt, wo die Waben liegen: Reiseweg in Tagen möglich.
    hex_map = builder.hex_map
    links = tuple(sorted(hex_map.links().items()))
    travel.set_world(WorldGrid(TABLE_HEX_SIZE, hex_map.columns, hex_map.rows, links))
    session.announce_ready()
    logger.info("Weltkarte auf dem Tisch (%dx%d).", builder.hex_map.columns, builder.hex_map.rows)


def connect_world_builder(
    dm_window: DmWindow,
    session: MapSession,
    table: TableView,
    travel: TravelBoard,
    autosave_folder: Path | None = None,
) -> None:
    """Öffnet den Welt-Baukasten über das Menü (ein Fenster, wird wiederverwendet)."""
    windows: list[WorldWindow] = []

    def open_world() -> None:
        autosave: WorldAutosave | None = None
        if not windows:
            window = create_world_window(session, table, travel)
            windows.append(window)
            if autosave_folder is not None:
                autosave = WorldAutosave(window, window.builder, autosave_folder)
        window = windows[0]
        window.show()
        window.raise_()
        window.activateWindow()
        if autosave is not None:
            autosave.offer_restore()

    def may_quit() -> bool:
        if not windows or not windows[0].isVisible():
            return True
        return windows[0].close()

    dm_window.world_requested.connect(open_world)
    dm_window.add_close_guard(may_quit)
