"""Anwendungsfall: Fog of War mit Werkzeugen bearbeiten.

Hält den Nebel der aktuellen Karte, das gewählte Werkzeug und die
Pinselgröße und informiert alle Ansichten nach jeder Änderung.

Rückgängig: Vor jeder Änderung (ein ganzer Pinselstrich, ein Rechteck,
"Alles auf/zu") wird der Nebel komprimiert gesichert. Komprimiert, weil ein
großer Nebel roh 4 MB hat, meist aber nur wenige KB ergibt.
"""

import logging
import zlib
from collections.abc import Callable
from enum import Enum

from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.fog import FogLayer, FogSnapshot

logger = logging.getLogger(__name__)

FogListener = Callable[[FogLayer], None]

# Pinselgröße als Radius in Kartenpixeln.
MIN_BRUSH_RADIUS = 5
MAX_BRUSH_RADIUS = 1000
DEFAULT_BRUSH_RADIUS = 60
# So viele Schritte lassen sich zurücknehmen.
MAX_UNDO = 30


class FogTool(Enum):
    """Die Werkzeuge für den Nebel."""

    REVEAL_BRUSH = "reveal_brush"
    HIDE_BRUSH = "hide_brush"
    REVEAL_RECT = "reveal_rect"
    HIDE_RECT = "hide_rect"

    @property
    def is_brush(self) -> bool:
        """Pinsel (malt beim Ziehen) statt Rechteck (Aufziehen, dann anwenden)."""
        return self in {FogTool.REVEAL_BRUSH, FogTool.HIDE_BRUSH}

    @property
    def reveals(self) -> bool:
        """Deckt auf (statt zu verdecken)."""
        return self in {FogTool.REVEAL_BRUSH, FogTool.REVEAL_RECT}


class FogEditor:
    """Bearbeitet den Nebel der aktuellen Karte."""

    def __init__(self) -> None:
        """Startet ohne Karte, mit Aufdeck-Pinsel."""
        self._fog: FogLayer | None = None
        self._tool = FogTool.REVEAL_BRUSH
        self._brush_radius = DEFAULT_BRUSH_RADIUS
        self._listeners: list[FogListener] = []
        self._history: list[bytes] = []
        # Beim Pinsel wird erst beim ersten echten Pinselpunkt eines Strichs gesichert.
        self._stroke_saved = True

    @property
    def fog(self) -> FogLayer | None:
        """Der Nebel der aktuellen Karte oder ``None`` ohne Karte."""
        return self._fog

    @property
    def tool(self) -> FogTool:
        """Das aktive Werkzeug."""
        return self._tool

    @tool.setter
    def tool(self, tool: FogTool) -> None:
        self._tool = tool

    @property
    def brush_radius(self) -> int:
        """Pinselradius in Kartenpixeln."""
        return self._brush_radius

    @brush_radius.setter
    def brush_radius(self, radius: int) -> None:
        # Auf den erlaubten Bereich begrenzen statt Fehler werfen: kommt vom Regler.
        self._brush_radius = max(MIN_BRUSH_RADIUS, min(MAX_BRUSH_RADIUS, int(radius)))

    @property
    def can_undo(self) -> bool:
        """Ob es etwas zum Zurücknehmen gibt."""
        return bool(self._history)

    def begin_stroke(self) -> None:
        """Ein neuer Pinselstrich beginnt (Maustaste gedrückt)."""
        self._stroke_saved = False

    def undo(self) -> bool:
        """Nimmt die letzte Änderung zurück.

        Returns:
            ``True``, wenn etwas zurückgenommen wurde.
        """
        if self._fog is None or not self._history:
            return False
        snapshot = self._fog.snapshot()
        cells = zlib.decompress(self._history.pop())
        self._fog.restore(FogSnapshot(snapshot.columns, snapshot.rows, snapshot.cell_size, cells))
        logger.info("Nebel: letzte Änderung zurückgenommen (%d übrig).", len(self._history))
        self._notify()
        return True

    def _push(self, cells: bytes) -> None:
        """Sichert einen Stand vor einer Änderung (höchstens :data:`MAX_UNDO`)."""
        self._history.append(zlib.compress(cells, 1))
        del self._history[:-MAX_UNDO]

    def add_listener(self, listener: FogListener) -> None:
        """Registriert eine Funktion, die nach jeder Änderung den Nebel bekommt."""
        self._listeners.append(listener)

    def start_new_map(self, battle_map: BattleMap) -> None:
        """Legt für eine neue Karte komplett verdeckten Nebel an.

        Args:
            battle_map: Die neu geladene Karte.
        """
        self._fog = FogLayer(battle_map.width, battle_map.height)
        self._history.clear()
        logger.info(
            "Fog of War für %s: %dx%d Zellen à %d px",
            battle_map.source.name,
            self._fog.columns,
            self._fog.rows,
            self._fog.cell_size,
        )
        self._notify()

    def restore(self, snapshot: FogSnapshot) -> None:
        """Übernimmt gespeicherten Nebel für die aktuelle Karte.

        Raises:
            ValueError: Keine Karte geladen oder der Nebel passt nicht zur Karte.
        """
        if self._fog is None:
            msg = "Ohne Karte gibt es keinen Nebel zum Wiederherstellen."
            raise ValueError(msg)
        self._fog.restore(snapshot)
        # Eine geladene Szene ist ein neuer Anfang: Zurück geht nicht davor.
        self._history.clear()
        self._notify()

    def brush_at(self, x: float, y: float) -> None:
        """Wendet den Pinsel an einem Kartenpunkt an (beim Klicken und Ziehen).

        Bei einem Rechteck-Werkzeug passiert nichts.
        """
        if self._fog is None or not self._tool.is_brush:
            return
        before = None if self._stroke_saved else self._fog.cells
        if self._tool.reveals:
            changed = self._fog.reveal_circle(x, y, self._brush_radius)
        else:
            changed = self._fog.hide_circle(x, y, self._brush_radius)
        if changed is None:
            return
        if before is not None:
            self._push(before)
            self._stroke_saved = True
        self._notify()

    def apply_rect(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """Wendet ein aufgezogenes Rechteck an (nur bei Rechteck-Werkzeugen)."""
        if self._fog is None or self._tool.is_brush:
            return
        before = self._fog.cells
        if self._tool.reveals:
            changed = self._fog.reveal_rect(x0, y0, x1, y1)
        else:
            changed = self._fog.hide_rect(x0, y0, x1, y1)
        if changed is not None:
            self._push(before)
            self._notify()

    def reveal_all(self) -> None:
        """Deckt die ganze Karte auf."""
        if self._fog is not None:
            self._push(self._fog.cells)
            self._fog.reveal_all()
            self._notify()

    def hide_all(self) -> None:
        """Verdeckt die ganze Karte."""
        if self._fog is not None:
            self._push(self._fog.cells)
            self._fog.hide_all()
            self._notify()

    def _notify(self) -> None:
        # Wird nur aufgerufen, wenn es Nebel gibt (siehe Aufrufer).
        assert self._fog is not None
        for listener in self._listeners:
            listener(self._fog)
