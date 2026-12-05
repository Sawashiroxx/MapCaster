"""Universal-VTT-Karten lesen (``.dd2vtt``, ``.uvtt``, ``.df2vtt``).

Dieses Format exportieren Dungeondraft, DungeonFog und viele Kartenzeichner.
Eine Datei enthält das Kartenbild (Base64), die Feldgröße, Wände
(``line_of_sight``), Türen (``portals``) und Lichter. Alle Lagen stehen in
Rasterfeldern; hier werden sie in Kartenpixel umgerechnet.
"""

import base64
import binascii
import itertools
import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mapcaster.domain.battle_map import VTT_MAP_SUFFIXES
from mapcaster.domain.grid import MAX_CELL_PX
from mapcaster.domain.token import MAX_SIGHT
from mapcaster.domain.wall import MIN_WALL_LENGTH, Wall

logger = logging.getLogger(__name__)

# Große Karten mit vielen Ebenen kommen auf gut 100 MB; mehr ist kein Kartenexport.
MAX_FILE_BYTES = 400 * 1024 * 1024
MAX_WALLS = 20_000
MAX_LIGHTS = 100
# Kleinere Felder lassen sich am Tisch nicht mehr treffen.
MIN_CELL_PX = 8.0

_IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
)


class UvttError(Exception):
    """Datei nicht lesbar oder keine Universal-VTT-Karte. Die Meldung ist für den Nutzer."""


@dataclass(frozen=True, slots=True)
class UvttLight:
    """Lichtquelle aus der Datei.

    Attributes:
        x: Mitte waagrecht (Kartenpixel).
        y: Mitte senkrecht (Kartenpixel).
        reach: Leuchtweite in Feldern.
    """

    x: float
    y: float
    reach: int


@dataclass(frozen=True, slots=True)
class UvttMap:
    """Inhalt einer Universal-VTT-Datei.

    Attributes:
        image: Das Kartenbild als Datei-Inhalt.
        suffix: Dateiendung des Bildes (``.png``, ``.jpg`` oder ``.webp``).
        cell_px: Kartenpixel pro Feld.
        walls: Wände und Türen in Kartenpixeln.
        lights: Lichtquellen.
    """

    image: bytes
    suffix: str
    cell_px: float
    walls: tuple[Wall, ...]
    lights: tuple[UvttLight, ...]


def is_uvtt_file(path: Path) -> bool:
    """Ob die Dateiendung zu einer Universal-VTT-Karte gehört."""
    return path.suffix.lower().lstrip(".") in VTT_MAP_SUFFIXES


def read_uvtt(path: Path) -> UvttMap:
    """Liest eine Universal-VTT-Karte.

    Raises:
        UvttError: Datei fehlt, ist zu groß, kein JSON oder hat ungültige Werte.
    """
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            msg = f"'{path.name}' ist größer als {MAX_FILE_BYTES // (1024 * 1024)} MB."
            raise UvttError(msg)
        # utf-8-sig: Manche Windows-Programme schreiben ein BOM an den Anfang.
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        msg = f"'{path.name}' lässt sich nicht lesen: {error}"
        raise UvttError(msg) from error
    try:
        uvtt = _from_dict(data)
    except (KeyError, IndexError, TypeError, ValueError, OverflowError, binascii.Error) as error:
        msg = f"'{path.name}' ist keine gültige Universal-VTT-Karte ({error})."
        raise UvttError(msg) from error
    logger.info(
        "Universal-VTT gelesen: %s (%d Wände/Türen, %d Lichter, %g px pro Feld)",
        path.name,
        len(uvtt.walls),
        len(uvtt.lights),
        uvtt.cell_px,
    )
    return uvtt


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        msg = f"Zahl erwartet, bekommen: {value!r}"
        raise TypeError(msg)
    number = float(value)
    if not math.isfinite(number):
        msg = f"Endliche Zahl erwartet, bekommen: {value!r}"
        raise ValueError(msg)
    return number


