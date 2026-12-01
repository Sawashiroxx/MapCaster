"""Anwendungsfall: Flächen für Zauber auf der Karte und Entfernungen messen.

Flächen gelten nur für den Moment: Sie werden nicht mit der Szene gesichert,
und eine neue Karte räumt sie ab.
"""

from collections.abc import Callable

from mapcaster.domain.area import Area, AreaShape, snap_to_half_fields
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec

# Mehr ist auf dem Tisch nicht mehr zu erkennen; die älteste fällt dann weg.
MAX_AREAS = 20

AreaListener = Callable[[tuple[Area, ...]], None]


class AreaBoard:
    """Hält die liegenden Flächen und die, die gerade gezogen wird."""

    def __init__(self) -> None:
        """Startet ohne Flächen, mit dem Maßband."""
        self.shape = AreaShape.MEASURE
        self._areas: list[Area] = []
        self._preview: Area | None = None
        self._step_listeners: list[Callable[[], None]] = []
        self._listeners: list[AreaListener] = []

    @property
    def areas(self) -> tuple[Area, ...]:
        """Alle Flächen, die gezogene zuletzt."""
        return (*self._areas, *(() if self._preview is None else (self._preview,)))

    @property
    def placed(self) -> tuple[Area, ...]:
        """Nur die liegenden Flächen."""
        return tuple(self._areas)

    def add_step_listener(self, listener: Callable[[], None]) -> None:
        """Meldet künftig jeden neuen Rückgängig-Schritt."""
        self._step_listeners.append(listener)

    def add_listener(self, listener: AreaListener) -> None:
        """Meldet künftig jede Änderung an ``listener``."""
        self._listeners.append(listener)

    def start_new_map(self, _battle_map: BattleMap) -> None:
        """Neue Karte: alle Flächen weg."""
        self._areas.clear()
        self._preview = None
        self._notify()

    def preview(self, ends: tuple[float, float, float, float], grid: GridSpec) -> None:
        """Zeigt die Fläche, die gerade gezogen wird."""
        self._preview = self._build(ends, grid)
        self._notify()

    def cancel(self) -> None:
        """Ziehen abgebrochen."""
        if self._preview is not None:
            self._preview = None
            self._notify()

    def finish(self, ends: tuple[float, float, float, float], grid: GridSpec) -> Area | None:
        """Losgelassen: Die Fläche bleibt liegen, das Maßband verschwindet.

        Returns:
            Die liegende Fläche oder ``None`` (Maßband oder zu klein).
        """
        area = self._build(ends, grid)
        self._preview = None
        keep = area.shape is not AreaShape.MEASURE and bool(area.outline(grid))
        if keep:
            self._areas.append(area)
            del self._areas[:-MAX_AREAS]
            for listener in self._step_listeners:
                listener()
        self._notify()
        return area if keep else None

    def undo(self) -> bool:
        """Nimmt die letzte Fläche weg (auch als Rückgängig).

        Returns:
            ``True``, wenn es eine gab.
        """
        if not self._areas:
            return False
        self._areas.pop()
        self._notify()
        return True

    def clear(self) -> None:
        """Nimmt alle Flächen weg."""
        if self._areas:
            self._areas.clear()
            self._notify()

    def _build(self, ends: tuple[float, float, float, float], grid: GridSpec) -> Area:
        x0, y0, x1, y1 = ends
        x0, y0 = snap_to_half_fields(x0, y0, grid)
        if self.shape is AreaShape.MEASURE:
            x1, y1 = snap_to_half_fields(x1, y1, grid)
        return Area(self.shape, x0, y0, x1, y1)

    def _notify(self) -> None:
        areas = self.areas
        for listener in self._listeners:
            listener(areas)
