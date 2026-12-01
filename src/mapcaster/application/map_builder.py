"""Der Karten-Baukasten: Werkzeug wählen, Felder malen, rückgängig machen.

Ein "Strich" ist alles zwischen Maustaste drücken und loslassen. Rückgängig
nimmt immer einen ganzen Strich zurück, nicht jedes einzelne Feld.
"""

from collections.abc import Callable

from mapcaster.domain.tile_map import Anchor, Prop, Terrain, TileMap

DEFAULT_COLUMNS = 25
DEFAULT_ROWS = 18
MAX_UNDO = 50

# Werkzeug: Untergrund malen oder Objekt setzen.
Tool = Terrain | Prop
BuilderListener = Callable[[TileMap], None]


class MapBuilder:
    """Hält die Karte im Bau, das Werkzeug und die Rückgängig-Liste."""

    def __init__(self, columns: int = DEFAULT_COLUMNS, rows: int = DEFAULT_ROWS) -> None:
        """Startet mit einer leeren Karte (alles Fels) und dem Werkzeug Steinboden."""
        self._map = TileMap(columns, rows)
        self._tool: Tool = Terrain.STONE
        self._undo: list[TileMap] = []
        self._stroke_open = False
        self._stroke_saved = False
        self._listeners: list[BuilderListener] = []

    @property
    def tile_map(self) -> TileMap:
        """Die aktuelle Karte (nicht von außen ändern, sondern über diese Klasse)."""
        return self._map

    @property
    def tool(self) -> Tool:
        """Das gewählte Werkzeug."""
        return self._tool

    @tool.setter
    def tool(self, tool: Tool) -> None:
        self._tool = tool

    @property
    def can_undo(self) -> bool:
        """Ob es etwas rückgängig zu machen gibt."""
        return bool(self._undo)

    def add_listener(self, listener: BuilderListener) -> None:
        """Meldet künftig jede Änderung der Karte an ``listener``."""
        self._listeners.append(listener)

    def new_map(self, columns: int, rows: int) -> None:
        """Neue, leere Karte. Die Rückgängig-Liste wird geleert.

        Raises:
            TileMapError: Ungültige Größe. Dann bleibt die alte Karte.
        """
        self.load(TileMap(columns, rows))

    def load(self, tile_map: TileMap) -> None:
        """Übernimmt eine fertige Karte (z. B. aus einer Datei)."""
        self._map = tile_map
        self._undo.clear()
        self._stroke_saved = False
        self._notify()

    def begin_stroke(self) -> None:
        """Maustaste gedrückt: ab jetzt gehört alles zu einem Strich."""
        self._stroke_open = True
        self._stroke_saved = False

    def end_stroke(self) -> None:
        """Maustaste losgelassen."""
        self._stroke_open = False

    def paint(self, column: int, row: int) -> None:
        """Wendet das Werkzeug auf ein Feld an."""
        self._apply(lambda target: self._paint_on(target, column, row))

    def erase(self, column: int, row: int) -> None:
        """Radiert ein Feld: erst das Objekt, gibt es keins, wird es Fels."""
        self._apply(lambda target: self._erase_on(target, column, row))

    def paint_rect(self, first: tuple[int, int], last: tuple[int, int]) -> None:
        """Wendet das Werkzeug auf ein Rechteck an (ein Schritt)."""

        def change(target: TileMap) -> bool:
            cells = _rect_cells(first, last, target)
            return any([self._paint_on(target, *cell) for cell in cells])

        self._apply(change)

    def erase_rect(self, first: tuple[int, int], last: tuple[int, int]) -> None:
        """Macht ein Rechteck samt Objekten zu Fels (ein Schritt)."""

        def change(target: TileMap) -> bool:
            cells = _rect_cells(first, last, target)
            return any([target.set_terrain(*cell, Terrain.ROCK) for cell in cells])

        self._apply(change)

    def fill(self, column: int, row: int) -> None:
        """Füllt die zusammenhängende Fläche; ein Objekt kommt nur auf das eine Feld."""

        def change(target: TileMap) -> bool:
            if isinstance(self._tool, Prop):
                return self._paint_on(target, column, row)
            cells = target.same_area(column, row)
            return any([self._paint_on(target, *cell) for cell in cells])

        self._apply(change)

    def clear_area(self, column: int, row: int) -> None:
        """Macht die zusammenhängende Fläche samt Objekten zu Fels."""

        def change(target: TileMap) -> bool:
            cells = target.same_area(column, row)
            return any([target.set_terrain(*cell, Terrain.ROCK) for cell in cells])

        self._apply(change)

    def resize(self, columns: int, rows: int, anchor: Anchor) -> None:
        """Ändert die Größe; das Gebaute bleibt. Lässt sich rückgängig machen.

        Raises:
            TileMapError: Ungültige Größe. Dann bleibt alles, wie es war.
        """
        if (columns, rows) == (self._map.columns, self._map.rows):
            return
        resized = self._map.resized(columns, rows, anchor)
        self._remember(self._map)
        self._map = resized
        self._stroke_saved = False
        self._notify()

    def undo(self) -> bool:
        """Nimmt den letzten Strich zurück.

        Returns:
            ``True``, wenn es etwas zurückzunehmen gab.
        """
        if not self._undo:
            return False
        self._map = self._undo.pop()
        # Wird der Strich danach fortgesetzt, zählt der Rest als eigener Schritt.
        self._stroke_saved = False
        self._notify()
        return True

    def _paint_on(self, target: TileMap, column: int, row: int) -> bool:
        if isinstance(self._tool, Terrain):
            return target.set_terrain(column, row, self._tool)
        return target.set_prop(column, row, self._tool)

    @staticmethod
    def _erase_on(target: TileMap, column: int, row: int) -> bool:
        if target.prop(column, row) is not None:
            return target.set_prop(column, row, None)
        return target.set_terrain(column, row, Terrain.ROCK)

    def _apply(self, change: Callable[[TileMap], bool]) -> None:
        # Erst auf einer Kopie probieren: Nur echte Änderungen landen in der
        # Rückgängig-Liste, und die Kopie wird nur einmal pro Strich gemacht.
        before = self._map.copy()
        if not change(self._map):
            return
        if not (self._stroke_open and self._stroke_saved):
            self._remember(before)
            self._stroke_saved = True
        self._notify()

    def _remember(self, before: TileMap) -> None:
        self._undo.append(before)
        del self._undo[:-MAX_UNDO]

    def _notify(self) -> None:
        for listener in self._listeners:
            listener(self._map)


def _rect_cells(
    first: tuple[int, int], last: tuple[int, int], target: TileMap
) -> list[tuple[int, int]]:
    """Felder zwischen zwei Ecken (beide eingeschlossen), soweit sie auf der Karte liegen."""
    (x0, y0), (x1, y1) = first, last
    return [
        (column, row)
        for row in range(max(0, min(y0, y1)), min(target.rows - 1, max(y0, y1)) + 1)
        for column in range(max(0, min(x0, x1)), min(target.columns - 1, max(x0, x1)) + 1)
    ]
