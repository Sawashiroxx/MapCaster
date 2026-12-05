"""Steckt Suchen und passive Wahrnehmung zusammen (Teil der Composition Root wie ``app.py``).

- **Suchen** (`I`): Wurf der ausgewählten Figur eingeben; MapCaster zeigt, was
  sie in Reichweite finden kann, und du hakst ab, was aufgedeckt wird.
- **Passive Wahrnehmung**: Kommt eine Figur einer versteckten Falle nahe,
  deren SG nicht über ihrer passiven Wahrnehmung liegt, erscheint am Laptop
  ein Hinweis. Jede Falle meldet sich nur einmal je Karte.

Aufgedeckt wird nie von selbst: Die Spieler sehen erst etwas, wenn du es willst.
"""

from collections.abc import Iterable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.map_session import MapSession
from mapcaster.application.perception import SearchResult, search
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.token_board import TokenState
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.token import Token, TokenKind
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace

NOTHING_FOUND_TEXT = "{name} findet nichts (Wurf {roll}, {radius} Felder)."
WITHOUT_DC_TEXT = (
    "\n\nIn Reichweite liegt Verstecktes ohne SG: {names}. "
    "Das musst du selbst entscheiden (SG eintragen unter Ändern, F2)."
)
SEEKERS = frozenset({TokenKind.FIGURE, TokenKind.MONSTER})


def _row(token: Token) -> str:
    return f"{token.name} ({token.kind.label}, SG {token.dc})"


def _names(tokens: Iterable[Token]) -> str:
    return ", ".join(token.name for token in tokens)


class PerceptionController(QObject):
    """Suchen mit Wurf und Hinweise der passiven Wahrnehmung."""

    def __init__(self, dm_window: DmWindow, tools: Workspace, service: SettingsService) -> None:
        """Verbindet Fläche, Brett und Einstellungen."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._tools = tools
        self._service = service
        # Schon gemeldet (je Karte, mit der Szene gesichert): nicht bei jedem Schritt wieder.
        self._memory = tools.notices
        # Was der Hinweis gerade anbietet.
        self._offered: tuple[int, ...] = ()
        panel = dm_window.token_panel
        panel.search_requested.connect(self.search_selected)
        dm_window.notice_panel.reveal_requested.connect(self.reveal_noticed)
        dm_window.notice_panel.dismissed.connect(lambda: self._offer(()))
        tools.tokens.add_listener(self._on_tokens)
        # Eine Tür geht auf: Dahinter kann jetzt etwas zu bemerken sein.
        tools.walls.add_listener(lambda _walls: self._on_tokens(tools.tokens.state))

    def start_new_map(self, _battle_map: BattleMap) -> None:
        """Neue Karte: alles darf sich wieder melden."""
        self._memory.clear()
        self._offer(())

    def _search(self, seeker: Token, roll: int, radius: int) -> SearchResult:
        tools = self._tools
        return search(
            seeker,
            tools.tokens.tokens,
            tools.walls.walls,
            tools.table.state.grid,
            roll=roll,
            radius_fields=radius,
        )

    def search_selected(self) -> None:
        """Fragt den Wurf der ausgewählten Figur ab und bietet Gefundenes zum Aufdecken an."""
        seeker = self._tools.tokens.selected
        if seeker is None or seeker.kind not in SEEKERS:
            return
        answer = self._dm.ask_search(seeker.name, self._service.current.search_radius)
        if answer is None:
            return
        roll, radius = answer
        self._service.set_search_radius(radius)
        result = self._search(seeker, roll, radius)
        unknown = (
            WITHOUT_DC_TEXT.format(names=_names(result.without_dc)) if result.without_dc else ""
        )
        if not result.found:
            self._dm.show_info(
                NOTHING_FOUND_TEXT.format(name=seeker.name, roll=roll, radius=radius) + unknown
            )
            return
        text = f"{seeker.name} kann das finden (Wurf {roll}). Abgehakt wird aufgedeckt.{unknown}"
        chosen = self._dm.ask_reveal(text, [(t.token_id, _row(t)) for t in result.found])
        if chosen:
            self._tools.tokens.reveal(chosen)

    def _on_tokens(self, state: TokenState) -> None:
        """Nach jeder Änderung: Bemerkt eine Figur etwas Neues?"""
        present = {token.token_id for token in state.tokens}
        # Aufgedeckt oder entfernt: nicht mehr anbieten.
        still = tuple(i for i in self._offered if i in present and self._token(i, state).hidden)
        if still != self._offered:
            self._offer(still)
        radius = self._service.current.search_radius
        known = self._memory.noticed
        news: list[int] = []
        for seeker in state.tokens:
            if seeker.kind is not TokenKind.FIGURE or seeker.perception == 0:
                continue
            for found in self._search(seeker, seeker.perception, radius).found:
                if found.token_id not in known and found.token_id not in news:
                    news.append(found.token_id)
        if news:
            self._memory.add(news)
            self._offer(self._offered + tuple(news))

    @staticmethod
    def _token(token_id: int, state: TokenState) -> Token:
        return next(t for t in state.tokens if t.token_id == token_id)

    def _offer(self, token_ids: tuple[int, ...]) -> None:
        self._offered = token_ids
        if not token_ids:
            self._dm.show_notice(None)
            return
        tokens = {t.token_id: t for t in self._tools.tokens.tokens}
        rows = ", ".join(_row(tokens[i]) for i in token_ids if i in tokens)
        self._dm.show_notice(f"Passive Wahrnehmung: bemerkt vielleicht {rows}.")

    def reveal_noticed(self) -> None:
        """Zeigt den Spielern, was die passive Wahrnehmung bemerkt hat."""
        offered = self._offered
        self._offer(())
        self._tools.tokens.reveal(offered)


def connect_perception(
    dm_window: DmWindow, session: MapSession, tools: Workspace, service: SettingsService
) -> PerceptionController:
    """Richtet Suchen und passive Wahrnehmung ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    controller = PerceptionController(dm_window, tools, service)
    session.add_listener(controller.start_new_map)
    return controller
