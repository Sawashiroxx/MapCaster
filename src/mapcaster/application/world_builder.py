"""Der Welt-Baukasten: Gelände malen, Orte setzen, Waben benennen, rückgängig machen.

Wie im Karten-Baukasten ist ein "Strich" alles zwischen Maustaste drücken
und loslassen; Rückgängig nimmt einen ganzen Strich zurück.
"""

from collections.abc import Callable

from mapcaster.domain.hex_map import Cell, HexMap, HexTerrain, Site, Way

DEFAULT_COLUMNS = 40
DEFAULT_ROWS = 30
MAX_UNDO = 50

# Werkzeug: Gelände malen, Ort setzen oder Straße/Fluss ziehen.
WorldTool = HexTerrain | Site | Way
WorldListener = Callable[[HexMap], None]


class WorldBuilder:
    """Hält die Weltkarte im Bau, das Werkzeug und die Rückgängig-Liste."""

    def __init__(self, columns: int = DEFAULT_COLUMNS, rows: int = DEFAULT_ROWS) -> None:
        """Startet mit einem Meer und dem Werkzeug Ebene."""
        self._map = HexMap(columns, rows)
        self._tool: WorldTool = HexTerrain.PLAINS
        self._undo: list[HexMap] = []
        self._stroke_open = False
        self._stroke_saved = False
        # Letzte Wabe des Strichs: Straßen und Flüsse verbinden sie mit der nächsten.
        self._last_cell: Cell | None = None
        self._listeners: list[WorldListener] = []

    @property
    def hex_map(self) -> HexMap:
        """Die aktuelle Karte (nicht von außen ändern, sondern über diese Klasse)."""
        return self._map

    @property
    def tool(self) -> WorldTool:
        """Das gewählte Werkzeug."""
        return self._tool

    @tool.setter
    def tool(self, tool: WorldTool) -> None:
        self._tool = tool

    @property
    def can_undo(self) -> bool:
        """Ob es etwas rückgängig zu machen gibt."""
        return bool(self._undo)

    def add_listener(self, listener: WorldListener) -> None:
        """Meldet künftig jede Änderung der Karte."""
        self._listeners.append(listener)

    def new_map(self, columns: int, rows: int) -> None:
        """Neue Karte (ganz Meer); die Rückgängig-Liste wird geleert.

        Raises:
            HexMapError: Ungültige Größe. Dann bleibt die alte Karte.
        """
        self.load(HexMap(columns, rows))

    def load(self, hex_map: HexMap) -> None:
        """Übernimmt eine fertige Karte (z. B. aus einer Datei)."""
        self._map = hex_map
        self._undo.clear()
        self._stroke_saved = False
        self._notify()

    def begin_stroke(self) -> None:
        """Maustaste gedrückt: ab jetzt gehört alles zu einem Strich."""
        self._stroke_open = True
        self._stroke_saved = False
        self._last_cell = None

    def end_stroke(self) -> None:
        """Maustaste losgelassen."""
        self._stroke_open = False
        self._last_cell = None

    def paint(self, column: int, row: int) -> None:
        """Wendet das Werkzeug auf eine Wabe an.

        Straße und Fluss verbinden die Wabe mit der vorigen des Strichs.
        """
        tool = self._tool
        if isinstance(tool, Way):
            last, self._last_cell = self._last_cell, (column, row)
            if last is not None:
                self._apply(lambda target: target.set_way(tool, last, (column, row)))
            return
        self._apply(lambda target: self._paint_on(target, column, row))

    def erase(self, column: int, row: int) -> None:
        """Radiert: erst den Ort, gibt es keinen, wird die Wabe Meer."""

        def change(target: HexMap) -> bool:
            if isinstance(self._tool, Way):
                # Mit Straße/Fluss in der Hand: nur diese Art an der Wabe wegnehmen.
                return target.clear_ways_at(self._tool, (column, row))
            if target.site(column, row) is not None:
                return target.set_site(column, row, None)
            return target.set_terrain(column, row, HexTerrain.SEA)

        self._apply(change)

    def fill(self, column: int, row: int) -> None:
        """Füllt die zusammenhängende Fläche; ein Ort kommt nur auf die eine Wabe."""

        def change(target: HexMap) -> bool:
            if not isinstance(self._tool, HexTerrain):
                return self._paint_on(target, column, row)
            cells = target.same_area(column, row)
            return any([target.set_terrain(*cell, self._tool) for cell in cells])

        self._apply(change)

    def name(self, column: int, row: int, text: str) -> None:
        """Benennt eine Wabe ("" entfernt den Namen); ein eigener Schritt.

        Raises:
            HexMapError: Name zu lang.
        """
        self._apply(lambda target: target.set_label(column, row, text))

    def link(self, column: int, row: int, path: str) -> None:
        """Verknüpft eine Wabe mit einer Szene ("" entfernt); ein eigener Schritt."""
        self._apply(lambda target: target.set_link(column, row, path))

    def undo(self) -> bool:
        """Nimmt den letzten Strich zurück.

        Returns:
            ``True``, wenn es etwas zurückzunehmen gab.
        """
        if not self._undo:
            return False
        self._map = self._undo.pop()
        self._stroke_saved = False
        self._notify()
        return True

    def _paint_on(self, target: HexMap, column: int, row: int) -> bool:
        if isinstance(self._tool, HexTerrain):
            return target.set_terrain(column, row, self._tool)
        if isinstance(self._tool, Site):
            return target.set_site(column, row, self._tool)
        return False

    def _apply(self, change: Callable[[HexMap], bool]) -> None:
        before = self._map.copy()
        if not change(self._map):
            return
        if not (self._stroke_open and self._stroke_saved):
            self._undo.append(before)
            del self._undo[:-MAX_UNDO]
            self._stroke_saved = True
        self._notify()

    def _notify(self) -> None:
        for listener in self._listeners:
            listener(self._map)
