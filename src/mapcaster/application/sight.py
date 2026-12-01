"""Was die Figuren sehen, um den Nebel um sie zu lichten."""

import dataclasses
import itertools
import math
from collections.abc import Iterable, Sequence

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.domain.visibility import Point, visibility_polygon
from mapcaster.domain.wall import Wall, crosses

# Näher an einer Wand (Kartenpixel) steht eine Figur praktisch in ihr.
IN_WALL_DISTANCE = 0.5
# Mehr Stellen auf einem Weg werden nicht gerechnet.
MAX_SPOTS = 80


def seen_areas(
    tokens: Iterable[Token], walls: Sequence[Wall], grid: GridSpec
) -> list[tuple[Point, ...]]:
    """Sichtflächen aller Figuren mit Sichtweite.

    Eine Figur genau auf einer Wand oder geschlossenen Tür sieht nichts: Von
    dort wären beide Seiten sichtbar, also auch die, auf der sie nicht ist.

    Args:
        tokens: Alle Figuren; ohne Sichtweite zählen sie nicht.
        walls: Alle Wände und Türen.
        grid: Raster, denn die Sichtweite steht in Feldern.

    Returns:
        Je sehender Figur ein Polygon in Kartenpixeln.
    """
    return [
        visibility_polygon(token.x, token.y, walls, token.sight * grid.cell_px)
        for token in tokens
        if token.sight > 0 and token.acts and not _in_wall(token, walls)
    ]


def seen_on_the_way(
    token: Token, path: Sequence[Point], walls: Sequence[Wall], grid: GridSpec
) -> list[tuple[Point, ...]]:
    """Sichtflächen unterwegs, alle halbe Felder eine.

    Führt der Weg durch eine Wand oder geschlossene Tür, hat der DM die Figur
    nur hinübergehoben: Dann zählt der Weg nicht.

    Args:
        token: Die gezogene Figur.
        path: Stellen vom Start bis zum Ziel.
        walls: Alle Wände und Türen.
        grid: Raster der Karte.
    """
    blocking = [wall for wall in walls if wall.blocks_sight]
    steps = list(itertools.pairwise(path))
    if any(crosses(wall, start, end) for start, end in steps for wall in blocking):
        return []
    spots = _spread(path, max(1.0, grid.cell_px / 2))
    return seen_areas([dataclasses.replace(token, x=x, y=y) for x, y in spots], walls, grid)


def _spread(path: Sequence[Point], distance: float) -> list[Point]:
    """Stellen auf dem Weg mit gleichem Abstand, höchstens :data:`MAX_SPOTS`."""
    lengths = [math.dist(a, b) for a, b in itertools.pairwise(path)]
    distance = max(distance, sum(lengths) / MAX_SPOTS)
    spots: list[Point] = []
    ahead = 0.0
    for (start, end), length in zip(itertools.pairwise(path), lengths, strict=True):
        while ahead < length:
            share = ahead / length
            spots.append(
                (start[0] + (end[0] - start[0]) * share, start[1] + (end[1] - start[1]) * share)
            )
            ahead += distance
        ahead -= length
    return spots


def _in_wall(token: Token, walls: Sequence[Wall]) -> bool:
    return any(
        wall.blocks_sight and wall.distance_to(token.x, token.y) < IN_WALL_DISTANCE
        for wall in walls
    )
