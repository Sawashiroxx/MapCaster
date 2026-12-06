"""Steckt den Reiseweg zusammen (Teil der Composition Root wie ``app.py``).

Die Fläche *Reise* erscheint nur, wenn eine Weltkarte aus dem Welt-Baukasten
auf dem Tisch liegt. Der Weg ist am Laptop und am Tisch zu sehen; am Tisch
liegt er unter dem Nebel.
"""

import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.map_session import MapSession
from mapcaster.domain.hex_map import hex_at, hex_center
from mapcaster.domain.travel import Route, WorldGrid, days_text
from mapcaster.scene_setup import RETURN_FILE_NAME
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace


def route_text(route: Route) -> str:
    """Länge und Dauer, z. B. "12 Waben, 3 Tage" ("" ohne Weg)."""
    if route.steps == 0:
        return ""
    hexes = "1 Wabe" if route.steps == 1 else f"{route.steps} Waben"
    return f"{hexes}, {days_text(route.days)}"


class TravelController(QObject):
    """Fläche *Reise*, Klicks auf die Karte und die Anzeige in beiden Ansichten."""

    def __init__(
        self,
        dm_window: DmWindow,
        beamer_window: BeamerWindow,
        tools: Workspace,
        return_file: Path,
    ) -> None:
        """Verbindet Fläche, Karte und Reise."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._beamer = beamer_window
        self._fog = tools.fog
        board = tools.travel
        self._board = board
        panel = dm_window.travel_panel
        panel.tool_toggled.connect(self._toggle_tool)
        panel.open_toggled.connect(self._toggle_tool)
        self._visit: Callable[[Path, Path], bool] | None = None
        self._come_back: Callable[[Path], bool] | None = None
        self._return_file = return_file
        dm_window.world_return_panel.return_requested.connect(self.return_to_world)
        # Nach einem Absturz mitten im Ort: Der Weg zurück zur Weltkarte bleibt.
        dm_window.world_return_panel.setVisible(return_file.is_file())
        panel.speed_changed.connect(board.set_speed)
        panel.step_back_requested.connect(board.step_back)
        panel.clear_requested.connect(self._confirm_clear)
        dm_window.map_view.route_clicked.connect(self._on_click)
        # Immer nur ein Werkzeug für die linke Maustaste.
        dm_window.wall_panel.tool_changed.connect(self._other_tool)
        dm_window.combat_panel.tool_changed.connect(self._other_tool)
        board.add_listener(self._show)
        # Aufgedeckter Nebel kann das Ziel sichtbar machen: dann auch die Beschriftung.
        tools.fog.add_listener(lambda _fog: self._show(board.world, board.route))
        self._show(board.world, board.route)

    def _confirm_clear(self) -> None:
        """Reise löschen lässt sich nicht zurücknehmen: erst fragen."""
        if self._board.route.cells and self._dm.ask_yes_no(
            "Reise löschen", "Den ganzen Reiseweg löschen? Das lässt sich nicht zurücknehmen."
        ):
            self._board.clear()

    def set_scene_access(
        self, visit: Callable[[Path, Path], bool], come_back: Callable[[Path], bool]
    ) -> None:
        """Wie Szenen geöffnet werden (kommt von den Szenen, die später verbunden werden)."""
        self._visit = visit
        self._come_back = come_back

    def _on_click(self, x: float, y: float) -> None:
        if not self._dm.travel_panel.open_action.isChecked():
            self._board.click(x, y)
            return
        world = self._board.world
        if world is None or self._visit is None:
            return
        target = world.link(hex_at(x, y, world.hex_size))
        if not target:
            self._dm.show_info("Mit dieser Wabe ist keine Szene verknüpft (Welt-Baukasten, Szene).")
            return
        # Schon in einem Ort (Weltkarte in der Weltkarte): Es gibt nur einen Rückweg.
        if self._return_file.is_file() and not self._dm.ask_yes_no(
            "Ort öffnen",
            "Der Rückweg zur vorigen Weltkarte ist noch offen. Öffnest du jetzt einen "
            "Ort, führt „Zurück zur Weltkarte“ hierher, nicht mehr dorthin; Nebel und "
            "Reiseweg der vorigen Weltkarte stehen dann nur noch unter „Frühere Stände“.\n\n"
            "Trotzdem öffnen?",
        ):
            return
        self._dm.travel_panel.release_tool()
        if self._visit(Path(target), self._return_file):
            self._dm.world_return_panel.setVisible(True)

    def return_to_world(self) -> None:
        """Öffnet die gesicherte Weltkarte wieder."""
        if self._come_back is None or not self._return_file.is_file():
            self._dm.world_return_panel.setVisible(False)
            return
        if self._come_back(self._return_file):
            self._dm.world_return_panel.setVisible(False)
            # Erledigt: Beim nächsten Start soll kein Rückweg mehr angeboten werden.
            self._return_file.unlink(missing_ok=True)

    def _other_tool(self, tool: str) -> None:
        """Ein Wand- oder Kampf-Werkzeug wurde gewählt: Einzeichnen aus."""
        if tool:
            self._dm.travel_panel.release_tool()

    def _toggle_tool(self, enabled: bool) -> None:
        if enabled:
            self._dm.wall_panel.release_tool()
            self._dm.combat_panel.release_tool()
        # Beim Wechsel zwischen Einzeichnen und Öffnen kommt "aus" nach "an":
        # deshalb nach dem Stand beider Knöpfe gehen, nicht nach dem Signal.
        panel = self._dm.travel_panel
        active = panel.tool_action.isChecked() or panel.open_action.isChecked()
        self._dm.map_view.set_route_tool(active)

    def _show(self, world: WorldGrid | None, route: Route) -> None:
        panel = self._dm.travel_panel
        panel.setVisible(world is not None)
        if world is None:
            panel.release_tool()
        panel.show_speed(route.hexes_per_day)
        text = route_text(route)
        panel.show_route(text, has_route=bool(route.cells))
        size = world.hex_size if world is not None else 1.0
        points = tuple(hex_center(*cell, size) for cell in route.cells)
        self._dm.map_view.set_route(points, text, size)
        # Am Tisch: Die Beschriftung reicht über das Ziel hinaus. Liegt das Ziel im
        # Nebel, verriete sie neben dem Nebel, dass dort ein Weg endet.
        fog = self._fog.fog
        hidden_end = bool(points) and (fog is None or fog.is_fogged(*points[-1]))
        self._beamer.map_view.set_route(points, "" if hidden_end else text, size)


def connect_travel(
    dm_window: DmWindow, beamer_window: BeamerWindow, session: MapSession, tools: Workspace
) -> TravelController:
    """Richtet den Reiseweg ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    session.add_listener(tools.travel.start_new_map)
    return TravelController(dm_window, beamer_window, tools, world_return_file(tools))


def world_return_file(tools: Workspace) -> Path:
    """Wohin die Weltkarte gesichert wird, bevor ein Ort geöffnet wird."""
    if tools.autosave_file is not None:
        return tools.autosave_file.with_name(RETURN_FILE_NAME)
    return Path(tempfile.gettempdir()) / "MapCaster" / RETURN_FILE_NAME
