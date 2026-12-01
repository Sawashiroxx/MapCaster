"""4-Ecken-Entzerrung: wohin die Ecken des Bilds auf dem Bildschirm kommen.

Steht der Beamer schräg, wird sein Bild auf dem Tisch zum Trapez. Schiebt man
die Ecken des Bilds passend nach innen, ist es auf dem Tisch wieder ein
Rechteck. Positionen sind Anteile der Bildschirmbreite bzw. -höhe (0 bis 1).
"""

import math
from dataclasses import dataclass
from enum import IntEnum

Point = tuple[float, float]

# Weiter nach innen ergibt kein brauchbares Bild mehr.
MAX_INSET = 0.45
CORNER_COUNT = 4


class Corner(IntEnum):
    """Ecken im Uhrzeigersinn."""

    TOP_LEFT = 0
    TOP_RIGHT = 1
    BOTTOM_RIGHT = 2
    BOTTOM_LEFT = 3

    @property
    def label(self) -> str:
        """Anzeigename."""
        return ("Oben links", "Oben rechts", "Unten rechts", "Unten links")[self]


# Ecken ohne Entzerrung.
FULL_SCREEN: tuple[Point, ...] = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))


@dataclass(frozen=True, slots=True)
class Keystone:
    """Lage der vier Ecken.

    Attributes:
        corners: Oben links, oben rechts, unten rechts, unten links.
    """

    corners: tuple[Point, ...] = FULL_SCREEN

    def __post_init__(self) -> None:
        """Prüft die Ecken.

        Raises:
            ValueError: Nicht vier Ecken, zu weit innen, außerhalb oder kein
                gewölbtes Viereck (dann ließe sich das Bild nicht zeichnen).
        """
        if len(self.corners) != CORNER_COUNT:
            msg = "Es müssen vier Ecken sein."
            raise ValueError(msg)
        for (x, y), (full_x, full_y) in zip(self.corners, FULL_SCREEN, strict=True):
            inside = math.isfinite(x) and math.isfinite(y) and 0 <= x <= 1 and 0 <= y <= 1
            if not inside or abs(x - full_x) > MAX_INSET or abs(y - full_y) > MAX_INSET:
                msg = f"Ecke ({x}, {y}) ist außerhalb oder zu weit innen."
                raise ValueError(msg)
        if not _is_convex(self.corners):
            msg = "Die Ecken ergeben kein brauchbares Viereck."
            raise ValueError(msg)

    @property
    def is_active(self) -> bool:
        """Ob überhaupt entzerrt wird."""
        return self.corners != FULL_SCREEN

    def moved(self, corner: Corner, dx: float, dy: float) -> Keystone:
        """Verschiebt eine Ecke; am Rand bleibt sie stehen.

        Returns:
            Die neue Lage oder unverändert, wenn sie nicht möglich ist.
        """
        x, y = self.corners[corner]
        full_x, full_y = FULL_SCREEN[corner]
        target = (_limited(x + dx, full_x), _limited(y + dy, full_y))
        corners = tuple(target if i == corner else point for i, point in enumerate(self.corners))
        try:
            return Keystone(corners)
        except ValueError:
            return self


def _limited(value: float, full: float) -> float:
    low, high = (0.0, MAX_INSET) if full == 0 else (1.0 - MAX_INSET, 1.0)
    return min(high, max(low, value))


def _is_convex(corners: tuple[Point, ...]) -> bool:
    for index in range(CORNER_COUNT):
        ax, ay = corners[index]
        bx, by = corners[(index + 1) % CORNER_COUNT]
        cx, cy = corners[(index + 2) % CORNER_COUNT]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) <= 0:
            return False
    return True
