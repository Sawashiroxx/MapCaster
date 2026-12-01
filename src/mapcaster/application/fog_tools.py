"""Anwendungsfall: Fog of War mit Werkzeugen bearbeiten.

Hält den Nebel der aktuellen Karte, das gewählte Werkzeug und die
Pinselgröße und informiert alle Ansichten nach jeder Änderung.
"""

import logging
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

    def add_listener(self, listener: FogListener) -> None:
        """Registriert eine Funktion, die nach jeder Änderung den Nebel bekommt."""
        self._listeners.append(listener)

    def start_new_map(self, battle_map: BattleMap) -> None:
        """Legt für eine neue Karte komplett verdeckten Nebel an.

        Args:
            battle_map: Die neu geladene Karte.
        """
        self._fog = FogLayer(battle_map.width, battle_map.height)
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
        self._notify()

    def brush_at(self, x: float, y: float) -> None:
        """Wendet den Pinsel an einem Kartenpunkt an (beim Klicken und Ziehen).

        Bei einem Rechteck-Werkzeug passiert nichts.
        """
        if self._fog is None or not self._tool.is_brush:
            return
        if self._tool.reveals:
            changed = self._fog.reveal_circle(x, y, self._brush_radius)
        else:
            changed = self._fog.hide_circle(x, y, self._brush_radius)
        if changed is not None:
            self._notify()

    def apply_rect(self, x0: float, y0: float, x1: float, y1: float) -> None:
        """Wendet ein aufgezogenes Rechteck an (nur bei Rechteck-Werkzeugen)."""
        if self._fog is None or self._tool.is_brush:
            return
        if self._tool.reveals:
            changed = self._fog.reveal_rect(x0, y0, x1, y1)
        else:
            changed = self._fog.hide_rect(x0, y0, x1, y1)
        if changed is not None:
            self._notify()

    def reveal_all(self) -> None:
        """Deckt die ganze Karte auf."""
        if self._fog is not None:
            self._fog.reveal_all()
            self._notify()

    def hide_all(self) -> None:
        """Verdeckt die ganze Karte."""
        if self._fog is not None:
            self._fog.hide_all()
            self._notify()

    def _notify(self) -> None:
        # Wird nur aufgerufen, wenn es Nebel gibt (siehe Aufrufer).
        assert self._fog is not None
        for listener in self._listeners:
            listener(self._fog)
