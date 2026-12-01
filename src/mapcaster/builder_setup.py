"""Steckt den Karten-Baukasten zusammen (Teil der Composition Root wie ``app.py``).

Das Baukasten-Fenster meldet Dateiwünsche nur per Signal. Hier werden sie
mit Persistenz (``.mcmap``), Zeichner (PNG) und der Kartensitzung verbunden.
"""

import logging
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from mapcaster.application.map_builder import MapBuilder
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.table_view import TableView
from mapcaster.application.wall_board import WallBoard, WallError
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.wall import walls_from_tile_map
from mapcaster.persistence.tile_map_file import TileMapFileError, load_tile_map, save_tile_map
from mapcaster.ui.builder_window import BuilderWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.sample_map import sample_map_path, sample_project_path
from mapcaster.ui.tile_renderer import render_tile_map

logger = logging.getLogger(__name__)

# Fertige Karten haben 100 px pro Feld: passt zur Standard-Feldgröße des Rasters.
EXPORT_CELL_PX = 100
TABLE_MAP_NAME = "baukasten-karte.png"


@contextmanager
def _busy() -> Iterator[None]:
    """Sanduhr, solange große Karten gezeichnet und gespeichert werden (gemessen bis ~1,5 s)."""
    QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        yield
    finally:
        QGuiApplication.restoreOverrideCursor()


def table_map_path() -> Path:
    """Wohin "Auf den Tisch" die Karte schreibt (wird jedes Mal überschrieben)."""
    return Path(tempfile.gettempdir()) / "MapCaster" / TABLE_MAP_NAME


def connect_builder(
    dm_window: DmWindow, session: MapSession, walls: WallBoard, table: TableView
) -> None:
    """Öffnet den Baukasten über das Menü des DM-Fensters (ein Fenster, wird wiederverwendet).

    Baukasten-Karten und die Beispielkarte bringen Wände und Feldgröße gleich mit.
    """
    windows: list[BuilderWindow] = []

    def sample_walls(battle_map: BattleMap) -> None:
        # Läuft nach dem Zuhörer aus app.py, der die Wände für die neue Karte leert.
        if battle_map.source.resolve() != sample_map_path().resolve():
            return
        table.set_grid(EXPORT_CELL_PX, 0, 0)
        try:
            tile_map = load_tile_map(sample_project_path())
        except TileMapFileError:
            logger.exception("Wände der Beispielkarte nicht lesbar.")
            return
        try:
            walls.restore(walls_from_tile_map(tile_map, EXPORT_CELL_PX))
        except WallError:
            logger.exception("Wände der Beispielkarte nicht übernommen.")

    session.add_listener(sample_walls)

    def open_builder() -> None:
        if not windows:
            windows.append(create_builder_window(session, MapBuilder(), walls, table))
        window = windows[0]
        window.show()
        window.raise_()
        window.activateWindow()

    def builder_may_quit() -> bool:
        # Ein offener Baukasten mit Änderungen fragt beim Beenden nach (über sein
        # eigenes Schließen). Ein schon geschlossener hat das bereits getan.
        if not windows or not windows[0].isVisible():
            return True
        return windows[0].close()

    dm_window.builder_requested.connect(open_builder)
    dm_window.add_close_guard(builder_may_quit)


def create_builder_window(
    session: MapSession, builder: MapBuilder, walls: WallBoard, table: TableView
) -> BuilderWindow:
    """Baukasten-Fenster mit Dateizugriff und "Auf den Tisch" (samt Wänden und Feldgröße)."""
    window = BuilderWindow(builder)

    def on_open(path: str) -> None:
        try:
            tile_map = load_tile_map(Path(path))
        except TileMapFileError as error:
            logger.warning("%s", error)
            window.show_error(str(error))
            return
        builder.load(tile_map)
        window.mark_saved()

    def on_save(path: str) -> None:
        try:
            save_tile_map(Path(path), builder.tile_map)
        except TileMapFileError as error:
            logger.warning("%s", error)
            window.show_error(str(error))
            return
        window.mark_saved()

    def on_export(path: str) -> None:
        with _busy():
            saved = render_tile_map(builder.tile_map, EXPORT_CELL_PX).save(path)
        if not saved:
            logger.warning("Bild konnte nicht gespeichert werden: %s", path)
            window.show_error(f"'{Path(path).name}' konnte nicht gespeichert werden.")

    def on_table() -> None:
        target = table_map_path()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            logger.warning("Ordner für die Baukasten-Karte fehlt: %s", error)
            window.show_error(f"Karte konnte nicht vorbereitet werden: {error}")
            return
        try:
            with _busy():
                # Ohne gemalte Türen: Auf dem Tisch kommen sie als Overlay (offen/zu).
                table_image = render_tile_map(builder.tile_map, EXPORT_CELL_PX, doors=False)
                if not table_image.save(str(target)):
                    window.show_error("Karte konnte nicht vorbereitet werden.")
                    return
                session.load_map(target)
                table.set_grid(EXPORT_CELL_PX, 0, 0)
                walls.restore(walls_from_tile_map(builder.tile_map, EXPORT_CELL_PX))
        except (MapLoadError, WallError) as error:
            window.show_error(str(error))
            return
        logger.info("Baukasten-Karte liegt auf dem Tisch: %s", target)

    window.open_file_chosen.connect(on_open)
    window.save_file_chosen.connect(on_save)
    window.export_file_chosen.connect(on_export)
    window.show_on_table_requested.connect(on_table)
    return window
