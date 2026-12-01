"""Maßeinheiten: metrisch (m, cm) oder imperial (Fuß, Zoll).

Nur die Anzeige und Eingabe ändert sich. Gerechnet wird überall gleich: in
Feldern, Kartenpixeln und Beamerpixeln pro Zoll. Ein Feld ist in D&D 5 Fuß
bzw. 1,5 m, auf dem Tisch 1 Zoll bzw. 2,54 cm.
"""

from enum import StrEnum

FEET_PER_FIELD = 5
METERS_PER_FIELD = 1.5
CM_PER_INCH = 2.54


class Units(StrEnum):
    """Maßeinheiten. Der Wert ist der Name in den Einstellungen."""

    METRIC = "metrisch"
    IMPERIAL = "imperial"

    @property
    def label(self) -> str:
        """Anzeigename für das Menü."""
        return "Metrisch (m, cm)" if self is Units.METRIC else "Imperial (Fuß, Zoll)"

    @property
    def field_on_table(self) -> str:
        """Wie groß ein Feld auf dem Tisch ist."""
        return "2,54 cm" if self is Units.METRIC else "1 Zoll"

    @property
    def short_name(self) -> str:
        """Einheit für kurze Längen auf dem Tisch (Kalibrierung)."""
        return "Zentimetern" if self is Units.METRIC else "Zoll"

    def distance(self, fields: int) -> str:
        """Entfernung im Spiel, z. B. ``"6 m"`` oder ``"20 Fuß"``."""
        if self is Units.METRIC:
            return f"{fields * METERS_PER_FIELD:g} m".replace(".", ",")
        return f"{fields * FEET_PER_FIELD} Fuß"

    def to_cm(self, length: float) -> float:
        """Eingegebene Länge auf dem Tisch in Zentimetern."""
        return length if self is Units.METRIC else length * CM_PER_INCH

    def from_cm(self, length_cm: float) -> float:
        """Zentimeter in die Einheit für kurze Längen auf dem Tisch."""
        return length_cm if self is Units.METRIC else length_cm / CM_PER_INCH
