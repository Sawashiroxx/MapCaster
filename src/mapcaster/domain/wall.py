"""Wände: Strecken auf der Karte, die die Sicht blockieren.

Bildkarten wissen nichts über ihre Wände; der DM zeichnet sie nach.
Baukasten-Karten liefern sie selbst: überall, wo ein offenes Feld an Fels
grenzt, plus eine Tür quer durch jedes Türfeld.

Alle Koordinaten sind Kartenpixel.
"""

import dataclasses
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
        locked: Ob die geschlossene Tür verschlossen ist (Schlüssel oder Rätsel nötig).
        secret: Ob es eine Geheimtür ist: Die Spieler sehen sie erst, wenn sie aufgeht.
    """

    x0: float
    y0: float
    x1: float
    y1: float
    door: bool = False
    open: bool = False
    locked: bool = False
    secret: bool = False

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Keine endlichen Zahlen, kürzer als :data:`MIN_WALL_LENGTH`,
                offen/verschlossen/geheim ohne Tür, offen und verschlossen
                oder offen und geheim zugleich.
        """
        if (self.open or self.locked or self.secret) and not self.door:
            msg = "Nur Türen können offen, verschlossen oder geheim sein."
            raise ValueError(msg)
        if self.open and self.secret:
            msg = "Eine offene Tür ist nicht mehr geheim."
            raise ValueError(msg)
        if self.open and self.locked:
            msg = "Eine offene Tür kann nicht verschlossen sein."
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


def crosses(wall: Wall, start: tuple[float, float], end: tuple[float, float]) -> bool:
    """Ob die Strecke von ``start`` nach ``end`` die Wand schneidet oder berührt."""

    def side(a: tuple[float, float], b: tuple[float, float], p: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

    first, last = (wall.x0, wall.y0), (wall.x1, wall.y1)
    # Grobe Prüfung zuerst: Sie entscheidet auch, wenn alles auf einer Linie liegt.
    for axis in (0, 1):
        if max(start[axis], end[axis]) < min(first[axis], last[axis]):
            return False
        if min(start[axis], end[axis]) > max(first[axis], last[axis]):
            return False
    return (
        side(first, last, start) * side(first, last, end) <= 0
        and side(start, end, first) * side(start, end, last) <= 0
    )


def project_onto(wall: Wall, x: float, y: float) -> tuple[float, float]:
    """Nächster Punkt auf der Wandstrecke."""
    dx, dy = wall.x1 - wall.x0, wall.y1 - wall.y0
    share = ((x - wall.x0) * dx + (y - wall.y0) * dy) / (dx * dx + dy * dy)
    share = min(1.0, max(0.0, share))
    return wall.x0 + share * dx, wall.y0 + share * dy


def cut_out(wall: Wall, door: Wall, tolerance: float) -> tuple[Wall, ...]:
    """Schneidet aus einer Wand die Lücke für eine Tür.

    Geschnitten wird nur, wenn die Tür auf der Wand liegt, also beide Türenden
    höchstens ``tolerance`` von der (verlängerten) Wandlinie entfernt sind.
    Reste, die kürzer als :data:`MIN_WALL_LENGTH` wären, fallen weg.

    Returns:
        Was von der Wand übrig bleibt; unverändert, wenn nichts zu schneiden ist.
    """
    length = wall.length
    ux, uy = (wall.x1 - wall.x0) / length, (wall.y1 - wall.y0) / length

    def along(x: float, y: float) -> float:
        return (x - wall.x0) * ux + (y - wall.y0) * uy

    def beside(x: float, y: float) -> float:
        return abs((x - wall.x0) * uy - (y - wall.y0) * ux)

    ends = ((door.x0, door.y0), (door.x1, door.y1))
    if any(beside(x, y) > tolerance for x, y in ends):
        return (wall,)
    start, end = sorted(along(x, y) for x, y in ends)
    start, end = max(0.0, start), min(length, end)
    if end - start < MIN_WALL_LENGTH:
        return (wall,)

    def piece(a: float, b: float) -> Wall:
        return dataclasses.replace(
            wall,
            x0=wall.x0 + a * ux,
            y0=wall.y0 + a * uy,
            x1=wall.x0 + b * ux,
            y1=wall.y0 + b * uy,
        )

    spans = ((0.0, start), (end, length))
    return tuple(piece(a, b) for a, b in spans if b - a >= MIN_WALL_LENGTH)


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
    walls.extend(_doors_from_tile_map(tile_map, cell_px))
    return tuple(walls)


def _doors_from_tile_map(tile_map: TileMap, cell_px: float) -> list[Wall]:
    """Türen quer durch die Türfelder; nebeneinanderliegende Türfelder sind eine Tür.

    Ein zwei Felder breiter Gang mit zwei Türfeldern bekommt so eine 2 Felder
    breite Tür, die beim Öffnen als Ganzes aufschwenkt.
    """
    doors = {cell for cell, prop in tile_map.props().items() if prop is Prop.DOOR}

    def standing(column: int, row: int) -> bool:
        # Weg führt waagrecht durch: Tür steht senkrecht.
        return tile_map.is_open(column - 1, row) and tile_map.is_open(column + 1, row)

    result: list[Wall] = []
    done: set[tuple[int, int]] = set()
    for column, row in sorted(doors):
        if (column, row) in done:
            continue
        vertical = standing(column, row)
        step = (0, 1) if vertical else (1, 0)
        run = [(column, row)]
        while True:
            nxt = (run[-1][0] + step[0], run[-1][1] + step[1])
            if nxt not in doors or nxt in done or standing(*nxt) != vertical:
                break
            run.append(nxt)
        done.update(run)
        if vertical:
            x = (column + 0.5) * cell_px
            result.append(Wall(x, row * cell_px, x, (run[-1][1] + 1) * cell_px, door=True))
        else:
            y = (row + 0.5) * cell_px
            result.append(Wall(column * cell_px, y, (run[-1][0] + 1) * cell_px, y, door=True))
    return result
