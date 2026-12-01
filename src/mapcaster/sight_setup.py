"""Nebel um Figuren lichten (Teil der Composition Root wie ``app.py``).

Nur wenn der DM es einschaltet. Aufgedeckt wird beim Loslassen einer Figur,
nicht beim Ziehen: Sonst würde schon ein Verzieher quer über die Karte alles
verraten. Außerdem beim Setzen, beim Ändern und wenn eine Tür aufgeht.
"""

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.settings_service import SettingsService
from mapcaster.application.sight import seen_areas
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace


class SightController(QObject):
    """Lichtet den Nebel um Figuren mit Sichtweite."""

    def __init__(self, dm_window: DmWindow, tools: Workspace, service: SettingsService) -> None:
        """Verbindet Schalter und Auslöser.

        Muss nach Figuren und Wänden verbunden werden, damit deren Änderung
        schon gilt, wenn hier gerechnet wird.
        """
        super().__init__(dm_window)
        self._tools = tools
        self._service = service
        panel = dm_window.fog_panel
        panel.sight_action.setChecked(service.current.auto_reveal)
        panel.sight_toggled.connect(self.set_enabled)
        view = dm_window.map_view
        view.token_dropped.connect(lambda *_args: self.reveal())
        view.door_toggle_at.connect(lambda *_args: self.reveal())
        dm_window.token_panel.add_requested.connect(lambda _template: self.reveal())
        dm_window.token_panel.edit_requested.connect(self.reveal)

    def set_enabled(self, enabled: bool) -> None:
        """Schaltet das Lichten ein (wirkt sofort) oder aus (Aufgedecktes bleibt)."""
        self._service.set_auto_reveal(enabled)
        self.reveal()

    def reveal(self) -> None:
        """Deckt auf, was die Figuren gerade sehen."""
        if not self._service.current.auto_reveal:
            return
        tools = self._tools
        tools.fog.reveal_areas(
            seen_areas(tools.tokens.tokens, tools.walls.walls, tools.table.state.grid)
        )


def connect_sight(
    dm_window: DmWindow, tools: Workspace, service: SettingsService
) -> SightController:
    """Richtet das Lichten um Figuren ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    return SightController(dm_window, tools, service)
