"""Was zu einem einzelnen Tisch-Bildschirm gehört (Beamer oder Fernseher im Tisch)."""

from dataclasses import dataclass

from mapcaster.domain.grid import check_pixels_per_inch
from mapcaster.domain.keystone import FULL_SCREEN, Keystone, Point

ROTATIONS: tuple[int, ...] = (0, 90, 180, 270)
MIN_BRIGHTNESS = 10
MAX_BRIGHTNESS = 100
# Rand je Seite in Zentimetern; mehr als ein halber Meter ist kein Rand mehr.
MAX_MARGIN_CM = 50.0
NO_MARGINS: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True, slots=True)
class DisplayProfile:
    """Einstellungen eines Geräts.

    Attributes:
        pixels_per_inch: Kalibrierung, ``None`` = noch nicht kalibriert.
        rotation: Drehung des Bilds im Uhrzeigersinn in Grad.
        brightness: Helligkeit in Prozent.
        corners: Lage der Ecken für die Entzerrung (siehe :class:`Keystone`).
        margins_cm: Schwarzer Rand oben, rechts, unten, links in Zentimetern.
    """

    pixels_per_inch: float | None = None
    rotation: int = 0
    brightness: int = MAX_BRIGHTNESS
    corners: tuple[Point, ...] = FULL_SCREEN
    margins_cm: tuple[float, ...] = NO_MARGINS

    def __post_init__(self) -> None:
        """Prüft die Werte (sie können aus einer bearbeiteten Datei kommen).

        Raises:
            TypeError: Falscher Typ.
            ValueError: Wert außerhalb des erlaubten Bereichs.
        """
        ppi = self.pixels_per_inch
        if ppi is not None:
            if isinstance(ppi, bool) or not isinstance(ppi, int | float):
                msg = "pixels_per_inch muss eine Zahl oder null sein."
                raise TypeError(msg)
            check_pixels_per_inch(ppi)
        for name, value in (("rotation", self.rotation), ("brightness", self.brightness)):
            if isinstance(value, bool) or not isinstance(value, int):
                msg = f"{name} muss eine ganze Zahl sein."
                raise TypeError(msg)
        if self.rotation not in ROTATIONS:
            msg = f"rotation muss einer von {ROTATIONS} sein."
            raise ValueError(msg)
        if not MIN_BRIGHTNESS <= self.brightness <= MAX_BRIGHTNESS:
            msg = f"brightness muss zwischen {MIN_BRIGHTNESS} und {MAX_BRIGHTNESS} liegen."
            raise ValueError(msg)
        # Aus JSON kommen Listen; Keystone prüft die Lage.
        object.__setattr__(self, "corners", _points(self.corners))
        Keystone(self.corners)
        object.__setattr__(self, "margins_cm", _margins(self.margins_cm))

    @property
    def keystone(self) -> Keystone:
        """Die Entzerrung."""
        return Keystone(self.corners)


def _margins(margins: object) -> tuple[float, ...]:
    if not isinstance(margins, list | tuple) or len(margins) != len(NO_MARGINS):
        msg = "margins_cm muss vier Zahlen haben (oben, rechts, unten, links)."
        raise TypeError(msg)
    for value in margins:
        if isinstance(value, bool) or not isinstance(value, int | float):
            msg = "margins_cm darf nur Zahlen enthalten."
            raise TypeError(msg)
        if not 0 <= value <= MAX_MARGIN_CM:
            msg = f"Ein Rand muss zwischen 0 und {MAX_MARGIN_CM:g} cm liegen."
            raise ValueError(msg)
    return tuple(float(value) for value in margins)


def _points(corners: object) -> tuple[Point, ...]:
    if not isinstance(corners, list | tuple):
        msg = "corners muss eine Liste sein."
        raise TypeError(msg)
    points: list[Point] = []
    for corner in corners:
        x, y = corner
        for value in (x, y):
            if isinstance(value, bool) or not isinstance(value, int | float):
                msg = "corners darf nur Zahlen enthalten."
                raise TypeError(msg)
        points.append((float(x), float(y)))
    return tuple(points)
