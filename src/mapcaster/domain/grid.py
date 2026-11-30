"""Raster über der Karte und Beamer-Kalibrierung (Pixel pro Zoll).

Ein Feld des Rasters soll auf dem Tisch genau 1 Zoll (2,54 cm) groß sein.
Dafür braucht es zwei Zahlen:

* Wie viele **Kartenpixel** ein Feld hat (steht meist beim Kartenbild dabei,
  z. B. 70 oder 140 px).
* Wie viele **Beamerpixel** auf dem Tisch 1 Zoll messen. Das misst der DM
  einmal mit dem Lineal (Kalibrierung).

Daraus folgt der Maßstab: ``Beamerpixel pro Zoll / Kartenpixel pro Feld``.
"""

import math
from dataclasses import dataclass

MM_PER_INCH = 25.4
MIN_CELL_PX = 5.0
MAX_CELL_PX = 2000.0
# Grenzen für Pixel pro Zoll auf dem Tisch. Darunter oder darüber ist die
# Messung sicher falsch (z. B. cm und mm verwechselt).
MIN_PIXELS_PER_INCH = 5.0
MAX_PIXELS_PER_INCH = 2000.0


@dataclass(frozen=True, slots=True)
class GridSpec:
    """Raster einer Karte in Kartenpixeln.

    Attributes:
        cell_px: Kantenlänge eines Feldes.
        offset_x: Verschiebung des Rasters nach rechts (beliebig, wirkt modulo Feldgröße).
        offset_y: Verschiebung des Rasters nach unten.
    """

    cell_px: float
    offset_x: float = 0.0
    offset_y: float = 0.0

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Feldgröße außerhalb des erlaubten Bereichs oder ungültige Zahl.
        """
        if not all(math.isfinite(v) for v in (self.cell_px, self.offset_x, self.offset_y)):
            msg = "Rasterwerte müssen endliche Zahlen sein."
            raise ValueError(msg)
        if not MIN_CELL_PX <= self.cell_px <= MAX_CELL_PX:
            msg = f"Feldgröße muss zwischen {MIN_CELL_PX:g} und {MAX_CELL_PX:g} px liegen."
            raise ValueError(msg)

    def vertical_lines(self, map_width: float) -> list[float]:
        """x-Positionen der senkrechten Linien innerhalb der Karte (0 bis Breite)."""
        return _line_positions(self.offset_x, self.cell_px, map_width)

    def horizontal_lines(self, map_height: float) -> list[float]:
        """y-Positionen der waagrechten Linien innerhalb der Karte (0 bis Höhe)."""
        return _line_positions(self.offset_y, self.cell_px, map_height)


def _line_positions(offset: float, cell: float, length: float) -> list[float]:
    position = offset % cell
    lines: list[float] = []
    while position <= length:
        lines.append(position)
        position += cell
    return lines


def pixels_per_inch(line_px: float, measured_cm: float) -> float:
    """Rechnet die Lineal-Messung der Kalibrierlinie in Beamerpixel pro Zoll um.

    Args:
        line_px: Länge der projizierten Linie in Beamerpixeln.
        measured_cm: Auf dem Tisch gemessene Länge in Zentimetern.

    Returns:
        Beamerpixel pro Zoll auf dem Tisch.

    Raises:
        ValueError: Werte nicht positiv oder Ergebnis unplausibel.
    """
    if line_px <= 0 or measured_cm <= 0:
        msg = "Linienlänge und Messung müssen positiv sein."
        raise ValueError(msg)
    result = line_px / (measured_cm * 10 / MM_PER_INCH)
    check_pixels_per_inch(result)
    return result


def check_pixels_per_inch(value: float) -> None:
    """Prüft, ob ein Wert für Pixel pro Zoll plausibel ist.

    Raises:
        ValueError: Wert außerhalb von :data:`MIN_PIXELS_PER_INCH` bis
            :data:`MAX_PIXELS_PER_INCH`.
    """
    if not MIN_PIXELS_PER_INCH <= value <= MAX_PIXELS_PER_INCH:
        msg = (
            f"{value:.1f} Pixel pro Zoll ist unplausibel "
            f"(erlaubt {MIN_PIXELS_PER_INCH:g} bis {MAX_PIXELS_PER_INCH:g}). "
            "Wurde in Zentimetern gemessen?"
        )
        raise ValueError(msg)
