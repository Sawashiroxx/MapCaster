"""Wände: Strecken auf der Karte, die später Sicht und Licht blockieren.

Bildkarten wissen nichts über ihre Wände; der DM zeichnet sie nach.
Baukasten-Karten liefern sie selbst: überall, wo ein offenes Feld an Fels
grenzt, plus eine Tür quer durch jedes Türfeld.

Alle Koordinaten sind Kartenpixel.
"""

import math
from dataclasses import dataclass

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.tile_map import Prop, TileMap

# Kürzere Strecken entstehen nur durch Verklicken.
MIN_WALL_LENGTH = 2.0


@dataclass(frozen=True, slots=True)
class Wall:
    """Eine Wandstrecke.

    Attributes:
        x0: Anfang waagrecht.
        y0: Anfang senkrecht.
        x1: Ende waagrecht.
        y1: Ende senkrecht.
        door: Ob es eine Tür ist.
        open: Ob die Tür offen steht (nur bei Türen); offene Türen lassen Sicht durch.
    """

    x0: float
    y0: float
    x1: float
    y1: float
    door: bool = False
    open: bool = False

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Keine endlichen Zahlen, kürzer als :data:`MIN_WALL_LENGTH`
                oder eine offene Wand, die keine Tür ist.
        """
        if self.open and not self.door:
            msg = "Nur Türen können offen sein."
            raise ValueError(msg)
        if not all(math.isfinite(v) for v in (self.x0, self.y0, self.x1, self.y1)):
            msg = "Wandpunkte müssen endliche Zahlen sein."
            raise ValueError(msg)
        if self.length < MIN_WALL_LENGTH:
            msg = f"Wand ist kürzer als {MIN_WALL_LENGTH:g} px."
            raise ValueError(msg)

    @property
    def blocks_sight(self) -> bool:
        """Ob die Strecke Sicht und Licht aufhält (alles außer offenen Türen)."""
        return not self.open

    @property
    def length(self) -> float:
        """Länge in Kartenpixeln."""
        return math.hypot(self.x1 - self.x0, self.y1 - self.y0)

    def distance_to(self, x: float, y: float) -> float:
        """Kürzester Abstand eines Punkts zur Strecke."""
        dx, dy = self.x1 - self.x0, self.y1 - self.y0
        share = ((x - self.x0) * dx + (y - self.y0) * dy) / (dx * dx + dy * dy)
        share = min(1.0, max(0.0, share))
        return math.hypot(x - (self.x0 + share * dx), y - (self.y0 + share * dy))


def snap_to_corner(x: float, y: float, grid: GridSpec) -> tuple[float, float]:
    """Nächste Kreuzung der Rasterlinien (Wände laufen meist auf den Linien)."""
    cell = grid.cell_px

    def snap(value: float, offset: float) -> float:
        return round((value - offset) / cell) * cell + offset

    return snap(x, grid.offset_x), snap(y, grid.offset_y)


def walls_from_tile_map(tile_map: TileMap, cell_px: float) -> tuple[Wall, ...]:
    """Wände einer Baukasten-Karte, gerade Stücke zu langen Strecken zusammengefasst.

    Args:
        tile_map: Die gebaute Karte.
        cell_px: Pixel pro Feld des fertigen Bilds.

    Returns:
        Erst alle Wände, dann die Türen.
    """
    walls: list[Wall] = []
    # Waagrechte Kanten: zwischen Zeile row-1 und row, durchgehend zusammenfassen.
    for row in range(tile_map.rows + 1):
        start: int | None = None
        for column in range(tile_map.columns + 1):
            above, below = tile_map.is_open(column, row - 1), tile_map.is_open(column, row)
            edge = column < tile_map.columns and above != below
            if edge and start is None:
                start = column
            elif not edge and start is not None:
                y = row * cell_px
                walls.append(Wall(start * cell_px, y, column * cell_px, y))
                start = None
    # Senkrechte Kanten: zwischen Spalte column-1 und column.
    for column in range(tile_map.columns + 1):
        start = None
        for row in range(tile_map.rows + 1):
            left, right = tile_map.is_open(column - 1, row), tile_map.is_open(column, row)
            edge = row < tile_map.rows and left != right
            if edge and start is None:
                start = row
            elif not edge and start is not None:
                walls.append(
                    Wall(column * cell_px, start * cell_px, column * cell_px, row * cell_px)
                )
                start = None
    for (column, row), prop in sorted(tile_map.props().items()):
        if prop is not Prop.DOOR:
            continue
        center_x, center_y = (column + 0.5) * cell_px, (row + 0.5) * cell_px
        if tile_map.is_open(column - 1, row) and tile_map.is_open(column + 1, row):
            # Weg führt waagrecht durch: Tür steht senkrecht.
            walls.append(Wall(center_x, row * cell_px, center_x, (row + 1) * cell_px, door=True))
        else:
            walls.append(
                Wall(column * cell_px, center_y, (column + 1) * cell_px, center_y, door=True)
            )
    return tuple(walls)
