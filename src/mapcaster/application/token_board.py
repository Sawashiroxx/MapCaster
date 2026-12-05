"""Anwendungsfall: Token auf der Karte setzen, verschieben, verstecken, entfernen.

Die Token gehören zur aktuellen Karte. Eine neue Karte räumt sie ab, eine
Szene bringt ihre Token mit.
"""

import dataclasses
import logging
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Condition, Token, TokenIcon, TokenKind, snap_to_grid
from mapcaster.domain.token_template import TokenTemplate

logger = logging.getLogger(__name__)

# Höchstzahl Token pro Karte: mehr ist am Tisch nicht sinnvoll und schützt
# vor manipulierten Szenendateien.
MAX_TOKENS = 200
# So viele Ringe um die Wunschstelle wird nach einem freien Platz gesucht.
FREE_SPOT_RINGS = 6
# So viele Schritte lassen sich zurücknehmen.
MAX_UNDO = 30


class TokenError(Exception):
    """Aktion mit Token nicht möglich. Die Meldung ist für den Nutzer."""


@dataclass(frozen=True, slots=True)
class TokenState:
    """Momentaufnahme für die Ansichten.

    Attributes:
        tokens: Alle Token, in Zeichenreihenfolge (das letzte liegt oben).
        selected: Nummer des ausgewählten Tokens oder ``None``.
    """

    tokens: tuple[Token, ...]
    selected: int | None


TokenListener = Callable[[TokenState], None]


def _into_range(value: float, length: float, cell: float) -> float:
    """Schiebt einen eingerasteten Wert um ein Feld zurück auf die Karte."""
    if value > length and value - cell >= 0:
        return value - cell
    if value < 0 and value + cell <= length:
        return value + cell
    return value


