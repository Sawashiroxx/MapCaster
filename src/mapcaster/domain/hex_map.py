"""Weltkarten aus Hexfeldern: Gelände, Orte und Namen.

Die Waben stehen mit der Spitze nach oben ("pointy top"). Jede ungerade
Zeile ist um eine halbe Wabe nach rechts versetzt. Ein Feld wird über
(Spalte, Zeile) angesprochen, wie im Baukasten.

Reine Daten ohne Qt, deshalb vollständig testbar.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

MIN_SIZE = 4
MAX_SIZE = 120
MAX_LABEL_LENGTH = 30
# Längere Pfade gibt es unter Windows kaum; schützt vor manipulierten Dateien.
MAX_LINK_LENGTH = 1000
FILE_FORMAT = "mapcaster-welt"
FILE_VERSION = 1
SQRT3 = math.sqrt(3)


class HexTerrain(StrEnum):
    """Gelände einer Wabe. Der Wert ist der Name in der Datei."""

    SEA = "meer"
    PLAINS = "ebene"
    FOREST = "wald"
    HILLS = "huegel"
    MOUNTAINS = "berge"
    SWAMP = "sumpf"
    DESERT = "wueste"
    SNOW = "schnee"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return _TERRAIN_LABELS[self]


_TERRAIN_LABELS = {
    HexTerrain.SEA: "Meer",
    HexTerrain.PLAINS: "Ebene",
    HexTerrain.FOREST: "Wald",
    HexTerrain.HILLS: "Hügel",
    HexTerrain.MOUNTAINS: "Berge",
    HexTerrain.SWAMP: "Sumpf",
    HexTerrain.DESERT: "Wüste",
    HexTerrain.SNOW: "Schnee",
}


class Site(StrEnum):
    """Ort auf einer Wabe. Der Wert ist der Name in der Datei."""

    CITY = "stadt"
    VILLAGE = "dorf"
    CASTLE = "burg"
    TOWER = "turm"
    TEMPLE = "tempel"
    RUIN = "ruine"
    CAVE = "hoehle"
    PORT = "hafen"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return _SITE_LABELS[self]


_SITE_LABELS = {
    Site.CITY: "Stadt",
    Site.VILLAGE: "Dorf",
    Site.CASTLE: "Burg",
    Site.TOWER: "Turm",
    Site.TEMPLE: "Tempel",
    Site.RUIN: "Ruine",
    Site.CAVE: "Höhle",
    Site.PORT: "Hafen",
}


class Way(StrEnum):
    """Verbindung zwischen zwei Nachbarwaben. Der Wert ist der Name in der Datei."""

    ROAD = "strasse"
    RIVER = "fluss"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return "Straße" if self is Way.ROAD else "Fluss"


# Ein Buchstabe je Gelände, damit eine Zeile in der Datei lesbar bleibt.
_LETTER = {
    HexTerrain.SEA: "M",
    HexTerrain.PLAINS: "E",
    HexTerrain.FOREST: "W",
    HexTerrain.HILLS: "H",
    HexTerrain.MOUNTAINS: "B",
    HexTerrain.SWAMP: "S",
    HexTerrain.DESERT: "D",
    HexTerrain.SNOW: "N",
}
_FROM_LETTER = {letter: terrain for terrain, letter in _LETTER.items()}

Cell = tuple[int, int]
Edge = tuple[Cell, Cell]


def edge(first: Cell, second: Cell) -> Edge:
    """Verbindung in fester Reihenfolge, damit A-B und B-A dasselbe sind."""
    return (first, second) if first <= second else (second, first)


class HexMapError(ValueError):
    """Ungültige Größe, Position, Name oder Datei."""


@dataclass
class HexMap:
    """Weltkarte aus ``columns`` x ``rows`` Waben, anfangs ganz Meer."""

    columns: int
    rows: int
    _terrain: list[HexTerrain] = field(init=False, repr=False)
    _sites: dict[Cell, Site] = field(init=False, repr=False, default_factory=dict)
    _labels: dict[Cell, str] = field(init=False, repr=False, default_factory=dict)
    # Verknüpfte Szenen: Wabe -> Pfad der .mcscene-Datei.
    _links: dict[Cell, str] = field(init=False, repr=False, default_factory=dict)
    _ways: dict[Way, set[Edge]] = field(init=False, repr=False, default_factory=dict)

    def __post_init__(self) -> None:
        """Prüft die Größe und füllt alles mit Meer.

        Raises:
            HexMapError: Größe außerhalb von :data:`MIN_SIZE` bis :data:`MAX_SIZE`.
        """
        for name, value in (("Spalten", self.columns), ("Zeilen", self.rows)):
            if isinstance(value, bool) or not isinstance(value, int):
                msg = f"{name} müssen eine ganze Zahl sein."
                raise HexMapError(msg)
            if not MIN_SIZE <= value <= MAX_SIZE:
                msg = f"{name} müssen zwischen {MIN_SIZE} und {MAX_SIZE} liegen."
                raise HexMapError(msg)
        self._terrain = [HexTerrain.SEA] * (self.columns * self.rows)
        self._ways = {way: set() for way in Way}

    # --- Lesen ------------------------------------------------------------

    def contains(self, column: int, row: int) -> bool:
        """Ob die Wabe auf der Karte liegt."""
        return 0 <= column < self.columns and 0 <= row < self.rows

    def terrain(self, column: int, row: int) -> HexTerrain:
        """Gelände einer Wabe. Außerhalb der Karte ist Meer."""
        if not self.contains(column, row):
            return HexTerrain.SEA
        return self._terrain[row * self.columns + column]

    def site(self, column: int, row: int) -> Site | None:
        """Ort auf einer Wabe oder ``None``."""
        return self._sites.get((column, row))

    def sites(self) -> dict[Cell, Site]:
        """Alle Orte als Kopie."""
        return dict(self._sites)

    def label(self, column: int, row: int) -> str:
        """Name einer Wabe ("" = keiner)."""
        return self._labels.get((column, row), "")

    def labels(self) -> dict[Cell, str]:
        """Alle Namen als Kopie."""
        return dict(self._labels)

    def links(self) -> dict[Cell, str]:
        """Alle verknüpften Szenen als Kopie: Wabe -> Pfad."""
        return dict(self._links)

    def set_link(self, column: int, row: int, path: str) -> bool:
        """Verknüpft eine Wabe mit einer Szene ("" entfernt die Verknüpfung).

        Returns:
            ``True``, wenn sich etwas geändert hat.
        """
        if not self.contains(column, row):
            return False
        if not path:
            return self._links.pop((column, row), None) is not None
        if len(path) > MAX_LINK_LENGTH:
            msg = "Der Pfad der Szene ist zu lang."
            raise HexMapError(msg)
        changed = self._links.get((column, row)) != path
        self._links[(column, row)] = path
        return changed

    def ways(self, way: Way) -> frozenset[Edge]:
        """Alle Verbindungen einer Art (Straßen oder Flüsse)."""
        return frozenset(self._ways[way])

    def neighbors(self, column: int, row: int) -> list[Cell]:
        """Die sechs Nachbarwaben, soweit sie auf der Karte liegen."""
        return [cell for cell in hex_neighbors(column, row) if self.contains(*cell)]

    def same_area(self, column: int, row: int) -> list[Cell]:
        """Zusammenhängende Waben mit demselben Gelände (zum Füllen)."""
        if not self.contains(column, row):
            return []
        wanted = self.terrain(column, row)
        found = {(column, row): None}
        todo = [(column, row)]
        while todo:
            for cell in self.neighbors(*todo.pop()):
                if cell not in found and self.terrain(*cell) is wanted:
                    found[cell] = None
                    todo.append(cell)
        return list(found)

    # --- Ändern -----------------------------------------------------------

    def set_terrain(self, column: int, row: int, terrain: HexTerrain) -> bool:
        """Setzt das Gelände.

        Returns:
            ``True``, wenn sich etwas geändert hat. Außerhalb der Karte: ``False``.
        """
        if not self.contains(column, row):
            return False
        index = row * self.columns + column
        changed = self._terrain[index] is not terrain
        self._terrain[index] = terrain
        return changed

    def set_site(self, column: int, row: int, site: Site | None) -> bool:
        """Setzt oder entfernt (``None``) einen Ort.

        Returns:
            ``True``, wenn sich etwas geändert hat.
        """
        if not self.contains(column, row):
            return False
        if site is None:
            return self._sites.pop((column, row), None) is not None
        changed = self._sites.get((column, row)) is not site
        self._sites[(column, row)] = site
        return changed

    def set_label(self, column: int, row: int, text: str) -> bool:
        """Benennt eine Wabe ("" entfernt den Namen).

        Raises:
            HexMapError: Name zu lang.

        Returns:
            ``True``, wenn sich etwas geändert hat.
        """
        if not self.contains(column, row):
            return False
        text = " ".join(text.split())
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as error:
            msg = "Der Name enthält ein ungültiges Zeichen."
            raise HexMapError(msg) from error
        if len(text) > MAX_LABEL_LENGTH:
            msg = f"Ein Name darf höchstens {MAX_LABEL_LENGTH} Zeichen haben."
            raise HexMapError(msg)
        if not text:
            return self._labels.pop((column, row), None) is not None
        changed = self._labels.get((column, row)) != text
        self._labels[(column, row)] = text
        return changed

    def set_way(self, way: Way, first: Cell, second: Cell, *, present: bool = True) -> bool:
        """Legt eine Straße oder einen Fluss zwischen zwei Nachbarwaben an oder nimmt ihn weg.

        Returns:
            ``True``, wenn sich etwas geändert hat. Keine Nachbarn: ``False``.
        """
        if not self.contains(*first) or second not in self.neighbors(*first):
            return False
        key = edge(first, second)
        ways = self._ways[way]
        if present == (key in ways):
            return False
        if present:
            ways.add(key)
        else:
            ways.discard(key)
        return True

    def clear_ways_at(self, way: Way, cell: Cell) -> bool:
        """Nimmt alle Verbindungen dieser Art an einer Wabe weg."""
        ways = self._ways[way]
        touching = {key for key in ways if cell in key}
        ways -= touching
        return bool(touching)

    def copy(self) -> HexMap:
        """Unabhängige Kopie (für Rückgängig)."""
        clone = HexMap(self.columns, self.rows)
        clone._terrain = list(self._terrain)
        clone._sites = dict(self._sites)
        clone._labels = dict(self._labels)
        clone._links = dict(self._links)
        clone._ways = {way: set(edges) for way, edges in self._ways.items()}
        return clone

    # --- Datei ------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Als JSON-taugliches Objekt; eine Zeile = ein Text aus Buchstaben."""
        rows = [
            "".join(_LETTER[self.terrain(column, row)] for column in range(self.columns))
            for row in range(self.rows)
        ]
        return {
            "format": FILE_FORMAT,
            "version": FILE_VERSION,
            "spalten": self.columns,
            "zeilen": self.rows,
            "felder": rows,
            "orte": [
                {"spalte": c, "zeile": r, "art": site.value}
                for (c, r), site in sorted(self._sites.items(), key=lambda item: item[0][::-1])
            ],
            "namen": [
                {"spalte": c, "zeile": r, "text": text}
                for (c, r), text in sorted(self._labels.items(), key=lambda item: item[0][::-1])
            ],
            # Nur wenn vorhanden: Weltkarten ohne Wege und Szenen bleiben wie bisher.
            **(
                {
                    "szenen": [
                        {"spalte": c, "zeile": r, "datei": path}
                        for (c, r), path in sorted(self._links.items(), key=lambda i: i[0][::-1])
                    ]
                }
                if self._links
                else {}
            ),
            **(
                {
                    "wege": {
                        way.value: [[*a, *b] for a, b in sorted(self._ways[way])]
                        for way in Way
                        if self._ways[way]
                    }
                }
                if any(self._ways.values())
                else {}
            ),
        }

    @classmethod
    def from_dict(cls, data: Any) -> HexMap:
        """Liest das Ergebnis von :meth:`to_dict` wieder ein.

        Raises:
            HexMapError: Datei passt nicht zum Format.
        """
        if not isinstance(data, dict) or data.get("format") != FILE_FORMAT:
            msg = "Keine MapCaster-Weltkarte."
            raise HexMapError(msg)
        if data.get("version") != FILE_VERSION:
            msg = f"Unbekannte Version {data.get('version')!r} der Weltkarte."
            raise HexMapError(msg)
        hex_map = cls(data.get("spalten"), data.get("zeilen"))  # type: ignore[arg-type]
        rows = data.get("felder")
        if not isinstance(rows, list) or len(rows) != hex_map.rows:
            msg = "Anzahl der Zeilen passt nicht."
            raise HexMapError(msg)
        for row, text in enumerate(rows):
            if not isinstance(text, str) or len(text) != hex_map.columns:
                msg = f"Zeile {row + 1} hat die falsche Länge."
                raise HexMapError(msg)
            for column, letter in enumerate(text):
                terrain = _FROM_LETTER.get(letter)
                if terrain is None:
                    msg = f"Unbekanntes Gelände '{letter}' in Zeile {row + 1}."
                    raise HexMapError(msg)
                hex_map.set_terrain(column, row, terrain)
        for entry in _entries(data, "orte"):
            column, row = _position(entry, hex_map)
            try:
                hex_map.set_site(column, row, Site(entry["art"]))
            except (KeyError, TypeError, ValueError) as error:
                msg = f"Ungültiger Ort in der Datei: {entry!r}"
                raise HexMapError(msg) from error
        for entry in _entries(data, "namen"):
            column, row = _position(entry, hex_map)
            text = entry.get("text")
            if not isinstance(text, str):
                msg = f"Ungültiger Name in der Datei: {entry!r}"
                raise HexMapError(msg)
            hex_map.set_label(column, row, text)
        hex_map._read_ways(data.get("wege", {}))
        hex_map._read_links(_entries(data, "szenen"))
        return hex_map

    def _read_links(self, entries: list[dict[str, Any]]) -> None:
        for entry in entries:
            column, row = _position(entry, self)
            path = entry.get("datei")
            if not isinstance(path, str) or not path:
                msg = f"Ungültige Szene in der Datei: {entry!r}"
                raise HexMapError(msg)
            self.set_link(column, row, path)

    def _read_ways(self, data: object) -> None:
        if not isinstance(data, dict):
            msg = "'wege' muss ein Objekt sein."
            raise HexMapError(msg)
        for name, edges in data.items():
            try:
                way = Way(name)
            except ValueError as error:
                msg = f"Unbekannte Art von Weg: {name!r}"
                raise HexMapError(msg) from error
            if not isinstance(edges, list):
                msg = f"'{name}' muss eine Liste sein."
                raise HexMapError(msg)
            for item in edges:
                valid = isinstance(item, list) and len(item) == 4  # noqa: PLR2004 - zwei Waben
                numbers = valid and all(
                    isinstance(v, int) and not isinstance(v, bool) for v in item
                )
                if not numbers or not self.set_way(way, (item[0], item[1]), (item[2], item[3])):
                    msg = f"Ungültiger Weg in der Datei: {item!r}"
                    raise HexMapError(msg)


