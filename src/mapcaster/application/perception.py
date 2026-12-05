"""Fallen und Rätsel entdecken: Suchen mit Wurf und passive Wahrnehmung.

MapCaster deckt dabei nichts selbst auf. Es sagt dem DM nur, was eine Figur
finden könnte; aufdecken entscheidet der DM. So verrät ein falsch gesetzter
SG oder eine vergessene Wand den Spielern nichts.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token, TokenKind
from mapcaster.domain.wall import Wall, crosses

FINDABLE_KINDS = frozenset({TokenKind.TRAP, TokenKind.PUZZLE})


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Was eine Figur in Reichweite entdecken kann.

    Attributes:
        found: Versteckte Fallen und Rätsel mit SG bis zum Wurf, die nächsten zuerst.
        without_dc: Versteckte in Reichweite ohne SG: MapCaster kann sie nicht beurteilen.
    """

    found: tuple[Token, ...] = ()
    without_dc: tuple[Token, ...] = ()


def search(  # noqa: PLR0913 - ein Argument je Größe
    seeker: Token,
    tokens: Iterable[Token],
    walls: Sequence[Wall],
    grid: GridSpec,
    *,
    roll: int,
    radius_fields: float,
) -> SearchResult:
    """Sucht versteckte Fallen und Rätsel um eine Figur.

    In Reichweite ist, was höchstens ``radius_fields`` Felder vom Rand des
    Objekts entfernt liegt. Wände und geschlossene Türen dazwischen halten
    die Suche auf, wie die Sicht.

    Args:
        seeker: Die suchende Figur.
        tokens: Alle Objekte auf der Karte.
        walls: Alle Wände und Türen.
        grid: Raster der Karte (der Radius steht in Feldern).
        roll: Wurf oder passive Wahrnehmung.
        radius_fields: Reichweite in Feldern.
    """
    reach = radius_fields * grid.cell_px
    start = (seeker.x, seeker.y)
    blocking = [wall for wall in walls if wall.blocks_sight]
    found: list[Token] = []
    unknown: list[Token] = []
    for token in tokens:
        if token.token_id == seeker.token_id or not token.hidden:
            continue
        if token.kind not in FINDABLE_KINDS:
            continue
        if math.dist(start, _nearest_point(start, token, grid)) > reach:
            continue
        if any(crosses(wall, start, _near_side(start, token, grid)) for wall in blocking):
            continue
        if token.dc == 0:
            unknown.append(token)
        elif token.dc <= roll:
            found.append(token)

    def nearest(token: Token) -> float:
        return math.dist(start, _nearest_point(start, token, grid))

    return SearchResult(tuple(sorted(found, key=nearest)), tuple(sorted(unknown, key=nearest)))


# So weit vor der Mitte endet die Sichtlinie (Anteil des Wegs vom Rand zur Mitte).
NEAR_SIDE_SHARE = 0.9


def _nearest_point(start: tuple[float, float], token: Token, grid: GridSpec) -> tuple[float, float]:
    """Punkt des Objekts, der der Figur am nächsten ist (sie selbst, wenn sie darauf steht).

    Fallen sind Rechtecke (Breite ``size``, Länge ``area_length``), alles andere rund.
    """
    if token.kind is TokenKind.TRAP:
        half_x = token.radius(grid)
        half_y = token.area_length * grid.cell_px / 2
        return (
            min(max(start[0], token.x - half_x), token.x + half_x),
            min(max(start[1], token.y - half_y), token.y + half_y),
        )
    distance = math.dist(start, (token.x, token.y))
    radius = token.radius(grid)
    if distance <= radius:
        return start
    share = radius / distance
    return token.x + (start[0] - token.x) * share, token.y + (start[1] - token.y) * share


def _near_side(start: tuple[float, float], token: Token, grid: GridSpec) -> tuple[float, float]:
    """Punkt kurz hinter dem nächsten Rand des Objekts, auf der Seite der Figur.

    Ein Mechanismus sitzt oft genau auf einer Wand. Die Linie bis zur Mitte
    würde die Wand berühren, obwohl die Figur direkt davor steht.
    """
    edge_x, edge_y = _nearest_point(start, token, grid)
    keep = NEAR_SIDE_SHARE
    return token.x + (edge_x - token.x) * keep, token.y + (edge_y - token.y) * keep
