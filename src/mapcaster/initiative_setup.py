"""Steckt die Initiative zusammen (Teil der Composition Root wie ``app.py``).

Am Laptop die Fläche *Initiative*, am Tisch eine Leiste am Rand und ein Ring
um den, der dran ist. Versteckte Tokens tauchen am Tisch nirgends auf.
"""

from collections.abc import Iterable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject

from mapcaster.application.effect_board import EffectError
from mapcaster.application.initiative_board import InitiativeError
from mapcaster.application.lighting import Light, LightPlan
from mapcaster.application.map_session import MapSession
from mapcaster.application.token_board import TokenState
from mapcaster.domain.effects import Effect
from mapcaster.domain.initiative import Initiative
from mapcaster.domain.token import Token
from mapcaster.domain.visibility import polygon_contains
from mapcaster.ui.beamer_window import BeamerWindow
from mapcaster.ui.dm_window import DmWindow

if TYPE_CHECKING:
    from mapcaster.app import Workspace

# Ab so viel Dunkelheit (Prozent) ist am Tisch nur zu sehen, was im Licht steht.
DARK_ENOUGH = 90


class InitiativeController(QObject):
    """Verbindet Fläche *Initiative*, :class:`InitiativeBoard`, Tokens und beide Ansichten."""

    def __init__(self, dm_window: DmWindow, beamer_window: BeamerWindow, tools: Workspace) -> None:
        """Verbindet alles; anfangs läuft kein Kampf."""
        super().__init__(dm_window)
        self._dm = dm_window
        self._beamer = beamer_window
        self._tokens = tools.tokens
        self._board = tools.initiative
        self._effects = tools.effects
        self._fog = tools.fog
        self._table = tools.table
        self._walls = tools.walls
        self._light_plan = LightPlan()
        self._table_shown = dm_window.combat_action.isChecked()
        panel = dm_window.initiative_panel
        panel.add_requested.connect(self.add_selected)
        panel.remove_requested.connect(lambda token_id: self._board.remove((token_id,)))
        panel.next_requested.connect(self._board.next_turn)
        panel.previous_requested.connect(self._board.previous_turn)
        panel.clear_requested.connect(self._board.clear)
        panel.effect_requested.connect(self.add_effect)
        self._board.add_listener(self._show)
        self._effects.add_listener(self._on_effects)
        self._tokens.add_listener(self._on_tokens)
        # Aufgedeckter Nebel kann jemanden in der Leiste sichtbar machen.
        self._fog.add_listener(lambda _fog: self._show(self._board.state))
        # Dunkelheit, Licht und Wände entscheiden mit, wer am Tisch zu sehen ist.
        self._table.add_listener(lambda _state: self._show(self._board.state))
        self._walls.add_listener(lambda _walls: self._show(self._board.state))
        dm_window.combat_toggled.connect(self._on_combat_toggled)

    def add_selected(self) -> None:
        """Fragt den Wurf des ausgewählten Tokens ab und nimmt es auf."""
        token = self._tokens.selected
        if token is None:
            self._dm.show_info("Erst eine Figur auf der Karte anklicken, dann „Aufnehmen …“.")
            return
        known = {e.token_id: e.score for e in self._board.state.entries}
        score = self._dm.ask_initiative(token.name, known.get(token.token_id, 10))
        if score is None:
            return
        try:
            self._board.set_score(token.token_id, score)
        except InitiativeError as error:
            self._dm.show_error(str(error))

    def add_effect(self) -> None:
        """Fragt einen Effekt für die ausgewählte Figur ab und hängt ihn an."""
        token = self._tokens.selected
        fighting = {e.token_id for e in self._board.state.entries}
        if token is None or token.token_id not in fighting:
            self._dm.show_info("Erst eine Figur anklicken, die in der Initiative steht.")
            return
        answer = self._dm.ask_effect(token.name)
        if answer is None:
            return
        try:
            self._effects.add(token.token_id, *answer)
        except EffectError as error:
            self._dm.show_error(str(error))

    def _on_effects(self, _effects: tuple[Effect, ...], expired: tuple[Effect, ...]) -> None:
        if expired:
            names = {t.token_id: t.name for t in self._tokens.tokens}
            text = ", ".join(f"{e.name} ({names.get(e.token_id, '?')})" for e in expired)
            self._dm.initiative_panel.show_expired(f"Abgelaufen: {text}")
        elif not self._board.state.entries:
            self._dm.initiative_panel.show_expired("")
        self._show(self._board.state)

    def _on_combat_toggled(self, visible: bool) -> None:
        # Ohne Kampf-Werkzeuge keine Knöpfe: dann auch keine Leiste am Tisch.
        self._table_shown = visible
        self._show(self._board.state)

    def _lights(self) -> tuple[Light, ...] | None:
        """Lichter, wenn es am Tisch so dunkel ist, dass nur Beleuchtetes zu sehen ist."""
        state = self._table.state
        if state.darkness < DARK_ENOUGH:
            return None
        return self._light_plan.lights(self._tokens.tokens, self._walls.walls, state.grid)

    def _seen(self, token: Token, lights: tuple[Light, ...] | None) -> bool:
        """Ob die Spieler das Token sehen: nicht versteckt, nicht im Nebel, nicht im Dunkeln."""
        fog = self._fog.fog
        if token.hidden or (fog is not None and fog.is_fogged(token.x, token.y)):
            return False
        return lights is None or any(
            polygon_contains(light.outline, token.x, token.y) for light in lights
        )

    def _on_tokens(self, state: TokenState) -> None:
        # Von der Karte genommen: auch aus dem Kampf. Sonst nur neu zeigen (Name, versteckt).
        self._board.keep_only(t.token_id for t in state.tokens)
        self._show(self._board.state)

    def _show(self, state: Initiative) -> None:
        tokens = {t.token_id: t for t in self._tokens.tokens}
        entries = [e for e in state.entries if e.token_id in tokens]
        running: dict[int, list[str]] = {}
        for effect in self._effects.effects:
            remaining = effect.remaining(state.round)
            running.setdefault(effect.token_id, []).append(f"{effect.name} {remaining}")
        rows = tuple(
            (e.token_id, _row(e.score, tokens[e.token_id], running.get(e.token_id, ())))
            for e in entries
        )
        current = state.turn if entries else None
        self._dm.initiative_panel.show_order(rows, current, state.round)
        self._dm.map_view.set_turn(state.current)

        # Tisch: ab dem, der dran ist, und nur, wer zu sehen ist.
        order = entries[state.turn :] + entries[: state.turn] if entries else []
        lights = self._lights()
        visible = [e for e in order if self._seen(tokens[e.token_id], lights)]
        if not self._table_shown:
            visible = []
        current_visible = bool(visible) and visible[0].token_id == state.current
        names = tuple(tokens[e.token_id].name for e in visible)
        # Ist ein verstecktes Monster dran, wird niemand hervorgehoben: nichts verraten.
        self._beamer.map_view.set_initiative(names, state.round, highlight=current_visible)
        self._beamer.map_view.set_turn(state.current if current_visible else None)


def _row(score: int, token: Token, effects: Iterable[str] = ()) -> str:
    """Zeile am Laptop: Wurf, Name, versteckt, Trefferpunkte, laufende Effekte."""
    text = f"{score:>3}  {token.name}"
    if token.hidden:
        text += "  (versteckt)"
    if token.hp_max:
        text += f"  {token.hp}/{token.hp_max} TP"
    shown = list(effects)
    if shown:
        text += "  [" + ", ".join(shown) + "]"
    return text


def connect_initiative(
    dm_window: DmWindow, beamer_window: BeamerWindow, session: MapSession, tools: Workspace
) -> InitiativeController:
    """Richtet die Initiative ein.

    Returns:
        Der Controller. Er hängt am DM-Fenster und lebt so lange wie dieses.
    """
    session.add_listener(tools.initiative.start_new_map)
    return InitiativeController(dm_window, beamer_window, tools)
