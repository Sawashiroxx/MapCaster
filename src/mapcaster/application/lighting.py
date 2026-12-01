"""Welche Flächen die Lichtquellen auf der Karte ausleuchten."""

from collections.abc import Iterable
from dataclasses import dataclass

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token
from mapcaster.domain.visibility import Point, visibility_polygon
from mapcaster.domain.wall import Wall


@dataclass(frozen=True, slots=True)
class Light:
    """Ein Lichtschein.

    Attributes:
        x: Mitte waagrecht (Kartenpixel).
        y: Mitte senkrecht.
        radius: Wie weit das Licht reicht (Kartenpixel).
        outline: Ausgeleuchtete Fläche; Wände werfen Schatten.
    """

    x: float
    y: float
    radius: float
    outline: tuple[Point, ...]


class LightPlan:
    """Berechnet die Lichter und merkt sich, was sich nicht geändert hat.

    Wird eine Figur mit Fackel gezogen, muss so nur ihr Licht neu gerechnet
    werden, nicht alle anderen.
    """

    def __init__(self) -> None:
        """Startet ohne Wände."""
        self._walls: tuple[Wall, ...] = ()
        self._known: dict[tuple[float, float, float], Light] = {}

    def lights(
        self, tokens: Iterable[Token], walls: tuple[Wall, ...], grid: GridSpec
    ) -> tuple[Light, ...]:
        """Alle Lichter der Figuren, die welche tragen."""
        if walls != self._walls:
            self._walls = walls
            self._known.clear()
        wanted = [(t.x, t.y, t.light * grid.cell_px) for t in tokens if t.light > 0 and t.acts]
        self._known = {key: self._known.get(key) or self._shine(*key) for key in wanted}
        return tuple(self._known.values())

    def _shine(self, x: float, y: float, radius: float) -> Light:
        return Light(x, y, radius, visibility_polygon(x, y, self._walls, radius))
