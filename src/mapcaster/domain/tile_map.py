"""Karten aus dem Baukasten: ein Raster aus Feldern mit Untergrund und Objekten.

Jedes Feld hat genau einen Untergrund (Fels, Steinboden, ...) und höchstens
ein Objekt (Tür, Säule, ...). Wände werden nicht gespeichert: Sie entstehen
beim Zeichnen überall dort, wo Fels an etwas anderes grenzt.

Reine Daten ohne Qt, deshalb vollständig testbar.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

MIN_SIZE = 4
MAX_SIZE = 100
FILE_FORMAT = "mapcaster-baukasten"
FILE_VERSION = 1


class Terrain(StrEnum):
    """Untergrund eines Feldes. Der Wert ist der Name in der Datei."""

    ROCK = "fels"
    STONE = "stein"
    WOOD = "holz"
    GRASS = "gras"
    WATER = "wasser"


class Prop(StrEnum):
    """Objekt auf einem Feld. Der Wert ist der Name in der Datei."""

    DOOR = "tuer"
    PILLAR = "saeule"
    CHEST = "truhe"
    TORCH = "fackel"
    STAIRS = "treppe"
    RUBBLE = "geroell"


# Ein Buchstabe pro Untergrund, damit eine Zeile in der Datei lesbar bleibt.
_LETTER = {
    Terrain.ROCK: "F",
    Terrain.STONE: "S",
    Terrain.WOOD: "H",
    Terrain.GRASS: "G",
    Terrain.WATER: "W",
}
_FROM_LETTER = {letter: terrain for terrain, letter in _LETTER.items()}


class Anchor(StrEnum):
    """Wo beim Ändern der Größe Felder dazukommen oder wegfallen."""

    RIGHT_BOTTOM = "rechts und unten"
    LEFT_TOP = "links und oben"
    AROUND = "ringsum"


class TileMapError(ValueError):
    """Ungültige Größe, Position oder Datei."""


@dataclass
class TileMap:
    """Raster aus ``columns`` x ``rows`` Feldern, anfangs komplett Fels."""

    columns: int
    rows: int
    _terrain: list[Terrain] = field(init=False, repr=False)
    _props: dict[tuple[int, int], Prop] = field(init=False, repr=False, default_factory=dict)

    def __post_init__(self) -> None:
        """Prüft die Größe und füllt alles mit Fels.

        Raises:
            TileMapError: Größe außerhalb von :data:`MIN_SIZE` bis :data:`MAX_SIZE`.
        """
        for name, value in (("Spalten", self.columns), ("Zeilen", self.rows)):
            if isinstance(value, bool) or not isinstance(value, int):
                msg = f"{name} müssen eine ganze Zahl sein."
                raise TileMapError(msg)
            if not MIN_SIZE <= value <= MAX_SIZE:
                msg = f"{name} müssen zwischen {MIN_SIZE} und {MAX_SIZE} liegen."
                raise TileMapError(msg)
        self._terrain = [Terrain.ROCK] * (self.columns * self.rows)

    # --- Lesen ------------------------------------------------------------

    def contains(self, column: int, row: int) -> bool:
        """Ob das Feld auf der Karte liegt."""
        return 0 <= column < self.columns and 0 <= row < self.rows

    def terrain(self, column: int, row: int) -> Terrain:
        """Untergrund eines Feldes. Außerhalb der Karte ist Fels."""
        if not self.contains(column, row):
            return Terrain.ROCK
        return self._terrain[row * self.columns + column]

    def prop(self, column: int, row: int) -> Prop | None:
        """Objekt auf einem Feld oder ``None``."""
        return self._props.get((column, row))

    def props(self) -> dict[tuple[int, int], Prop]:
        """Alle Objekte als Kopie: (Spalte, Zeile) -> Objekt."""
        return dict(self._props)

    def is_open(self, column: int, row: int) -> bool:
        """Ob das Feld kein Fels ist (also begehbar oder Wasser)."""
        return self.terrain(column, row) is not Terrain.ROCK

    # --- Ändern -----------------------------------------------------------

    def set_terrain(self, column: int, row: int, terrain: Terrain) -> bool:
        """Setzt den Untergrund. Fels entfernt auch ein Objekt auf dem Feld.

        Returns:
            ``True``, wenn sich etwas geändert hat. Außerhalb der Karte: ``False``.
        """
        if not self.contains(column, row):
            return False
        index = row * self.columns + column
        changed = self._terrain[index] is not terrain
        self._terrain[index] = terrain
        if terrain is Terrain.ROCK and self._props.pop((column, row), None) is not None:
            changed = True
        return changed

    def set_prop(self, column: int, row: int, prop: Prop | None) -> bool:
        """Setzt oder entfernt (``None``) ein Objekt.

        Objekte stehen nur auf offenen Feldern; auf Fels passiert nichts.

        Returns:
            ``True``, wenn sich etwas geändert hat.
        """
        if not self.contains(column, row) or not self.is_open(column, row):
            return False
        if prop is None:
            return self._props.pop((column, row), None) is not None
        changed = self._props.get((column, row)) is not prop
        self._props[(column, row)] = prop
        return changed

    def copy(self) -> TileMap:
        """Unabhängige Kopie (für Rückgängig)."""
        clone = TileMap(self.columns, self.rows)
        clone._terrain = list(self._terrain)
        clone._props = dict(self._props)
        return clone

    def resized(self, columns: int, rows: int, anchor: Anchor = Anchor.RIGHT_BOTTOM) -> TileMap:
        """Die Karte in anderer Größe; neue Felder sind Fels, überstehende fallen weg.

        Raises:
            TileMapError: Ungültige Größe.
        """
        result = TileMap(columns, rows)
        dx = _shift(columns - self.columns, anchor)
        dy = _shift(rows - self.rows, anchor)
        for row in range(self.rows):
            for column in range(self.columns):
                result.set_terrain(column + dx, row + dy, self.terrain(column, row))
        for (column, row), prop in self._props.items():
            result.set_prop(column + dx, row + dy, prop)
        return result

    def same_area(self, column: int, row: int) -> list[tuple[int, int]]:
        """Zusammenhängende Felder mit demselben Untergrund (ohne schräge Nachbarn).

        Türen gehören nicht dazu: Füllen bleibt im Raum. Nur das angeklickte
        Feld selbst darf eine Tür haben.
        """
        if not self.contains(column, row):
            return []
        wanted = self.terrain(column, row)
        found = {(column, row): None}
        open_cells = [(column, row)]
        while open_cells:
            x, y = open_cells.pop()
            for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (
                    cell not in found
                    and self.contains(*cell)
                    and self.terrain(*cell) is wanted
                    and self._props.get(cell) is not Prop.DOOR
                ):
                    found[cell] = None
                    open_cells.append(cell)
        return list(found)

    # --- Datei ------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Als JSON-taugliches Objekt; eine Zeile = ein Text aus Buchstaben."""
        rows = [
            "".join(_LETTER[self.terrain(column, row)] for column in range(self.columns))
            for row in range(self.rows)
        ]
        props = [
            {"spalte": column, "zeile": row, "art": prop.value}
            for (column, row), prop in sorted(self._props.items(), key=lambda item: item[0][::-1])
        ]
        return {
            "format": FILE_FORMAT,
            "version": FILE_VERSION,
            "spalten": self.columns,
            "zeilen": self.rows,
            "felder": rows,
            "objekte": props,
        }

    @classmethod
    def from_dict(cls, data: Any) -> TileMap:
        """Liest das Ergebnis von :meth:`to_dict` wieder ein.

        Raises:
            TileMapError: Datei passt nicht zum Format.
        """
        if not isinstance(data, dict) or data.get("format") != FILE_FORMAT:
            msg = "Keine MapCaster-Baukasten-Datei."
            raise TileMapError(msg)
        if data.get("version") != FILE_VERSION:
            msg = f"Unbekannte Version {data.get('version')!r} der Baukasten-Datei."
            raise TileMapError(msg)
        tile_map = cls(data.get("spalten"), data.get("zeilen"))  # type: ignore[arg-type]
        rows = data.get("felder")
        if not isinstance(rows, list) or len(rows) != tile_map.rows:
            msg = "Anzahl der Zeilen passt nicht."
            raise TileMapError(msg)
        for row, text in enumerate(rows):
            if not isinstance(text, str) or len(text) != tile_map.columns:
                msg = f"Zeile {row + 1} hat die falsche Länge."
                raise TileMapError(msg)
            for column, letter in enumerate(text):
                terrain = _FROM_LETTER.get(letter)
                if terrain is None:
                    msg = f"Unbekannter Untergrund '{letter}' in Zeile {row + 1}."
                    raise TileMapError(msg)
                tile_map.set_terrain(column, row, terrain)
        props = data.get("objekte", [])
        if not isinstance(props, list):
            msg = "Objekte müssen eine Liste sein."
            raise TileMapError(msg)
        for entry in props:
            tile_map._read_prop(entry)
        return tile_map

    def _read_prop(self, entry: Any) -> None:
        try:
            column, row, prop = int(entry["spalte"]), int(entry["zeile"]), Prop(entry["art"])
        except (TypeError, KeyError, ValueError, OverflowError) as error:
            msg = f"Ungültiges Objekt in der Datei: {entry!r}"
            raise TileMapError(msg) from error
        if not self.contains(column, row) or not self.is_open(column, row):
            msg = f"Objekt {prop.value} liegt auf Fels oder außerhalb der Karte."
            raise TileMapError(msg)
        self.set_prop(column, row, prop)


def _shift(difference: int, anchor: Anchor) -> int:
    if anchor is Anchor.RIGHT_BOTTOM:
        return 0
    return difference if anchor is Anchor.LEFT_TOP else difference // 2


def cells_between(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    """Alle Felder auf der Linie von ``start`` bis ``end`` (beide eingeschlossen).

    Bresenham-Algorithmus: Bei schnellen Mausbewegungen springt die Maus über
    Felder; damit der Strich keine Lücken hat, werden die Felder dazwischen
    mitgenommen.
    """
    (x0, y0), (x1, y1) = start, end
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    step_x = 1 if x0 < x1 else -1
    step_y = 1 if y0 < y1 else -1
    error = dx + dy
    cells = [(x0, y0)]
    while (x0, y0) != (x1, y1):
        doubled = 2 * error
        if doubled >= dy:
            error += dy
            x0 += step_x
        if doubled <= dx:
            error += dx
            y0 += step_y
        cells.append((x0, y0))
    return cells
