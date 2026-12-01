"""Fog of War: welche Teile der Karte die Spieler sehen dürfen.

Der Nebel ist ein Raster aus Zellen über der Karte. Jede Zelle ist entweder
verdeckt (255) oder aufgedeckt (0). Eine Zelle deckt ``cell_size`` mal
``cell_size`` Kartenpixel ab, damit auch sehr große Karten wenig Speicher
brauchen. Gespeichert wird als ``bytearray``, eine Zeile nach der anderen;
genau dieses Format kann die UI direkt als Graustufenbild anzeigen.

Alle Koordinaten der öffentlichen Methoden sind **Kartenpixel**.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass

FOGGED = 255
REVEALED = 0

# Längere Seite des Nebel-Rasters höchstens so viele Zellen: begrenzt Speicher
# und Rechenzeit (2048 x 2048 = 4 MB) und ist feiner, als ein Pinsel je malt.
MAX_CELLS_PER_SIDE = 2048
MIN_POLYGON_POINTS = 3


@dataclass(frozen=True, slots=True)
class CellRect:
    """Rechteck in Zellen, Ende jeweils ausschließlich."""

    left: int
    top: int
    right: int
    bottom: int


@dataclass(frozen=True, slots=True)
class FogSnapshot:
    """Gespeicherter Stand des Nebels (für Szenen).

    Attributes:
        columns: Zellen pro Zeile.
        rows: Anzahl Zeilen.
        cell_size: Kartenpixel pro Zelle.
        cells: Zellen zeilenweise (0 = aufgedeckt, 255 = verdeckt).
    """

    columns: int
    rows: int
    cell_size: int
    cells: bytes

    def __post_init__(self) -> None:
        """Prüft, dass Größe und Inhalt zusammenpassen.

        Raises:
            ValueError: Falsche Anzahl Zellen oder Werte außer 0 und 255.
        """
        if min(self.columns, self.rows, self.cell_size) <= 0:
            msg = "Nebel-Raster muss positive Größen haben."
            raise ValueError(msg)
        if len(self.cells) != self.columns * self.rows:
            msg = f"Nebel hat {len(self.cells)} Zellen, erwartet {self.columns * self.rows}."
            raise ValueError(msg)
        if set(self.cells) - {FOGGED, REVEALED}:
            msg = "Nebel-Zellen dürfen nur 0 oder 255 sein."
            raise ValueError(msg)


class FogLayer:
    """Nebel über einer Karte, anfangs komplett verdeckt."""

    def __init__(self, map_width: int, map_height: int) -> None:
        """Erzeugt komplett verdeckten Nebel für eine Karte.

        Args:
            map_width: Kartenbreite in Pixeln.
            map_height: Kartenhöhe in Pixeln.

        Raises:
            ValueError: Wenn eine Größe nicht positiv ist.
        """
        if map_width <= 0 or map_height <= 0:
            msg = f"Ungültige Kartengröße {map_width}x{map_height}."
            raise ValueError(msg)
        self.map_width = map_width
        self.map_height = map_height
        self.cell_size = max(1, math.ceil(max(map_width, map_height) / MAX_CELLS_PER_SIDE))
        self.columns = math.ceil(map_width / self.cell_size)
        self.rows = math.ceil(map_height / self.cell_size)
        self._cells = bytearray([FOGGED]) * (self.columns * self.rows)

    @property
    def cells(self) -> bytes:
        """Kopie aller Zellen, zeilenweise (0 = aufgedeckt, 255 = verdeckt)."""
        return bytes(self._cells)

    def snapshot(self) -> FogSnapshot:
        """Momentaufnahme zum Speichern."""
        return FogSnapshot(self.columns, self.rows, self.cell_size, bytes(self._cells))

    def restore(self, snapshot: FogSnapshot) -> None:
        """Übernimmt einen gespeicherten Stand.

        Raises:
            ValueError: Der Stand gehört zu einer Karte anderer Größe. Dann
                ändert sich nichts.
        """
        layout = (snapshot.columns, snapshot.rows, snapshot.cell_size)
        if layout != (self.columns, self.rows, self.cell_size):
            msg = "Der gespeicherte Nebel passt nicht zur Größe der Karte."
            raise ValueError(msg)
        self._cells[:] = snapshot.cells

    def is_fogged(self, x: float, y: float) -> bool:
        """Ob der Kartenpunkt (x, y) verdeckt ist. Außerhalb der Karte: ``True``."""
        if not (0 <= x < self.map_width and 0 <= y < self.map_height):
            return True
        column = int(x // self.cell_size)
        row = int(y // self.cell_size)
        return self._cells[row * self.columns + column] == FOGGED

    def revealed_fraction(self) -> float:
        """Anteil der aufgedeckten Zellen (0.0 bis 1.0)."""
        return self._cells.count(REVEALED) / len(self._cells)

    def reveal_all(self) -> None:
        """Deckt die ganze Karte auf."""
        self._cells[:] = bytes(len(self._cells))

    def hide_all(self) -> None:
        """Verdeckt die ganze Karte."""
        self._cells[:] = bytes([FOGGED]) * len(self._cells)

    def reveal_circle(self, x: float, y: float, radius: float) -> CellRect | None:
        """Deckt einen Kreis auf (Pinsel). Gibt den geänderten Bereich zurück."""
        return self._paint_circle(x, y, radius, REVEALED)

    def hide_circle(self, x: float, y: float, radius: float) -> CellRect | None:
        """Verdeckt einen Kreis (Pinsel). Gibt den geänderten Bereich zurück."""
        return self._paint_circle(x, y, radius, FOGGED)

    def reveal_rect(self, x0: float, y0: float, x1: float, y1: float) -> CellRect | None:
        """Deckt ein Rechteck auf; die Ecken dürfen in beliebiger Reihenfolge kommen."""
        return self._paint_rect(x0, y0, x1, y1, REVEALED)

    def reveal_polygon(self, points: Sequence[tuple[float, float]]) -> CellRect | None:
        """Deckt alle Zellen auf, deren Mitte im Polygon liegt.

        Returns:
            Der geänderte Bereich oder ``None``, wenn keine Zelle getroffen wurde.
        """
        if len(points) < MIN_POLYGON_POINTS:
            return None
        size = self.cell_size
        cells = [(x / size, y / size) for x, y in points]
        crossings = self._row_crossings(cells)
        left, right, rows = self.columns, 0, []
        for row, xs in crossings.items():
            xs.sort()
            # Je zwei Schnittpunkte begrenzen ein Stück. Genau auf der Kante bleibt zu.
            for enter, leave in zip(xs[::2], xs[1::2], strict=True):
                start = max(0, math.ceil(enter - 0.5))
                end = min(self.columns, math.ceil(leave - 0.5))
                if start >= end:
                    continue
                base = row * self.columns
                self._cells[base + start : base + end] = bytes([REVEALED]) * (end - start)
                left, right = min(left, start), max(right, end)
                rows.append(row)
        return CellRect(left, min(rows), right, max(rows) + 1) if rows else None

    def _row_crossings(self, cells: Sequence[tuple[float, float]]) -> dict[int, list[float]]:
        """Wo die Kanten eines Polygons die Zeilenmitten schneiden (Zeile -> x-Werte)."""
        crossings: dict[int, list[float]] = {}
        for (x0, y0), (x1, y1) in zip(cells, (*cells[1:], cells[0]), strict=True):
            low, high = min(y0, y1), max(y0, y1)
            # Zeilen, deren Mitte in [low, high) liegt.
            first, last = max(0, math.ceil(low - 0.5)), min(self.rows, math.ceil(high - 0.5))
            for row in range(first, last):
                x = x0 + (row + 0.5 - y0) * (x1 - x0) / (y1 - y0)
                crossings.setdefault(row, []).append(x)
        return crossings

    def hide_rect(self, x0: float, y0: float, x1: float, y1: float) -> CellRect | None:
        """Verdeckt ein Rechteck; die Ecken dürfen in beliebiger Reihenfolge kommen."""
        return self._paint_rect(x0, y0, x1, y1, FOGGED)

    def _clip(self, left: int, top: int, right: int, bottom: int) -> CellRect | None:
        left, top = max(0, left), max(0, top)
        right, bottom = min(self.columns, right), min(self.rows, bottom)
        if left >= right or top >= bottom:
            return None
        return CellRect(left, top, right, bottom)

    def _paint_rect(
        self, x0: float, y0: float, x1: float, y1: float, value: int
    ) -> CellRect | None:
        size = self.cell_size
        area = self._clip(
            int(min(x0, x1) // size),
            int(min(y0, y1) // size),
            math.ceil(max(x0, x1) / size),
            math.ceil(max(y0, y1) / size),
        )
        if area is None:
            return None
        row_bytes = bytes([value]) * (area.right - area.left)
        for row in range(area.top, area.bottom):
            start = row * self.columns + area.left
            self._cells[start : start + len(row_bytes)] = row_bytes
        return area

    def _paint_circle(self, x: float, y: float, radius: float, value: int) -> CellRect | None:
        if radius <= 0:
            return None
        size = self.cell_size
        # Mittelpunkt und Radius in Zellen; geprüft wird jeweils die Zellmitte.
        cx, cy, r = x / size, y / size, radius / size
        area = self._clip(
            math.floor(cx - r), math.floor(cy - r), math.ceil(cx + r), math.ceil(cy + r)
        )
        if area is None:
            return None
        painted = False
        for row in range(area.top, area.bottom):
            dy = row + 0.5 - cy
            if abs(dy) > r:
                continue
            half = math.sqrt(r * r - dy * dy)
            left = max(area.left, math.ceil(cx - half - 0.5))
            right = min(area.right, math.floor(cx + half - 0.5) + 1)
            if left >= right:
                continue
            start = row * self.columns
            self._cells[start + left : start + right] = bytes([value]) * (right - left)
            painted = True
        return area if painted else None
