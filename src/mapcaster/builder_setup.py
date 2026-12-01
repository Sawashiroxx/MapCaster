"""Steckt den Karten-Baukasten zusammen (Teil der Composition Root wie ``app.py``).

Das Baukasten-Fenster meldet Dateiwünsche nur per Signal. Hier werden sie
mit Persistenz (``.mcmap``), Zeichner (PNG) und der Kartensitzung verbunden.
"""

import logging
import tempfile
from pathlib import Path

from mapcaster.application.map_builder import MapBuilder
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.persistence.tile_map_file import TileMapFileError, load_tile_map, save_tile_map
from mapcaster.ui.builder_window import BuilderWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.tile_renderer import render_tile_map

logger = logging.getLogger(__name__)

# Fertige Karten haben 100 px pro Feld: passt zur Standard-Feldgröße des Rasters.
EXPORT_CELL_PX = 100
TABLE_MAP_NAME = "baukasten-karte.png"


def table_map_path() -> Path:
    """Wohin "Auf den Tisch" die Karte schreibt (wird jedes Mal überschrieben)."""
    return Path(tempfile.gettempdir()) / "MapCaster" / TABLE_MAP_NAME


def connect_builder(dm_window: DmWindow, session: MapSession) -> None:
    """Öffnet den Baukasten über das Menü des DM-Fensters (ein Fenster, wird wiederverwendet)."""
    windows: list[BuilderWindow] = []

    def open_builder() -> None:
        if not windows:
            windows.append(create_builder_window(session, MapBuilder()))
        window = windows[0]
        window.show()
        window.raise_()
        window.activateWindow()

    dm_window.builder_requested.connect(open_builder)


def create_builder_window(session: MapSession, builder: MapBuilder) -> BuilderWindow:
    """Baukasten-Fenster mit Dateizugriff und "Auf den Tisch"."""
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
        if not render_tile_map(builder.tile_map, EXPORT_CELL_PX).save(path):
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
        if not render_tile_map(builder.tile_map, EXPORT_CELL_PX).save(str(target)):
            window.show_error("Karte konnte nicht vorbereitet werden.")
            return
        try:
            session.load_map(target)
        except MapLoadError as error:
            window.show_error(str(error))
            return
        logger.info("Baukasten-Karte liegt auf dem Tisch: %s", target)

    window.open_file_chosen.connect(on_open)
    window.save_file_chosen.connect(on_save)
    window.export_file_chosen.connect(on_export)
    window.show_on_table_requested.connect(on_table)
    return window
