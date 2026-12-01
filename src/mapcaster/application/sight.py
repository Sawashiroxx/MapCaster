"""Was die Figuren sehen, um den Nebel um sie zu lichten."""

from collections.abc import Iterable, Sequence

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.domain.visibility import Point, visibility_polygon
from mapcaster.domain.wall import Wall

# Näher an einer Wand (Kartenpixel) steht eine Figur praktisch in ihr.
IN_WALL_DISTANCE = 0.5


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


def _in_wall(token: Token, walls: Sequence[Wall]) -> bool:
    return any(
        wall.blocks_sight and wall.distance_to(token.x, token.y) < IN_WALL_DISTANCE
        for wall in walls
    )