def _list(value: object, what: str) -> list[Any]:
    if not isinstance(value, list):
        msg = f"{what} müssen eine Liste sein."
        raise TypeError(msg)
    return value


def _image(encoded: object) -> tuple[bytes, str]:
    if not isinstance(encoded, str) or not encoded:
        msg = "Das Kartenbild fehlt."
        raise ValueError(msg)
    # Manche Programme schreiben "data:image/png;base64,..." davor.
    image = base64.b64decode(encoded.split(",", 1)[-1], validate=False)
    for signature, suffix in _IMAGE_SIGNATURES:
        if image.startswith(signature):
            return image, suffix
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return image, ".webp"
    msg = "Das Kartenbild ist weder PNG noch JPG noch WEBP."
    raise ValueError(msg)


# So nah (Anteil eines Felds) an einer Tür liegt eine Wand "unter" ihr.
DOOR_TOLERANCE_SHARE = 0.05


def _under(wall: Wall, door: Wall, tolerance: float) -> bool:
    """Ob die Wand ganz auf der Türstrecke liegt."""
    return (
        door.distance_to(wall.x0, wall.y0) <= tolerance
        and door.distance_to(wall.x1, wall.y1) <= tolerance
    )


def _from_dict(data: Any) -> UvttMap:
    if not isinstance(data, dict) or "resolution" not in data:
        msg = "Es fehlt die Angabe zur Auflösung."
        raise ValueError(msg)
    resolution = data["resolution"]
    cell = _number(resolution["pixels_per_grid"])
    if not MIN_CELL_PX <= cell <= MAX_CELL_PX:
        msg = f"{cell:g} Pixel pro Feld ist unplausibel."
        raise ValueError(msg)
    origin = resolution.get("map_origin", {"x": 0, "y": 0})
    origin_x, origin_y = _number(origin["x"]), _number(origin["y"])

    def point(item: Any) -> tuple[float, float]:
        return (_number(item["x"]) - origin_x) * cell, (_number(item["y"]) - origin_y) * cell

    walls: list[Wall] = []
    for key in ("line_of_sight", "objects_line_of_sight"):
        for line in _list(data.get(key, []), "Wände"):
            corners = [point(item) for item in _list(line, "Wandpunkte")]
            walls.extend(
                Wall(*start, *end)
                for start, end in itertools.pairwise(corners)
                if math.dist(start, end) >= MIN_WALL_LENGTH
            )
    doors: list[Wall] = []
    for portal in _list(data.get("portals", []), "Türen"):
        bounds = _list(portal["bounds"], "Türgrenzen")
        if len(bounds) < 2:  # noqa: PLR2004 - Anfang und Ende
            continue
        start, end = point(bounds[0]), point(bounds[-1])
        if math.dist(start, end) >= MIN_WALL_LENGTH:
            closed = portal.get("closed", True)
            doors.append(Wall(*start, *end, door=True, open=closed is False))
    # Manche Programme legen unter jede Tür noch eine Wand: Die hielte die
    # Sicht auch bei offener Tür auf.
    tolerance = cell * DOOR_TOLERANCE_SHARE
    walls = [wall for wall in walls if not any(_under(wall, door, tolerance) for door in doors)]
    walls.extend(doors)
    if len(walls) > MAX_WALLS:
        msg = f"Mehr als {MAX_WALLS} Wände."
        raise ValueError(msg)

    lights: list[UvttLight] = []
    for light in _list(data.get("lights", []), "Lichter")[:MAX_LIGHTS]:
        x, y = point(light["position"])
        reach = round(_number(light.get("range", 0)))
        if reach > 0:
            lights.append(UvttLight(x, y, min(reach, MAX_SIGHT)))
    image, suffix = _image(data.get("image"))
    return UvttMap(image, suffix, cell, tuple(walls), tuple(lights))
