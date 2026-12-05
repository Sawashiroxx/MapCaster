"""Steckt den Welt-Baukasten zusammen (Teil der Composition Root wie ``app.py``).

Das Fenster meldet Dateiwünsche per Signal; hier werden sie mit der Datei
(``.mcworld``), dem Zeichner (PNG) und der Kartensitzung verbunden.

"Auf den Tisch" öffnet die Weltkarte wie jede andere Karte: komplett im
Nebel, ohne Raster. Die Gruppe ist eine Figur, die du verschiebst; "Alles
auf" zeigt die ganze Karte, wenn die Spieler eine gefunden haben.
"""

import logging
from pathlib import Path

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
        window.mark_saved()

    def on_save(path: str) -> None:
        try:
            save_world(Path(path), builder.hex_map)
        except WorldFileError as error:
            window.show_error(str(error))
            return
        window.mark_saved()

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
    dm_window: DmWindow, session: MapSession, table: TableView, travel: TravelBoard
) -> None:
    """Öffnet den Welt-Baukasten über das Menü (ein Fenster, wird wiederverwendet)."""
    windows: list[WorldWindow] = []

    def open_world() -> None:
        if not windows:
            windows.append(create_world_window(session, table, travel))
        window = windows[0]
        window.show()
        window.raise_()
        window.activateWindow()

    def may_quit() -> bool:
        if not windows or not windows[0].isVisible():
            return True
        return windows[0].close()

    dm_window.world_requested.connect(open_world)
    dm_window.add_close_guard(may_quit)
