"""Reisen auf der Weltkarte: Wabengröße der Karte am Tisch und der gereiste Weg."""

import itertools
import math
from dataclasses import dataclass

from mapcaster.domain.hex_map import MAX_SIZE, Cell, hex_distance

MIN_HEX_SIZE = 4.0
MAX_HEX_SIZE = 400.0
# Übliche D&D-Waben: 6 Meilen; normales Tempo 24 Meilen am Tag = 4 Waben.
DEFAULT_HEXES_PER_DAY = 4
MAX_HEXES_PER_DAY = 20
# Mehr Schritte hat keine Reise; schützt vor manipulierten Dateien.
MAX_ROUTE_CELLS = 2000


@dataclass(frozen=True, slots=True)
class WorldGrid:
    """Wie die Weltkarte am Tisch in Waben aufgeteilt ist.

    Attributes:
        hex_size: Abstand Mitte bis Spitze einer Wabe in Kartenpixeln.
        columns: Spalten der Weltkarte.
        rows: Zeilen der Weltkarte.
        links: Verknüpfte Szenen: (Wabe, Pfad der .mcscene).
    """

    hex_size: float
    columns: int
    rows: int
    links: tuple[tuple[Cell, str], ...] = ()

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Größe oder Anzahl außerhalb des Erlaubten.
        """
        if not MIN_HEX_SIZE <= self.hex_size <= MAX_HEX_SIZE:
            msg = f"Wabengröße {self.hex_size} ist unplausibel."
            raise ValueError(msg)
        for value in (self.columns, self.rows):
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_SIZE:
                msg = "Spalten und Zeilen der Weltkarte sind ungültig."
                raise ValueError(msg)

    def contains(self, cell: Cell) -> bool:
        """Ob die Wabe auf der Karte liegt."""
        return 0 <= cell[0] < self.columns and 0 <= cell[1] < self.rows

    def link(self, cell: Cell) -> str:
        """Pfad der Szene, die mit der Wabe verknüpft ist ("" = keine)."""
        return dict(self.links).get(cell, "")


@dataclass(frozen=True, slots=True)
class Route:
    """Der gereiste Weg, Wabe für Wabe.

    Attributes:
        cells: Waben vom Start bis zum Ziel; aufeinanderfolgende sind Nachbarn.
        hexes_per_day: Wie viele Waben die Gruppe am Tag schafft.
    """

    cells: tuple[Cell, ...] = ()
    hexes_per_day: int = DEFAULT_HEXES_PER_DAY

    def __post_init__(self) -> None:
        """Prüft den Weg.

        Raises:
            ValueError: Tempo ungültig, zu lang oder Sprung zwischen zwei Waben.
        """
        speed = self.hexes_per_day
        if isinstance(speed, bool) or not isinstance(speed, int):
            msg = "Waben pro Tag müssen eine ganze Zahl sein."
            raise ValueError(msg)
        if not 1 <= speed <= MAX_HEXES_PER_DAY:
            msg = f"Waben pro Tag müssen zwischen 1 und {MAX_HEXES_PER_DAY} liegen."
            raise ValueError(msg)
        if len(self.cells) > MAX_ROUTE_CELLS:
            msg = f"Ein Reiseweg hat höchstens {MAX_ROUTE_CELLS} Waben."
            raise ValueError(msg)
        for first, second in itertools.pairwise(self.cells):
            if hex_distance(first, second) != 1:
                msg = "Ein Reiseweg geht nur von Wabe zu Nachbarwabe."
                raise ValueError(msg)

    @property
    def steps(self) -> int:
        """Gereiste Waben."""
        return max(0, len(self.cells) - 1)

    @property
    def days(self) -> float:
        """Reisetage bei diesem Tempo."""
        return self.steps / self.hexes_per_day


def days_text(days: float) -> str:
    """Tage zum Anzeigen: "1 Tag", "2,5 Tage"."""
    # Auf halbe Tage aufgerundet: Ein angefangener halber Tag zählt mit.
    rounded = math.ceil(days * 2 - 1e-9) / 2
    if rounded == 1:
        return "1 Tag"
    number = f"{rounded:g}".replace(".", ",")
    return f"{number} Tage"