class TokenBoard:
    """Hält die Token der aktuellen Karte und meldet jede Änderung."""

    def __init__(self) -> None:
        """Startet ohne Karte und ohne Token."""
        self._tokens: dict[int, Token] = {}
        self._selected: int | None = None
        self._map_size: tuple[int, int] | None = None
        self._next_id = 1
        self._listeners: list[TokenListener] = []
        self._history: list[tuple[Token, ...]] = []
        self._step_listeners: list[Callable[[], None]] = []
        # Token, das gerade gezogen wird: Ein ganzer Zug ist ein Schritt.
        self._moving: int | None = None

    @property
    def state(self) -> TokenState:
        """Aktueller Stand."""
        return TokenState(tuple(self._tokens.values()), self._selected)

    @property
    def tokens(self) -> tuple[Token, ...]:
        """Alle Token, das oberste zuletzt."""
        return tuple(self._tokens.values())

    @property
    def selected(self) -> Token | None:
        """Das ausgewählte Token oder ``None``."""
        return None if self._selected is None else self._tokens[self._selected]

    def add_step_listener(self, listener: Callable[[], None]) -> None:
        """Meldet künftig jeden neuen Rückgängig-Schritt."""
        self._step_listeners.append(listener)

    def add_listener(self, listener: TokenListener) -> None:
        """Meldet künftig jede Änderung an ``listener``."""
        self._listeners.append(listener)

    def start_new_map(self, battle_map: BattleMap) -> None:
        """Neue Karte: alle Token weg."""
        self._map_size = (battle_map.width, battle_map.height)
        self._tokens.clear()
        self._selected = None
        self._next_id = 1
        self._forget_history()
        self._notify()

    def add(self, name: str, *, size: float, color: str, x: float, y: float) -> Token:
        """Setzt eine einfache Figur und wählt sie aus (Kurzform von :meth:`place`).

        Raises:
            TokenError: Keine Karte geladen, zu viele Token oder ungültige Werte.
        """
        try:
            template = TokenTemplate(name, TokenKind.FIGURE, size, color)
        except ValueError as error:
            raise TokenError(str(error)) from error
        return self.place(template, x, y)

    def place(self, template: TokenTemplate, x: float, y: float) -> Token:
        """Setzt ein Token nach einer Vorlage (Figur, Monster, Falle, Rätsel) und wählt es aus.

        Raises:
            TokenError: Keine Karte geladen oder zu viele Token.
        """
        size_px = self._require_map()
        if len(self._tokens) >= MAX_TOKENS:
            msg = f"Mehr als {MAX_TOKENS} Figuren pro Karte gehen nicht."
            raise TokenError(msg)
        token = template.to_token(self._next_id, *self._clamp(x, y, size_px))
        self._push()
        self._tokens[token.token_id] = token
        self._next_id += 1
        self._selected = token.token_id
        logger.info("Token %d '%s' gesetzt.", token.token_id, token.name)
        self._notify()
        return token

    def free_spot(
        self, x: float, y: float, template: TokenTemplate, grid: GridSpec
    ) -> tuple[float, float]:
        """Nächster freier Platz um (x, y), damit neue Objekte nicht übereinander liegen.

        Sucht ringförmig in Schritten von einem Rasterfeld (höchstens
        :data:`FREE_SPOT_RINGS` Ringe). Ist alles belegt, bleibt es bei (x, y).
        """
        step = grid.cell_px * max(1.0, template.size)
        radius = template.size * grid.cell_px / 2

        def free(px: float, py: float) -> bool:
            return all(
                math.hypot(px - t.x, py - t.y) >= radius + t.radius(grid) - 1e-6
                for t in self._tokens.values()
            )

        for ring in range(FREE_SPOT_RINGS + 1):
            for dx in range(-ring, ring + 1):
                for dy in range(-ring, ring + 1):
                    if max(abs(dx), abs(dy)) != ring:
                        continue
                    candidate = (x + dx * step, y + dy * step)
                    if self._map_size is not None:
                        candidate = self._clamp(*candidate, self._map_size)
                    if free(*candidate):
                        return candidate
        return x, y

    def select(self, token_id: int | None) -> None:
        """Wählt ein Token aus; ``None`` oder unbekannte Nummer heben die Auswahl auf."""
        self._moving = None
        selected = token_id if token_id in self._tokens else None
        if selected != self._selected:
            self._selected = selected
            self._notify()

    def move(self, token_id: int, x: float, y: float) -> None:
        """Verschiebt ein Token (beim Ziehen). Bleibt innerhalb der Karte."""
        token = self._tokens.get(token_id)
        if token is None or self._map_size is None:
            return
        cx, cy = self._clamp(x, y, self._map_size)
        if self._moving != token_id and (cx, cy) != (token.x, token.y):
            self._push()
            self._moving = token_id
        # Nach oben holen: Das gezogene Token liegt über den anderen.
        del self._tokens[token_id]
        self._tokens[token_id] = dataclasses.replace(token, x=cx, y=cy)
        self._notify()

    def drop(
        self, token_id: int, x: float, y: float, grid: GridSpec | None, *, new_step: bool = True
    ) -> None:
        """Lässt ein Token los; mit Raster rastet es ein.

        Args:
            token_id: Nummer des Tokens.
            x: Stelle waagrecht (Kartenpixel).
            y: Stelle senkrecht.
            grid: Raster zum Einrasten oder ``None``.
            new_step: ``False``, wenn das Loslassen zum vorigen Schritt gehört
                (z. B. Einrasten nach dem Setzen).
        """
        token = self._tokens.get(token_id)
        if token is None or self._map_size is None:
            return
        if grid is not None:
            x, y = snap_to_grid(
                *self._clamp(x, y, self._map_size), token.size, grid, token.area_length
            )
            # Am Rand kann das nächste Feld außerhalb liegen: dann das Feld davor.
            x = _into_range(x, self._map_size[0], grid.cell_px)
            y = _into_range(y, self._map_size[1], grid.cell_px)
        if not new_step:
            self._moving = token_id
        self.move(token_id, x, y)
        self._moving = None

    def set_hidden(self, token_id: int, hidden: bool) -> None:
        """Versteckt ein Token vor den Spielern oder zeigt es wieder."""
        token = self._tokens.get(token_id)
        if token is not None and token.hidden != hidden:
            self._push()
            self._tokens[token_id] = dataclasses.replace(token, hidden=hidden)
            self._notify()

    def edit(  # noqa: PLR0913 - ein Argument je Wert
        self,
        token_id: int,
        *,
        name: str,
        size: float,
        color: str,
        sight: int | None = None,
        light: int | None = None,
        icon: TokenIcon | None = None,
        hp: int | None = None,
        hp_max: int | None = None,
        dc: int | None = None,
        perception: int | None = None,
        length: float | None = None,
    ) -> None:
        """Ändert Name, Größe, Farbe und (wenn angegeben) Sicht, Licht und Bild.

        Raises:
            TokenError: Ungültige Werte. Dann bleibt alles, wie es war.
        """
        token = self._tokens.get(token_id)
        if token is None:
            return
        try:
            changed = dataclasses.replace(
                token,
                name=name.strip(),
                size=size,
                color=color,
                sight=token.sight if sight is None else sight,
                light=token.light if light is None else light,
                icon=token.icon if icon is None else icon,
                hp=token.hp if hp is None else hp,
                hp_max=token.hp_max if hp_max is None else hp_max,
                dc=token.dc if dc is None else dc,
                perception=token.perception if perception is None else perception,
                length=token.length if length is None else length,
            )
        except ValueError as error:
            raise TokenError(str(error)) from error
        if changed != token:
            self._push()
            self._tokens[token_id] = changed
            logger.info("Token %d geändert: '%s'.", token_id, changed.name)
            self._notify()

    def reveal(self, token_ids: Iterable[int]) -> None:
        """Zeigt mehrere Tokens den Spielern, als ein Rückgängig-Schritt."""
        wanted = [i for i in dict.fromkeys(token_ids) if i in self._tokens]
        hidden = [i for i in wanted if self._tokens[i].hidden]
        if not hidden:
            return
        self._push()
        for token_id in hidden:
            self._tokens[token_id] = dataclasses.replace(self._tokens[token_id], hidden=False)
        logger.info("%d Objekte aufgedeckt.", len(hidden))
        self._notify()

    def set_conditions(self, token_id: int, conditions: Iterable[Condition]) -> None:
        """Setzt die Zustände eines Tokens."""
        token = self._tokens.get(token_id)
        wanted = tuple(dict.fromkeys(conditions))
        if token is not None and token.conditions != wanted:
            self._push()
            self._tokens[token_id] = dataclasses.replace(token, conditions=wanted)
            self._notify()

    def damage(self, token_id: int, amount: int) -> Token | None:
        """Schaden (positiv) oder Heilung (negativ); bei 0 TP tot bzw. bewusstlos.

        Returns:
            Das Token danach oder ``None``, wenn es das Token nicht gibt.
        """
        token = self._tokens.get(token_id)
        if token is None:
            return None
        changed = token.damaged(amount)
        if changed != token:
            self._push()
            self._tokens[token_id] = changed
            logger.info("Token %d: %d TP Schaden, jetzt %d.", token_id, amount, changed.hp)
            self._notify()
        return changed

    def set_notes(self, token_id: int, notes: str) -> None:
        """Ändert die Notizen eines Tokens.

        Raises:
            TokenError: Notizen zu lang. Dann bleibt der alte Text.
        """
        token = self._tokens.get(token_id)
        if token is None or token.notes == notes:
            return
        try:
            changed = dataclasses.replace(token, notes=notes)
        except ValueError as error:
            raise TokenError(str(error)) from error
        self._push()
        self._tokens[token_id] = changed
        self._notify()

    def remove(self, token_id: int) -> None:
        """Nimmt ein Token von der Karte."""
        if token_id not in self._tokens:
            return
        self._push()
        del self._tokens[token_id]
        if self._selected == token_id:
            self._selected = None
        self._notify()

    def restore(self, tokens: Iterable[Token]) -> None:
        """Übernimmt die Token einer Szene (nach dem Laden ihrer Karte).

        Raises:
            TokenError: Keine Karte geladen, doppelte Nummern oder zu viele Token.
        """
        size_px = self._require_map()
        restored: dict[int, Token] = {}
        for token in tokens:
            if token.token_id in restored:
                msg = f"Token-Nummer {token.token_id} kommt doppelt vor."
                raise TokenError(msg)
            cx, cy = self._clamp(token.x, token.y, size_px)
            restored[token.token_id] = dataclasses.replace(token, x=cx, y=cy)
        if len(restored) > MAX_TOKENS:
            msg = f"Mehr als {MAX_TOKENS} Figuren pro Karte gehen nicht."
            raise TokenError(msg)
        self._tokens = restored
        self._selected = None
        self._next_id = max(restored, default=0) + 1
        self._forget_history()
        self._notify()

    def undo(self) -> bool:
        """Nimmt die letzte Änderung zurück (Setzen, Ziehen, Ändern, Entfernen ...).

        Returns:
            ``True``, wenn etwas zurückgenommen wurde.
        """
        if not self._history:
            return False
        self._tokens = {token.token_id: token for token in self._history.pop()}
        if self._selected not in self._tokens:
            self._selected = None
        self._moving = None
        self._notify()
        return True

    def _push(self) -> None:
        """Merkt sich den Stand vor einer Änderung (höchstens :data:`MAX_UNDO`)."""
        self._moving = None
        self._history.append(self.tokens)
        del self._history[:-MAX_UNDO]
        for listener in self._step_listeners:
            listener()

    def _forget_history(self) -> None:
        self._history.clear()
        self._moving = None

    def _require_map(self) -> tuple[int, int]:
        if self._map_size is None:
            msg = "Erst eine Karte öffnen, dann Figuren setzen."
            raise TokenError(msg)
        return self._map_size

    @staticmethod
    def _clamp(x: float, y: float, size: tuple[int, int]) -> tuple[float, float]:
        return min(max(x, 0.0), float(size[0])), min(max(y, 0.0), float(size[1]))

    def _notify(self) -> None:
        state = self.state
        for listener in self._listeners:
            listener(state)
