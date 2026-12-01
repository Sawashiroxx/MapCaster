"""Dunkelheit und Licht (Teil der Composition Root wie ``app.py``).

Anfangs ist es taghell. Stellt der DM Dunkelheit ein, leuchten Figuren mit
Licht; Wände werfen Schatten. Gezeichnet wird nur bei Änderungen neu.
"""

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.lighting import Light, LightPlan
from mapcaster.application.map_session import MapSession
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow
from mapcaster.ui.light_image import darkness_image

if TYPE_CHECKING:
    from mapcaster.app import Workspace


class LightingController(QObject):
    """Hält die Dunkelheit in beiden Fenstern aktuell."""

    def __init__(
        self,
        dm_window: DmWindow,
        beamer_window: BeamerWindow,
        session: MapSession,
        tools: Workspace,
    ) -> None:
        """Verbindet Regler, Figuren, Wände und Raster."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._beamer = beamer_window
        self._session = session
        self._tools = tools
        self._plan = LightPlan()
        self._shown: tuple[tuple[int, int], int, tuple[Light, ...]] | None = None
        dm_window.table_panel.darkness_changed.connect(tools.table.set_darkness)
        tools.table.add_listener(lambda _state: self.refresh())
        tools.tokens.add_listener(lambda _state: self.refresh())
        tools.walls.add_listener(lambda _walls: self.refresh())

    def refresh(self) -> None:
        """Rechnet die Dunkelheit neu, wenn sich etwas geändert hat."""
        state = self._tools.table.state
        self._dm.table_panel.show_darkness(state.darkness)
        tokens = self._tools.tokens.tokens
        carries_light = any(token.light > 0 and token.acts for token in tokens)
        self._dm.table_panel.show_light_hint(carries_light and state.darkness == 0)
        battle_map = self._session.current_map
        wanted = None
        if battle_map is not None and state.darkness > 0:
            lights = self._plan.lights(tokens, self._tools.walls.walls, state.grid)
            wanted = ((battle_map.width, battle_map.height), state.darkness, lights)
        if wanted == self._shown:
            return
        self._shown = wanted
        image = None if wanted is None else darkness_image(*wanted)
        self._dm.map_view.set_darkness(image)
        self._beamer.map_view.set_darkness(image)


def connect_lighting(
    dm_window: DmWindow, beamer_window: BeamerWindow, session: MapSession, tools: Workspace
) -> LightingController:
    """Richtet Dunkelheit und Licht ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    return LightingController(dm_window, beamer_window, session, tools)
