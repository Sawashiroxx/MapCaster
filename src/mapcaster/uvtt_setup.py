"""Universal-VTT-Karten öffnen (Teil der Composition Root wie ``app.py``).

Das Bild aus der Datei landet als eigene Bilddatei im Ordner ``importe``
neben den Einstellungen. Der Name enthält einen Fingerabdruck des Bildes:
Dieselbe Karte ergibt dieselbe Datei, und gespeicherte Szenen finden ihr
Bild auch nach einem Neustart wieder.
"""

import hashlib
import logging
import os
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from mapcaster.application.map_session import MapSession
from mapcaster.domain.token import Token
from mapcaster.domain.token_template import YELLOW
from mapcaster.persistence.uvtt_file import UvttMap, read_uvtt

if TYPE_CHECKING:
    from mapcaster.app import Workspace

logger = logging.getLogger(__name__)

IMPORT_FOLDER_NAME = "importe"
LIGHT_NAME = "Licht"
# So viele Zeichen des Fingerabdrucks reichen, damit sich Karten nicht verwechseln.
DIGEST_LENGTH = 12


def import_folder(tools: Workspace) -> Path:
    """Wohin die Bilder importierter Karten kommen."""
    if tools.autosave_file is not None:
        return tools.autosave_file.with_name(IMPORT_FOLDER_NAME)
    return Path(tempfile.gettempdir()) / "MapCaster" / IMPORT_FOLDER_NAME


def _store_image(uvtt: UvttMap, source: Path, folder: Path) -> Path:
    """Legt das Bild ab (nur, wenn es noch nicht da ist).

    Raises:
        OSError: Wenn nicht geschrieben werden kann.
    """
    digest = hashlib.sha256(uvtt.image).hexdigest()[:DIGEST_LENGTH]
    target = folder / f"{source.stem}-{digest}{uvtt.suffix}"
    if target.is_file() and target.stat().st_size == len(uvtt.image):
        return target
    folder.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".teil")
    partial.write_bytes(uvtt.image)
    os.replace(partial, target)
    return target


def _lights(uvtt: UvttMap) -> list[Token]:
    """Lichtquellen als versteckte Zeichen: Die Spieler sehen nur den Lichtschein."""
    return [
        Token(
            number,
            f"{LIGHT_NAME} {number}",
            light.x,
            light.y,
            0.5,
            YELLOW,
            hidden=True,
            light=light.reach,
        )
        for number, light in enumerate(uvtt.lights, start=1)
    ]


def open_uvtt(path: Path, session: MapSession, tools: Workspace) -> None:
    """Öffnet eine Universal-VTT-Karte samt Raster, Wänden, Türen und Lichtern.

    Raises:
        UvttError: Datei unlesbar oder ungültig.
        OSError: Bild konnte nicht abgelegt werden.
        MapLoadError: Bild ließ sich nicht laden; die alte Karte bleibt.
        WallError, TokenError: Wände oder Lichter passten nicht.
    """
    uvtt = read_uvtt(path)
    image = _store_image(uvtt, path, import_folder(tools))
    session.load_map(image)
    tools.table.set_grid(uvtt.cell_px, 0, 0)
    tools.walls.restore(uvtt.walls)
    tools.tokens.restore(_lights(uvtt))
    session.announce_ready()
    logger.info("Universal-VTT-Karte geöffnet: %s", path.name)
