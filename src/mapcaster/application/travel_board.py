"""Der Reiseweg auf der Weltkarte am Tisch.

Nur wenn die aktuelle Karte eine Weltkarte aus dem Welt-Baukasten ist, kennt
MapCaster die Waben. Der DM klickt die Waben an, durch die die Gruppe zieht;
dazwischen wird der kürzeste Weg ergänzt.
"""

import dataclasses
import logging
from collections.abc import Callable

from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.hex_map import Cell, hex_at, hex_line
from mapcaster.domain.travel import MAX_ROUTE_CELLS, Route, WorldGrid

logger = logging.getLogger(__name__)

TravelListener = Callable[[WorldGrid | None, Route], None]


class TravelBoard:
    """Hält Wabenraster und Reiseweg der Weltkarte am Tisch."""

    def __init__(self) -> None:
        """Startet ohne Weltkarte."""
        self._world: WorldGrid | None = None
        self._route = Route()
        self._listeners: list[TravelListener] = []

    @property
    def world(self) -> WorldGrid | None:
        """Wabenraster der Weltkarte oder ``None`` bei anderen Karten."""
        return self._world

    @property
    def route(self) -> Route:
        """Der Reiseweg."""
        return self._route

    def add_listener(self, listener: TravelListener) -> None:
        """Meldet jede Änderung."""
        self._listeners.append(listener)

    def start_new_map(self, _battle_map: BattleMap) -> None:
        """Neue Karte: Bis jemand anderes sagt, ist sie keine Weltkarte."""
        self.restore(None, Route(hexes_per_day=self._route.hexes_per_day))

    def set_world(self, world: WorldGrid) -> None:
        """Die aktuelle Karte ist eine Weltkarte mit diesem Raster; der Weg beginnt neu."""
        self.restore(world, Route(hexes_per_day=self._route.hexes_per_day))

    def restore(self, world: WorldGrid | None, route: Route) -> None:
        """Übernimmt Raster und Weg (z. B. aus einer Szene)."""
        if world is None or not all(world.contains(cell) for cell in route.cells):
            route = Route(hexes_per_day=route.hexes_per_day)
        self._set(world, route)

    def click(self, x: float, y: float) -> None:
        """Wabe am Kartenpunkt anklicken: Weg dorthin verlängern.

        Ein Klick auf die vorletzte Wabe nimmt den letzten Schritt zurück.
        """
        world = self._world
        if world is None:
            return
        cell = hex_at(x, y, world.hex_size)
        if not world.contains(cell):
            return
        cells = self._route.cells
        if not cells:
            self._set_cells((cell,))
        elif len(cells) > 1 and cell == cells[-2]:
            self.step_back()
        elif cell != cells[-1]:
            added = tuple(hex_line(cells[-1], cell, world.contains)[1:])
            self._set_cells((cells + added)[-MAX_ROUTE_CELLS:])

    def step_back(self) -> None:
        """Nimmt die letzte Wabe weg."""
        if self._route.cells:
            self._set_cells(self._route.cells[:-1])

    def clear(self) -> None:
        """Reise löschen (die Weltkarte bleibt)."""
        self._set_cells(())

    def set_speed(self, hexes_per_day: int) -> None:
        """Wie viele Waben die Gruppe am Tag schafft.

        Raises:
            ValueError: Wert außerhalb des Erlaubten.
        """
        self._set(self._world, dataclasses.replace(self._route, hexes_per_day=hexes_per_day))

    def _set_cells(self, cells: tuple[Cell, ...]) -> None:
        self._set(self._world, dataclasses.replace(self._route, cells=cells))

    def _set(self, world: WorldGrid | None, route: Route) -> None:
        if (world, route) == (self._world, self._route):
            return
        self._world, self._route = world, route
        logger.debug("Reise: %d Waben, %.1f Tage.", route.steps, route.days)
        for listener in list(self._listeners):
            listener(world, route)
