"""Wie die Karte in einem Fenster liegt: Maßstab und Verschiebung.

Fensterpunkt = Kartenpunkt * ``scale`` + Verschiebung. Damit lassen sich
beide Anzeigearten gleich behandeln:

* **Einpassen**: ganze Karte so groß wie möglich und mittig (DM-Fenster,
  Beamer ohne Kalibrierung).
* **Echter Maßstab**: fester Maßstab, ein Kartenpunkt liegt in der Fenstermitte
  (Beamer mit 1 Feld = 1 Zoll).
"""

import math
from dataclasses import dataclass

from mapcaster.domain.battle_map import Rect, fit_into


@dataclass(frozen=True, slots=True)
class ViewTransform:
    """Abbildung Karte -> Fenster.

    Attributes:
        scale: Fensterpixel pro Kartenpixel.
        offset_x: Wo Kartenpunkt x=0 im Fenster liegt.
        offset_y: Wo Kartenpunkt y=0 im Fenster liegt.
    """

    scale: float
    offset_x: float
    offset_y: float

    def __post_init__(self) -> None:
        """Prüft den Maßstab.

        Raises:
            ValueError: Maßstab nicht positiv oder keine endliche Zahl.
        """
        if not math.isfinite(self.scale) or self.scale <= 0:
            msg = "Maßstab muss eine positive Zahl sein."
            raise ValueError(msg)

    @classmethod
    def fit(cls, map_width: float, map_height: float, area: Rect) -> ViewTransform:
        """Ganze Karte seitenverhältnistreu und mittig in ``area`` (siehe :func:`fit_into`)."""
        target = fit_into(map_width, map_height, area)
        return cls(target.width / map_width, target.x, target.y)

    @classmethod
    def centered(cls, scale: float, center_x: float, center_y: float, area: Rect) -> ViewTransform:
        """Fester Maßstab, Kartenpunkt (``center_x``, ``center_y``) in der Mitte von ``area``."""
        return cls(
            scale,
            area.x + area.width / 2 - center_x * scale,
            area.y + area.height / 2 - center_y * scale,
        )

    def to_view(self, map_x: float, map_y: float) -> tuple[float, float]:
        """Kartenpunkt -> Fensterpunkt."""
        return (map_x * self.scale + self.offset_x, map_y * self.scale + self.offset_y)

    def to_map(self, view_x: float, view_y: float) -> tuple[float, float]:
        """Fensterpunkt -> Kartenpunkt (auch außerhalb der Karte, ohne Abschneiden)."""
        return ((view_x - self.offset_x) / self.scale, (view_y - self.offset_y) / self.scale)

    def map_rect_to_view(self, rect: Rect) -> Rect:
        """Rechteck in Kartenpixeln -> Rechteck im Fenster."""
        x, y = self.to_view(rect.x, rect.y)
        return Rect(x, y, rect.width * self.scale, rect.height * self.scale)

    def visible_map_area(self, area: Rect) -> Rect:
        """Welcher Kartenausschnitt in ``area`` des Fensters zu sehen ist (in Kartenpixeln)."""
        x, y = self.to_map(area.x, area.y)
        return Rect(x, y, area.width / self.scale, area.height / self.scale)
