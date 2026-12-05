"""Eine Szene: alles, was zu einer laufenden Karte am Spieltisch gehört.

Karte, Nebel, Raster, Ausschnitt, Token und Wände. Das Dateiformat hat eine
Versionsnummer, weil noch mehr dazukommt (z. B. Lichter).
"""

from dataclasses import dataclass, field
from pathlib import Path

from mapcaster.domain.effects import Effect
from mapcaster.domain.fog import FogSnapshot
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.initiative import Initiative
from mapcaster.domain.token import Token
from mapcaster.domain.travel import Route, WorldGrid
from mapcaster.domain.wall import Wall

MAX_DARKNESS = 100


def check_darkness(value: int) -> None:
    """Prüft die Dunkelheit.

    Raises:
        ValueError: Nicht zwischen 0 und :data:`MAX_DARKNESS` Prozent.
    """
    if not 0 <= value <= MAX_DARKNESS:
        msg = f"Dunkelheit muss zwischen 0 und {MAX_DARKNESS} Prozent liegen."
        raise ValueError(msg)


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
        walls: Wände und Türen.
        darkness: Dunkelheit in Prozent; 0 = taghell.
        initiative: Laufender Kampf (leer = keiner).
        noticed: Objekte, die die passive Wahrnehmung schon gemeldet hat.
        world: Wabenraster, wenn die Karte eine Weltkarte ist.
        route: Reiseweg auf der Weltkarte.
        effects: Rundenzähler an Figuren im Kampf.
    """

    map_path: Path
    map_size: tuple[int, int]
    grid: GridSpec
    show_grid: bool
    true_scale: bool
    center: tuple[float, float]
    fog: FogSnapshot
    tokens: tuple[Token, ...] = ()
    walls: tuple[Wall, ...] = ()
    darkness: int = 0
    initiative: Initiative = field(default_factory=Initiative)
    noticed: tuple[int, ...] = ()
    world: WorldGrid | None = None
    route: Route = field(default_factory=Route)
    effects: tuple[Effect, ...] = ()

    def __post_init__(self) -> None:
        """Prüft die Kartengröße.

        Raises:
            ValueError: Breite oder Höhe nicht positiv oder Dunkelheit nicht 0 bis 100.
        """
        if min(self.map_size) <= 0:
            msg = f"Ungültige Kartengröße {self.map_size[0]}x{self.map_size[1]}."
            raise ValueError(msg)
        check_darkness(self.darkness)
