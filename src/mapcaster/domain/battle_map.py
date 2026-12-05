"""Die Battlemap und wie sie in eine Fläche eingepasst wird.

Alles hier ist reine Rechnerei ohne Qt, damit es sich vollständig testen lässt.
"""

from dataclasses import dataclass
from pathlib import Path

# Dateiendungen, die MapCaster als Karte annimmt (klein geschrieben, ohne Punkt).
SUPPORTED_MAP_SUFFIXES: frozenset[str] = frozenset({"png", "jpg", "jpeg", "webp"})
# Universal VTT (Dungeondraft, DungeonFog ...): Bild samt Raster, Wänden, Türen, Lichtern.
VTT_MAP_SUFFIXES: frozenset[str] = frozenset({"dd2vtt", "uvtt", "df2vtt"})


@dataclass(frozen=True, slots=True)
class BattleMap:
    """Eine geladene Karte.

    Attributes:
        source: Pfad der Bilddatei.
        width: Breite des Bildes in Pixeln.
        height: Höhe des Bildes in Pixeln.
    """

    source: Path
    width: int
    height: int

    def __post_init__(self) -> None:
        """Prüft Größe und Dateiendung."""
        if self.width <= 0 or self.height <= 0:
            msg = f"Ungültige Kartengröße {self.width}x{self.height}."
            raise ValueError(msg)
        if not is_supported_map_file(self.source):
            msg = f"Dateityp von '{self.source.name}' wird nicht unterstützt."
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Rect:
    """Ein Rechteck in Pixeln (linke obere Ecke, Breite, Höhe)."""

    x: float
    y: float
    width: float
    height: float


def is_supported_map_file(path: Path) -> bool:
    """Prüft anhand der Dateiendung, ob die Datei als Karte infrage kommt.

    Args:
        path: Pfad der Datei.

    Returns:
        ``True`` für PNG, JPG/JPEG und WEBP (Groß-/Kleinschreibung egal).
    """
    return path.suffix.lower().lstrip(".") in SUPPORTED_MAP_SUFFIXES


def fit_into(content_width: float, content_height: float, area: Rect) -> Rect:
    """Passt einen Inhalt seitenverhältnistreu und mittig in eine Fläche ein.

    Der Inhalt wird so groß wie möglich, ohne über die Fläche hinauszuragen
    und ohne verzerrt zu werden. Der freie Rand verteilt sich gleichmäßig.

    Args:
        content_width: Breite des Inhalts (z. B. Kartenbild).
        content_height: Höhe des Inhalts.
        area: Verfügbare Fläche (z. B. Fenster).

    Returns:
        Das Zielrechteck innerhalb von ``area``.

    Raises:
        ValueError: Wenn eine Größe nicht positiv ist.
    """
    if content_width <= 0 or content_height <= 0:
        msg = "Inhaltsgröße muss positiv sein."
        raise ValueError(msg)
    if area.width <= 0 or area.height <= 0:
        msg = "Flächengröße muss positiv sein."
        raise ValueError(msg)

    scale = min(area.width / content_width, area.height / content_height)
    width = content_width * scale
    height = content_height * scale
    return Rect(
        x=area.x + (area.width - width) / 2,
        y=area.y + (area.height - height) / 2,
        width=width,
        height=height,
    )
