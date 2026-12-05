"""Weltkarten als Datei (``.mcworld``, JSON) speichern und laden."""

import json
import logging
from pathlib import Path

from mapcaster.domain.hex_map import HexMap, HexMapError
from mapcaster.persistence.atomic_file import write_text_atomic
from mapcaster.persistence.link_paths import loaded_link, stored_link

logger = logging.getLogger(__name__)

SUFFIX = ".mcworld"


class WorldFileError(Exception):
    """Datei nicht lesbar, nicht schreibbar oder keine gültige Weltkarte."""


def save_world(path: Path, hex_map: HexMap) -> None:
    """Speichert die Weltkarte als JSON (UTF-8).

    Raises:
        WorldFileError: Wenn nicht geschrieben werden kann.
    """
    stored = hex_map.copy()
    for (column, row), link in stored.links().items():
        stored.set_link(column, row, stored_link(link, path.parent))
    text = json.dumps(stored.to_dict(), indent=1, ensure_ascii=False) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(path, text)
    except (OSError, ValueError) as error:
        msg = f"'{path.name}' konnte nicht gespeichert werden: {error}"
        raise WorldFileError(msg) from error
    logger.info("Weltkarte gespeichert: %s", path)


def load_world(path: Path) -> HexMap:
    """Lädt eine gespeicherte Weltkarte.

    Raises:
        WorldFileError: Datei fehlt, ist kein JSON oder keine gültige Weltkarte.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        hex_map = HexMap.from_dict(data)
        for (column, row), link in hex_map.links().items():
            hex_map.set_link(column, row, loaded_link(link, path.parent))
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        RecursionError,
        HexMapError,
    ) as error:
        msg = f"'{path.name}' lässt sich nicht als Weltkarte öffnen: {error}"
        raise WorldFileError(msg) from error
    logger.info("Weltkarte geladen: %s (%dx%d)", path, hex_map.columns, hex_map.rows)
    return hex_map
