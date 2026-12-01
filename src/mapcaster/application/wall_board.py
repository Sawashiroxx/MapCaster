"""Anwendungsfall: Wände nachzeichnen, löschen und anzeigen.

Wände gehören zur aktuellen Karte. Eine neue Karte räumt sie ab; Szenen und
Baukasten-Karten bringen ihre Wände mit.
"""

import dataclasses
import logging
from collections.abc import Callable, Iterable

from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.wall import Wall, cut_out, project_onto, snap_to_corner

logger = logging.getLogger(__name__)

# Große Baukasten-Karten haben einige Tausend Wandstücke; mehr deutet auf
# eine manipulierte Datei.
MAX_WALLS = 20_000
# So viele Schritte lassen sich zurücknehmen.
MAX_UNDO = 30
# So nah (Kartenpixel) muss eine eingerastete Tür an der Wandlinie liegen.
ON_WALL_TOLERANCE = 1.0

WallListener = Callable[[tuple[Wall, ...]], None]


class WallError(Exception):
    """Aktion mit Wänden nicht möglich. Die Meldung ist für den Nutzer."""


class WallBoard:
    """Hält die Wände der aktuellen Karte und meldet jede Änderung."""

    def __init__(self) -> None:
        """Startet ohne Karte und ohne Wände."""
        self._walls: list[Wall] = []
        self._history: list[tuple[Wall, ...]] = []
        self._step_listeners: list[Callable[[], None]] = []
        self._has_map = False
        self._listeners: list[WallListener] = []

    @property
    def walls(self) -> tuple[Wall, ...]:
        """Alle Wände in der Reihenfolge, in der sie entstanden sind."""
        return tuple(self._walls)

    @property
    def can_undo(self) -> bool:
        """Ob es etwas zum Zurücknehmen gibt."""
        return bool(self._history)

    def add_step_listener(self, listener: Callable[[], None]) -> None:
        """Meldet künftig jeden neuen Rückgängig-Schritt."""
        self._step_listeners.append(listener)

    def add_listener(self, listener: WallListener) -> None:
        """Meldet künftig jede Änderung an ``listener``."""
        self._listeners.append(listener)

    def start_new_map(self, _battle_map: BattleMap) -> None:
        """Neue Karte: keine Wände."""
        self._has_map = True
        self._walls.clear()
        self._history.clear()
        self._notify()

    def draw(
        self, x0: float, y0: float, x1: float, y1: float, grid: GridSpec | None
    ) -> Wall | None:
        """Zeichnet eine Wand. Mit Raster rasten die Enden an Linienkreuzungen ein.

        Returns:
            Die neue Wand oder ``None``, wenn sie zu kurz wäre (Klick ohne Ziehen).

        Raises:
            WallError: Keine Karte oder zu viele Wände.
        """
        self._require_map()
        if grid is not None:
            x0, y0 = snap_to_corner(x0, y0, grid)
            x1, y1 = snap_to_corner(x1, y1, grid)
        try:
            wall = Wall(x0, y0, x1, y1)
        except ValueError:
            return None
        self._check_room(1)
        self._push()
        self._walls.append(wall)
        self._notify()
        return wall

    def draw_door(
        self,
        ends: tuple[float, float, float, float],
        grid: GridSpec | None,
        tolerance: float,
    ) -> Wall | None:
        """Zeichnet eine geschlossene Tür und schneidet sie in die Wand darunter.

        Mit Raster rasten die Enden an Linienkreuzungen ein, sonst an einer Wand,
        auf der beide Enden (bis auf ``tolerance``) liegen. Tür und Schnitt sind
        zusammen ein Rückgängig-Schritt.

        Returns:
            Die neue Tür oder ``None``, wenn sie zu kurz wäre.

        Raises:
            WallError: Keine Karte oder zu viele Wände.
        """
        self._require_map()
        x0, y0, x1, y1 = ends
        if grid is not None:
            x0, y0 = snap_to_corner(x0, y0, grid)
            x1, y1 = snap_to_corner(x1, y1, grid)
        else:

            def far(wall: Wall) -> float:
                return max(wall.distance_to(x0, y0), wall.distance_to(x1, y1))

            host = min((w for w in self._walls if not w.door), key=far, default=None)
            if host is not None and far(host) <= tolerance:
                x0, y0 = project_onto(host, x0, y0)
                x1, y1 = project_onto(host, x1, y1)
        try:
            door = Wall(x0, y0, x1, y1, door=True)
        except ValueError:
            return None
        walls: list[Wall] = []
        for wall in self._walls:
            rest = cut_out(wall, door, ON_WALL_TOLERANCE)
            if not wall.door:
                walls.extend(rest)
            elif rest == (wall,):
                # Eine Tür an derselben Stelle wird ersetzt, sonst lägen zwei
                # übereinander und beim Öffnen bliebe eine zu.
                walls.append(wall)
        walls.append(door)
        if len(walls) > MAX_WALLS:
            msg = f"Mehr als {MAX_WALLS} Wände gehen nicht."
            raise WallError(msg)
        self._push()
        self._walls = walls
        self._notify()
        return door

    def erase_near(self, x: float, y: float, tolerance: float) -> bool:
        """Löscht die Wand, die dem Punkt am nächsten ist, wenn sie nah genug liegt."""
        if not self._walls:
            return False
        nearest = min(self._walls, key=lambda wall: wall.distance_to(x, y))
        if nearest.distance_to(x, y) > tolerance:
            return False
        self._push()
        self._walls.remove(nearest)
        self._notify()
        return True

    def toggle_door_near(self, x: float, y: float, tolerance: float) -> Wall | None:
        """Öffnet oder schließt die Tür, die dem Punkt am nächsten ist.

        Eine verschlossene Tür wird beim Öffnen aufgeschlossen, eine Geheimtür
        ist danach keine mehr.

        Returns:
            Die Tür im neuen Zustand oder ``None``, wenn keine Tür nah genug liegt.
        """
        return self._change_door(
            x,
            y,
            tolerance,
            lambda door: dataclasses.replace(door, open=not door.open, locked=False, secret=False),
        )

    def toggle_lock_near(self, x: float, y: float, tolerance: float) -> Wall | None:
        """Verschließt die Tür am Punkt oder schließt sie auf. Eine offene Tür wird dabei zu.

        Returns:
            Die Tür im neuen Zustand oder ``None``, wenn keine Tür nah genug liegt.
        """
        return self._change_door(
            x,
            y,
            tolerance,
            lambda door: dataclasses.replace(door, open=False, locked=not door.locked),
        )

    def toggle_secret_near(self, x: float, y: float, tolerance: float) -> Wall | None:
        """Macht die Tür am Punkt zur Geheimtür oder wieder zur normalen Tür.

        Eine offene Tür wird dabei zu.

        Returns:
            Die Tür im neuen Zustand oder ``None``, wenn keine Tür nah genug liegt.
        """
        return self._change_door(
            x,
            y,
            tolerance,
            lambda door: dataclasses.replace(door, open=False, secret=not door.secret),
        )

    def _change_door(
        self, x: float, y: float, tolerance: float, change: Callable[[Wall], Wall]
    ) -> Wall | None:
        doors = [(index, wall) for index, wall in enumerate(self._walls) if wall.door]
        if not doors:
            return None
        index, door = min(doors, key=lambda item: item[1].distance_to(x, y))
        if door.distance_to(x, y) > tolerance:
            return None
        changed = change(door)
        self._push()
        self._walls[index] = changed
        state = "offen" if changed.open else "verschlossen" if changed.locked else "zu"
        state += ", geheim" if changed.secret else ""
        logger.info("Tür jetzt %s.", state)
        self._notify()
        return changed

    def undo(self) -> bool:
        """Nimmt die letzte Änderung zurück (Zeichnen, Löschen, Tür oder Schloss).

        Returns:
            ``True``, wenn etwas zurückgenommen wurde.
        """
        if not self._history:
            return False
        self._walls = list(self._history.pop())
        self._notify()
        return True

    def clear(self) -> None:
        """Entfernt alle Wände."""
        if self._walls:
            self._push()
            self._walls.clear()
            self._notify()

    def restore(self, walls: Iterable[Wall]) -> None:
        """Übernimmt die Wände einer Szene oder Baukasten-Karte.

        Raises:
            WallError: Keine Karte oder zu viele Wände.
        """
        self._require_map()
        restored = list(walls)
        if len(restored) > MAX_WALLS:
            msg = f"Mehr als {MAX_WALLS} Wände gehen nicht."
            raise WallError(msg)
        self._walls = restored
        # Geladene Wände sind ein neuer Anfang: Zurück geht nicht davor.
        self._history.clear()
        logger.info("%d Wände übernommen.", len(restored))
        self._notify()

    def _require_map(self) -> None:
        if not self._has_map:
            msg = "Erst eine Karte öffnen, dann Wände zeichnen."
            raise WallError(msg)

    def _check_room(self, extra: int) -> None:
        if len(self._walls) + extra > MAX_WALLS:
            msg = f"Mehr als {MAX_WALLS} Wände gehen nicht."
            raise WallError(msg)

    def _push(self) -> None:
        """Merkt sich den Stand vor einer Änderung (höchstens :data:`MAX_UNDO`)."""
        self._history.append(self.walls)
        del self._history[:-MAX_UNDO]
        for listener in self._step_listeners:
            listener()

    def _notify(self) -> None:
        walls = self.walls
        for listener in self._listeners:
            listener(walls)
