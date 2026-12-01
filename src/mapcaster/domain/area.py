"""Flächen für Zauber und Effekte und das Messen von Entfernungen.

Formen wie in D&D 5e: Kreis um einen Punkt, Kegel (am Ende so breit wie lang),
Linie (1 Feld breit) und Würfel (der Ursprung liegt mitten auf einer Seite).
Entfernungen zählen in Feldern; schräg kostet wie gerade (5e-Standardregel).

Alle Koordinaten sind Kartenpixel.
"""

import math
from dataclasses import dataclass
from enum import StrEnum

from mapcaster.domain.grid import GridSpec

FEET_PER_FIELD = 5
METERS_PER_FIELD = 1.5
CIRCLE_POINTS = 64

Point = tuple[float, float]


class AreaShape(StrEnum):
    """Form einer Fläche; ``MEASURE`` ist nur das Maßband."""

    MEASURE = "messen"
    CIRCLE = "kreis"
    CONE = "kegel"
    LINE = "linie"
    CUBE = "wuerfel"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return _LABELS[self]


_LABELS = {
    AreaShape.MEASURE: "Messen",
    AreaShape.CIRCLE: "Kreis",
    AreaShape.CONE: "Kegel",
    AreaShape.LINE: "Linie",
    AreaShape.CUBE: "Würfel",
}


@dataclass(frozen=True, slots=True)
class Area:
    """Eine gezogene Fläche.

    Attributes:
        shape: Form.
        x0: Ursprung waagrecht.
        y0: Ursprung senkrecht.
        x1: Ziel waagrecht (bestimmt Größe und Richtung).
        y1: Ziel senkrecht.
    """

    shape: AreaShape
    x0: float
    y0: float
    x1: float
    y1: float

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Keine endlichen Zahlen.
        """
        if not all(math.isfinite(v) for v in (self.x0, self.y0, self.x1, self.y1)):
            msg = "Flächenpunkte müssen endliche Zahlen sein."
            raise ValueError(msg)

    def fields(self, grid: GridSpec) -> int:
        """Größe in ganzen Feldern, beim Maßband die Entfernung."""
        dx, dy = self.x1 - self.x0, self.y1 - self.y0
        if self.shape is AreaShape.MEASURE:
            return round(max(abs(dx), abs(dy)) / grid.cell_px)
        return round(math.hypot(dx, dy) / grid.cell_px)

    def text(self, grid: GridSpec) -> str:
        """Beschriftung, z. B. "4 Felder, 20 Fuß (6 m)"."""
        fields = self.fields(grid)
        meters = f"{fields * METERS_PER_FIELD:g}".replace(".", ",")
        noun = "Feld" if fields == 1 else "Felder"
        return f"{fields} {noun}, {fields * FEET_PER_FIELD} Fuß ({meters} m)"

    def outline(self, grid: GridSpec) -> tuple[Point, ...]:
        """Umriss als Polygon; beim Maßband nur die zwei Enden.

        Die Größe ist auf ganze Felder gerundet. Leer, wenn nicht einmal ein
        halbes Feld gezogen wurde.
        """
        if self.shape is AreaShape.MEASURE:
            return (self.x0, self.y0), (self.x1, self.y1)
        size = self.fields(grid) * grid.cell_px
        if size <= 0:
            return ()
        if self.shape is AreaShape.CIRCLE:
            return tuple(
                self._point(
                    size * math.cos(2 * math.pi * i / CIRCLE_POINTS),
                    size * math.sin(2 * math.pi * i / CIRCLE_POINTS),
                )
                for i in range(CIRCLE_POINTS)
            )
        half = grid.cell_px / 2 if self.shape is AreaShape.LINE else size / 2
        start = 0.0 if self.shape is AreaShape.CONE else half
        corners = [(0.0, -start), (size, -half), (size, half)]
        if start > 0:
            corners.append((0.0, start))
        return tuple(self._point(along, across) for along, across in corners)

    def _point(self, along: float, across: float) -> Point:
        """Punkt ``along`` in Zugrichtung und ``across`` quer dazu vom Ursprung."""
        length = math.hypot(self.x1 - self.x0, self.y1 - self.y0)
        ux, uy = (self.x1 - self.x0) / length, (self.y1 - self.y0) / length
        return self.x0 + along * ux - across * uy, self.y0 + along * uy + across * ux


def snap_to_half_fields(x: float, y: float, grid: GridSpec) -> Point:
    """Nächste Feldmitte, Feldecke oder Seitenmitte."""
    half = grid.cell_px / 2

    def snap(value: float, offset: float) -> float:
        return round((value - offset) / half) * half + offset

    return snap(x, grid.offset_x), snap(y, grid.offset_y)
