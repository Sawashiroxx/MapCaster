"""Eine Szene: alles, was zu einer laufenden Karte am Spieltisch gehört.

Karte, Nebel, Raster, Ausschnitt und Token. Später kommen Wände und Lichter
dazu; deshalb hat das Dateiformat eine Versionsnummer.
"""

from dataclasses import dataclass
from pathlib import Path

from mapcaster.domain.fog import FogSnapshot
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Token


@dataclass(frozen=True, slots=True)
class Scene:
    """Gespeicherter Spielstand einer Karte.

    Attributes:
        map_path: Bilddatei der Karte.
        map_size: Breite und Höhe der Karte beim Speichern (Pixel).
        grid: Raster der Karte.
        show_grid: Ob das Raster eingeblendet war.
        true_scale: Ob der Beamer im echten Maßstab zeigte.
        center: Mitte des Beamer-Ausschnitts (Kartenpixel).
        fog: Stand des Nebels.
        tokens: Figuren auf der Karte.
    """

    map_path: Path
    map_size: tuple[int, int]
    grid: GridSpec
    show_grid: bool
    true_scale: bool
    center: tuple[float, float]
    fog: FogSnapshot
    tokens: tuple[Token, ...] = ()

    def __post_init__(self) -> None:
        """Prüft die Kartengröße.

        Raises:
            ValueError: Breite oder Höhe nicht positiv.
        """
        if min(self.map_size) <= 0:
            msg = f"Ungültige Kartengröße {self.map_size[0]}x{self.map_size[1]}."
            raise ValueError(msg)
