"""Baukasten-Karten als Datei (``.mcmap``, JSON) speichern und laden."""

import json
import logging
from pathlib import Path

from mapcaster.domain.tile_map import TileMap, TileMapError
from mapcaster.persistence.atomic_file import write_text_atomic

logger = logging.getLogger(__name__)

SUFFIX = ".mcmap"


class TileMapFileError(Exception):
    """Datei nicht lesbar, nicht schreibbar oder kein gültiger Baukasten."""


def save_tile_map(path: Path, tile_map: TileMap) -> None:
    """Speichert die Karte als JSON (UTF-8).

    Raises:
        TileMapFileError: Wenn nicht geschrieben werden kann.
    """
    text = json.dumps(tile_map.to_dict(), indent=1, ensure_ascii=False) + "\n"
    try:
        write_text_atomic(path, text)
    except OSError as error:
        msg = f"'{path.name}' konnte nicht gespeichert werden: {error}"
        raise TileMapFileError(msg) from error
    logger.info("Baukasten gespeichert: %s", path)


def load_tile_map(path: Path) -> TileMap:
    """Lädt eine gespeicherte Karte.

    Raises:
        TileMapFileError: Datei fehlt, ist kein JSON oder kein gültiger Baukasten.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        tile_map = TileMap.from_dict(data)
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        RecursionError,
        TileMapError,
    ) as error:
        msg = f"'{path.name}' lässt sich nicht als Baukasten öffnen: {error}"
        raise TileMapFileError(msg) from error
    logger.info("Baukasten geladen: %s (%dx%d)", path, tile_map.columns, tile_map.rows)
    return tile_map
