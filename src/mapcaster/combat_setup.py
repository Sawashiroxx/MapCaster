"""Steckt die Kampf-Werkzeuge zusammen (Teil der Composition Root wie ``app.py``).

Messen und Flächen für Zauber, auf Wunsch eingeblendet. Auf dem Tisch liegen
die Flächen unter dem Nebel, verraten also nichts Verdecktes.
"""

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.map_session import MapSession
from mapcaster.application.settings_service import SettingsService
from mapcaster.domain.area import Area, AreaShape
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace


class CombatController(QObject):
    """Verbindet Fläche "Kampf", Karte und :class:`AreaBoard`."""

    def __init__(
        self,
        dm_window: DmWindow,
        beamer_window: BeamerWindow,
        tools: Workspace,
        service: SettingsService,
    ) -> None:
        """Verbindet alles und blendet die Werkzeuge ein, wenn sie an waren."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._beamer = beamer_window
        self._tools = tools
        self._service = service
        board = tools.areas
        board.add_listener(self._refresh)
        # Neue Feldgröße: Flächen wachsen mit.
        tools.table.add_listener(lambda _state: self._refresh(board.areas))
        panel = dm_window.combat_panel
        panel.tool_changed.connect(self._choose_tool)
        panel.remove_last_requested.connect(board.remove_last)
        panel.clear_requested.connect(board.clear)
        view = dm_window.map_view
        view.area_dragged.connect(lambda *ends: board.preview(ends, tools.table.state.grid))
        view.area_drawn.connect(lambda *ends: board.finish(ends, tools.table.state.grid))
        view.area_cancelled.connect(board.cancel)
        dm_window.combat_toggled.connect(self.show_tools)
        dm_window.set_combat_visible(service.current.show_combat)

    def show_tools(self, visible: bool) -> None:
        """Blendet die Kampf-Werkzeuge ein oder aus; aus räumt auch die Flächen ab."""
        self._service.set_show_combat(visible)
        if not visible:
            self._dm.combat_panel.release_tool()
            self._tools.areas.clear()

    def _choose_tool(self, tool: str) -> None:
        if tool:
            self._tools.areas.shape = AreaShape(tool)
            # Immer nur ein Werkzeug für die linke Maustaste.
            self._dm.wall_panel.release_tool()
        self._dm.map_view.set_area_tool(bool(tool))

    def _refresh(self, areas: tuple[Area, ...]) -> None:
        grid = self._tools.table.state.grid
        for view in (self._dm.map_view, self._beamer.map_view):
            view.set_areas(areas, grid)
        self._dm.combat_panel.show_count(len(self._tools.areas.placed))


def connect_combat(
    dm_window: DmWindow,
    beamer_window: BeamerWindow,
    session: MapSession,
    tools: Workspace,
    service: SettingsService,
) -> CombatController:
    """Richtet die Kampf-Werkzeuge ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    session.add_listener(tools.areas.start_new_map)
    return CombatController(dm_window, beamer_window, tools, service)