_EVEN_ROW_STEPS = ((1, 0), (-1, 0), (0, -1), (-1, -1), (0, 1), (-1, 1))
_ODD_ROW_STEPS = ((1, 0), (-1, 0), (1, -1), (0, -1), (1, 1), (0, 1))


def _entries(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    entries = data.get(key, [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) for e in entries):
        msg = f"'{key}' muss eine Liste von Einträgen sein."
        raise HexMapError(msg)
    return entries


def _position(entry: dict[str, Any], hex_map: HexMap) -> Cell:
    column, row = entry.get("spalte"), entry.get("zeile")
    valid = all(isinstance(v, int) and not isinstance(v, bool) for v in (column, row))
    if not valid or not hex_map.contains(column, row):  # type: ignore[arg-type]
        msg = f"Eintrag liegt außerhalb der Karte: {entry!r}"
        raise HexMapError(msg)
    return column, row  # type: ignore[return-value]


# --- Geometrie -------------------------------------------------------------


def hex_center(column: int, row: int, size: float) -> tuple[float, float]:
    """Mitte einer Wabe in Pixeln; ``size`` ist der Abstand Mitte bis Spitze."""
    width = SQRT3 * size
    x = width * (column + 0.5 * (row % 2)) + width / 2
    y = size * (1 + 1.5 * row)
    return x, y


def hex_corners(column: int, row: int, size: float) -> list[tuple[float, float]]:
    """Die sechs Ecken einer Wabe, oben beginnend im Uhrzeigersinn."""
    cx, cy = hex_center(column, row, size)
    return [
        (cx + size * math.cos(math.radians(angle)), cy + size * math.sin(math.radians(angle)))
        for angle in (-90, -30, 30, 90, 150, 210)
    ]


def image_size(columns: int, rows: int, size: float) -> tuple[int, int]:
    """Bildgröße in Pixeln für die ganze Karte."""
    width = SQRT3 * size * (columns + 0.5)
    height = size * (1.5 * rows + 0.5)
    return math.ceil(width), math.ceil(height)


def hex_at(x: float, y: float, size: float) -> Cell:
    """Welche Wabe am Pixel (x, y) liegt (kann außerhalb der Karte sein)."""
    # In Würfelkoordinaten umrechnen und runden (Standardverfahren für Hexraster).
    px, py = x - SQRT3 * size / 2, y - size
    q = (SQRT3 / 3 * px - py / 3) / size
    r = (2 / 3 * py) / size
    cube_x, cube_z = q, r
    cube_y = -cube_x - cube_z
    rx, ry, rz = round(cube_x), round(cube_y), round(cube_z)
    dx, dy, dz = abs(rx - cube_x), abs(ry - cube_y), abs(rz - cube_z)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy <= dz:
        rz = -rx - ry
    row = rz
    column = rx + (rz - (rz & 1)) // 2
    return column, row


def hex_neighbors(column: int, row: int) -> list[Cell]:
    """Die sechs Nachbarwaben, ohne Rücksicht auf eine Kartengrenze."""
    steps = _ODD_ROW_STEPS if row % 2 else _EVEN_ROW_STEPS
    return [(column + dx, row + dy) for dx, dy in steps]


def hex_line(first: Cell, second: Cell, inside: Callable[[Cell], bool] | None = None) -> list[Cell]:
    """Waben auf dem kürzesten Weg von ``first`` nach ``second`` (beide eingeschlossen).

    Mit ``inside`` bleibt der Weg auf der Karte: Am Rand ungerader Zeilen
    führte der kürzeste Weg sonst kurz über den Rand hinaus.
    """
    cells = [first]
    while cells[-1] != second:
        here = cells[-1]
        steps = hex_neighbors(*here)
        if inside is not None:
            # Nur Nachbarn auf der Karte, die wirklich näher ans Ziel führen.
            closer = hex_distance(here, second) - 1
            kept = [c for c in steps if inside(c) and hex_distance(c, second) == closer]
            steps = kept or steps
        # Erst näher ans Ziel, dann der geradeste von gleich nahen Nachbarn.
        cells.append(
            min(steps, key=lambda c: (hex_distance(c, second), _straightness(c, first, second)))
        )
    return cells


def _straightness(cell: Cell, first: Cell, second: Cell) -> float:
    """Abstand der Wabe von der geraden Linie (kleiner = gerader)."""
    x0, y0 = hex_center(*first, 1.0)
    x1, y1 = hex_center(*second, 1.0)
    x, y = hex_center(*cell, 1.0)
    length = math.hypot(x1 - x0, y1 - y0) or 1.0
    return abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / length


def hex_distance(first: Cell, second: Cell) -> int:
    """Abstand in Waben (kürzester Weg über Nachbarn)."""

    def cube(cell: Cell) -> tuple[int, int, int]:
        column, row = cell
        x = column - (row - (row & 1)) // 2
        return x, -x - row, row

    (ax, ay, az), (bx, by, bz) = cube(first), cube(second)
    return max(abs(ax - bx), abs(ay - by), abs(az - bz))
