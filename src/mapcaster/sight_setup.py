"""Nebel um Figuren lichten (Teil der Composition Root wie ``app.py``).

Nur wenn der DM es einschaltet. Aufgedeckt wird beim Loslassen einer Figur,
nicht beim Ziehen: Sonst würde schon ein Verzieher quer über die Karte alles
verraten. Außerdem beim Setzen, beim Ändern und wenn eine Tür aufgeht.
"""

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.settings_service import SettingsService
from mapcaster.application.sight import seen_areas, seen_on_the_way
from mapcaster.domain.token import Token
from mapcaster.domain.visibility import Point
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace

# So fein wird der Weg beim Ziehen mitgeschrieben.
PATH_STEPS_PER_FIELD = 4


class SightController(QObject):
    """Lichtet den Nebel um Figuren mit Sichtweite."""

    def __init__(self, dm_window: DmWindow, tools: Workspace, service: SettingsService) -> None:
        """Verbindet Schalter und Auslöser.

        Muss nach Figuren und Wänden verbunden werden, damit deren Änderung
        schon gilt, wenn hier gerechnet wird.
        """
        super().__init__(dm_window)
        self._dm = dm_window
        self._tools = tools
        tools.tokens.add_listener(self.show_hint)
        self._service = service
        panel = dm_window.fog_panel
        panel.sight_action.setChecked(service.current.auto_reveal)
        panel.sight_toggled.connect(self.set_enabled)
        # Weg der gerade gezogenen Figur.
        self._path: list[tuple[float, float]] = []
        view = dm_window.map_view
        # token_pressed wählt nur aus, die Figur steht also noch am Start.
        view.token_pressed.connect(self._start_path)
        view.token_dragged.connect(self._extend_path)
        view.token_dropped.connect(self._on_dropped)
        view.door_toggle_at.connect(lambda *_args: self.reveal())
        dm_window.token_panel.add_requested.connect(lambda _template: self.reveal())
        dm_window.token_panel.edit_requested.connect(self.reveal)

    def set_enabled(self, enabled: bool) -> None:
        """Schaltet das Lichten ein (wirkt sofort) oder aus (Aufgedecktes bleibt)."""
        self._service.set_auto_reveal(enabled)
        self.show_hint()
        self.reveal()

    def _position(self, token_id: int) -> Token | None:
        return next((t for t in self._tools.tokens.tokens if t.token_id == token_id), None)

    def _start_path(self, token_id: int) -> None:
        token = self._position(token_id)
        self._path = [] if token is None else [(token.x, token.y)]

    def _extend_path(self, token_id: int, *_target: float) -> None:
        # Vom Brett, nicht von der Maus: Das Brett hält die Figur auf der Karte.
        token = self._position(token_id)
        if token is None:
            return
        step = self._tools.table.state.grid.cell_px / PATH_STEPS_PER_FIELD
        if not self._path or math.dist(self._path[-1], (token.x, token.y)) >= step:
            self._path.append((token.x, token.y))

    def _on_dropped(self, token_id: int, *_target: float) -> None:
        path, self._path = self._path, []
        token = self._position(token_id)
        if token is None or not self._service.current.auto_reveal:
            return
        tools = self._tools
        way = seen_on_the_way(
            token, [*path, (token.x, token.y)], tools.walls.walls, tools.table.state.grid
        )
        self.reveal(way)

    def reveal(self, way: Iterable[tuple[Point, ...]] = ()) -> None:
        """Deckt auf, was die Figuren gerade sehen (und unterwegs gesehen haben)."""
        if not self._service.current.auto_reveal:
            return
        tools = self._tools
        now = seen_areas(tools.tokens.tokens, tools.walls.walls, tools.table.state.grid)
        tools.fog.reveal_areas([*way, *now])

    def show_hint(self, *_state: object) -> None:
        """Hinweis, wenn die Sicht an ist, aber keine Figur eine Sichtweite hat."""
        tokens = self._tools.tokens.tokens
        blind = bool(tokens) and not any(t.sight > 0 and t.acts for t in tokens)
        self._dm.fog_panel.show_sight_hint(self._service.current.auto_reveal and blind)


def connect_sight(
    dm_window: DmWindow, tools: Workspace, service: SettingsService
) -> SightController:
    """Richtet das Lichten um Figuren ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    return SightController(dm_window, tools, service)
