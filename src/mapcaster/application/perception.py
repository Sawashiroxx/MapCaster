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
        distance = math.dist(start, (token.x, token.y))
        if distance > reach + token.radius(grid):
            continue
        if any(crosses(wall, start, _near_side(start, token, grid)) for wall in blocking):
            continue
        if token.dc == 0:
            unknown.append(token)
        elif token.dc <= roll:
            found.append(token)

    def nearest(token: Token) -> float:
        return math.dist(start, (token.x, token.y))

    return SearchResult(tuple(sorted(found, key=nearest)), tuple(sorted(unknown, key=nearest)))


# So weit vor der Mitte endet die Sichtlinie (Anteil des Radius).
NEAR_SIDE_SHARE = 0.9


def _near_side(start: tuple[float, float], token: Token, grid: GridSpec) -> tuple[float, float]:
    """Punkt kurz vor dem Objekt, auf der Seite der Figur.

    Ein Mechanismus sitzt oft genau auf einer Wand. Die Linie bis zur Mitte
    würde die Wand berühren, obwohl die Figur direkt davor steht.
    """
    distance = math.dist(start, (token.x, token.y))
    if distance == 0:
        return start
    back = min(token.radius(grid) * NEAR_SIDE_SHARE, distance) / distance
    return token.x + (start[0] - token.x) * back, token.y + (start[1] - token.y) * back
