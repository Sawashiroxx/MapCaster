"""Token: alles, was auf der Karte steht oder liegt.

Figuren (Helden, NSCs), Monster, Fallen und Rätsel. Fallen und Rätsel sind
Merkzeichen für den DM: Sie haben Notizen (z. B. "Wahrnehmung SG 15") und
sind anfangs vor den Spielern versteckt.

Ein Token sitzt mit seiner Mitte auf einem Kartenpunkt. Seine Größe wird in
Rasterfeldern angegeben, wie in D&D: mittelgroß = 1 Feld, groß = 2 x 2,
riesig = 3 x 3. Auf dem Tisch ist ein Feld 1 Zoll, passend zu Miniaturen.
"""

import dataclasses
import math
import re
from dataclasses import dataclass
from enum import StrEnum

from mapcaster.domain.grid import GridSpec

MAX_NAME_LENGTH = 24
# Größen in Feldern, wie sie in D&D vorkommen (winzig bis gigantisch).
TOKEN_SIZES: tuple[float, ...] = (0.5, 1.0, 2.0, 3.0, 4.0)
MAX_NOTES_LENGTH = 500
# Sicht- und Leuchtweite in Feldern: 24 Felder sind 120 Fuß, mehr kommt kaum vor.
MAX_SIGHT = 24
# Länge einer Fallenfläche in Feldern; 0 = so lang wie breit (quadratisch).
TRAP_LENGTHS: tuple[float, ...] = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0)
# Trefferpunkte: ein alter Drache hat gut 500, mehr kommt kaum vor.
MAX_HP = 9999
# Schwierigkeitsgrad (SG) und passive Wahrnehmung: In D&D reicht 30 ("nahezu unmöglich").
MAX_DC = 30
_COLOR_PATTERN = re.compile(r"^#[0-9a-f]{6}$")


class TokenKind(StrEnum):
    """Was ein Token darstellt; bestimmt die Form auf der Karte."""

    FIGURE = "figur"
    MONSTER = "monster"
    TRAP = "falle"
    PUZZLE = "raetsel"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return _KIND_LABELS[self]

    @property
    def hidden_by_default(self) -> bool:
        """Fallen und Rätsel sollen die Spieler erst sehen, wenn sie sie finden."""
        return self in {TokenKind.TRAP, TokenKind.PUZZLE}


_KIND_LABELS = {
    TokenKind.FIGURE: "Figur",
    TokenKind.MONSTER: "Monster",
    TokenKind.TRAP: "Falle",
    TokenKind.PUZZLE: "Rätsel",
}


def _check_reach(name: str, value: object) -> None:
    valid = isinstance(value, int) and not isinstance(value, bool)
    if not valid or not 0 <= value <= MAX_SIGHT:  # type: ignore[operator]
        msg = f"{name} muss zwischen 0 und {MAX_SIGHT} Feldern liegen."
        raise ValueError(msg)


class TokenIcon(StrEnum):
    """Bild im Objekt. Leer: "!" bei Fallen, "?" bei Rätseln, sonst das Kürzel.

    Der Wert ist der Name in der Datei.
    """

    NONE = ""
    PIT = "grube"
    ARROWS = "pfeile"
    NET = "netz"
    FIRE = "feuer"
    ROCKS = "steine"
    LEVER = "hebel"
    FACE = "gesicht"
    LOCK = "schloss"
    GEAR = "zahnrad"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return _ICON_LABELS[self]


_ICON_LABELS = {
    TokenIcon.NONE: "Kein Bild",
    TokenIcon.PIT: "Grube",
    TokenIcon.ARROWS: "Pfeile",
    TokenIcon.NET: "Netz",
    TokenIcon.FIRE: "Feuer",
    TokenIcon.ROCKS: "Steine",
    TokenIcon.LEVER: "Hebel",
    TokenIcon.FACE: "Gesicht",
    TokenIcon.LOCK: "Schloss",
    TokenIcon.GEAR: "Zahnrad",
}


class Condition(StrEnum):
    """Zustand einer Figur. Der Wert ist der Name in der Datei."""

    PRONE = "liegend"
    POISONED = "vergiftet"
    STUNNED = "betaeubt"
    GRAPPLED = "gepackt"
    FRIGHTENED = "veraengstigt"
    CONCENTRATING = "konzentriert"
    UNCONSCIOUS = "bewusstlos"
    DEAD = "tot"

    @property
    def label(self) -> str:
        """Anzeigename."""
        return _CONDITION_LABELS[self][0]

    @property
    def short(self) -> str:
        """Zwei Buchstaben für das Abzeichen an der Figur."""
        return _CONDITION_LABELS[self][1]


_CONDITION_LABELS = {
    Condition.PRONE: ("Liegend", "Li"),
    Condition.POISONED: ("Vergiftet", "Gi"),
    Condition.STUNNED: ("Betäubt", "Be"),
    Condition.GRAPPLED: ("Gepackt", "Ge"),
    Condition.FRIGHTENED: ("Verängstigt", "An"),
    Condition.CONCENTRATING: ("Konzentriert", "Ko"),
    Condition.UNCONSCIOUS: ("Bewusstlos", "Bw"),
    Condition.DEAD: ("Tot", "X"),
}


_DOWN = (Condition.DEAD, Condition.UNCONSCIOUS)


def _check_dc(name: str, value: object) -> None:
    valid = isinstance(value, int) and not isinstance(value, bool)
    if not valid or not 0 <= value <= MAX_DC:  # type: ignore[operator]
        msg = f"{name} muss zwischen 0 und {MAX_DC} liegen."
        raise ValueError(msg)


def _check_hp(hp: object, hp_max: object) -> None:
    for value in (hp, hp_max):
        valid = isinstance(value, int) and not isinstance(value, bool)
        if not valid or not 0 <= value <= MAX_HP:  # type: ignore[operator]
            msg = f"Trefferpunkte müssen zwischen 0 und {MAX_HP} liegen."
            raise ValueError(msg)
    if hp > hp_max:  # type: ignore[operator]
        msg = "Aktuelle Trefferpunkte dürfen nicht über dem Höchstwert liegen."
        raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Token:
    """Eine Figur auf der Karte.

    Attributes:
        token_id: Eindeutige Nummer innerhalb einer Szene.
        name: Anzeigename, z. B. "Goblin 2".
        x: Mitte in Kartenpixeln (waagrecht).
        y: Mitte in Kartenpixeln (senkrecht).
        size: Durchmesser in Rasterfeldern (siehe :data:`TOKEN_SIZES`).
        color: Farbe als ``#rrggbb`` (klein geschrieben).
        hidden: Für die Spieler unsichtbar (z. B. Monster im Hinterhalt).
        kind: Figur, Monster, Falle oder Rätsel.
        notes: Notizen für den DM (Werte, Lösung, Auslöser); Spieler sehen sie nie.
        sight: Sichtweite in Feldern; 0 = lichtet keinen Nebel.
        conditions: Zustände; Spieler sehen sie als Abzeichen.
        light: Leuchtweite in Feldern; 0 = trägt kein Licht.
        icon: Bild im Objekt, vor allem für Fallen und Rätsel.
        hp: Aktuelle Trefferpunkte (nur für den DM).
        hp_max: Höchste Trefferpunkte; 0 = ohne TP.
        dc: SG zum Entdecken (Fallen, Rätsel); 0 = keiner angegeben.
        perception: Passive Wahrnehmung (Figuren); 0 = nicht angegeben.
        length: Länge der Fallenfläche in Feldern (senkrecht); 0 = wie ``size``.
    """

    token_id: int
    name: str
    x: float
    y: float
    size: float = 1.0
    color: str = "#c0392b"
    hidden: bool = False
    kind: TokenKind = TokenKind.FIGURE
    notes: str = ""
    sight: int = 0
    conditions: tuple[Condition, ...] = ()
    light: int = 0
    icon: TokenIcon = TokenIcon.NONE
    hp: int = 0
    hp_max: int = 0
    dc: int = 0
    perception: int = 0
    length: float = 0.0

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Leerer oder zu langer Name, unbekannte Größe,
                ungültige Farbe, Position keine endliche Zahl, Nummer negativ,
                unbekannte Art, zu lange Notizen, ungültige Sicht- oder Leuchtweite oder
                doppelte Zustände.
        """
        if not isinstance(self.kind, TokenKind):
            msg = f"Unbekannte Art {self.kind!r}."
            raise ValueError(msg)
        if not isinstance(self.icon, TokenIcon):
            msg = f"Unbekanntes Bild {self.icon!r}."
            raise ValueError(msg)
        _check_hp(self.hp, self.hp_max)
        _check_dc("SG", self.dc)
        _check_dc("Passive Wahrnehmung", self.perception)
        if self.length not in TRAP_LENGTHS:
            msg = f"Unbekannte Länge {self.length} einer Fallenfläche."
            raise ValueError(msg)
        if len(self.notes) > MAX_NOTES_LENGTH:
            msg = f"Notizen dürfen höchstens {MAX_NOTES_LENGTH} Zeichen haben."
            raise ValueError(msg)
        _check_reach("Sichtweite", self.sight)
        _check_reach("Leuchtweite", self.light)
        if len(set(self.conditions)) != len(self.conditions):
            msg = "Ein Zustand kommt doppelt vor."
            raise ValueError(msg)
        if self.token_id < 0:
            msg = "Token-Nummer darf nicht negativ sein."
            raise ValueError(msg)
        if not self.name.strip() or len(self.name) > MAX_NAME_LENGTH:
            msg = f"Name muss 1 bis {MAX_NAME_LENGTH} Zeichen haben."
            raise ValueError(msg)
        if self.size not in TOKEN_SIZES:
            msg = f"Unbekannte Token-Größe {self.size}."
            raise ValueError(msg)
        if not _COLOR_PATTERN.match(self.color):
            msg = f"Ungültige Farbe {self.color!r} (erwartet #rrggbb)."
            raise ValueError(msg)
        if not (math.isfinite(self.x) and math.isfinite(self.y)):
            msg = "Position muss aus endlichen Zahlen bestehen."
            raise ValueError(msg)

    def damaged(self, amount: int) -> Token:
        """Nach Schaden (positiv) oder Heilung (negativ).

        Bei 0 TP ist ein Monster tot, alle anderen sind bewusstlos (D&D 5e).
        Heilung über 0 nimmt beides wieder weg. Ohne TP ändert sich nichts.
        """
        if self.hp_max == 0 or amount == 0:
            return self
        hp = min(max(self.hp - amount, 0), self.hp_max)
        down = Condition.DEAD if self.kind is TokenKind.MONSTER else Condition.UNCONSCIOUS
        conditions = tuple(c for c in self.conditions if c not in _DOWN)
        if hp == 0:
            already = [c for c in self.conditions if c in _DOWN]
            # Schon am Boden: Was der DM gesetzt hat, bleibt (ein toter Held bleibt tot).
            conditions = self.conditions if already else (*conditions, down)
        elif self.hp > 0:
            # Noch auf den Beinen: Zustände bleiben, wie der DM sie gesetzt hat.
            conditions = self.conditions
        return dataclasses.replace(self, hp=hp, conditions=conditions)

    @property
    def area_length(self) -> float:
        """Länge der Fläche in Feldern (senkrecht); quadratisch, wenn nicht angegeben."""
        return self.length or self.size

    def radius(self, grid: GridSpec) -> float:
        """Radius in Kartenpixeln bei diesem Raster."""
        return self.size * grid.cell_px / 2

    def contains(self, x: float, y: float, grid: GridSpec) -> bool:
        """Ob der Kartenpunkt auf dem Token liegt (zum Anklicken).

        Bei Fallen nur das Warnzeichen in der Mitte (ein Feld): Sonst schluckte
        eine große Falle alle Klicks auf ihrer Fläche, und dort ließe sich weder
        Nebel malen noch eine Figur greifen. Alles andere ist rund.
        """
        half = self.radius(grid)
        if self.kind is TokenKind.TRAP:
            marker = min(half, grid.cell_px / 2)
            return max(abs(x - self.x), abs(y - self.y)) <= marker
        return math.hypot(x - self.x, y - self.y) <= half

    @property
    def acts(self) -> bool:
        """Ob Licht und Sicht wirken.

        Versteckte Figuren wirken (so funktionieren Fackel und Gruppe). Bei
        versteckten Monstern, Fallen und Rätseln würde der Lichtschein oder der
        aufgedeckte Nebel verraten, wo sie sind.
        """
        return not self.hidden or self.kind is TokenKind.FIGURE

    @property
    def initials(self) -> str:
        """Kurzzeichen für die Anzeige: Anfangsbuchstabe plus Ziffern am Ende.

        "Goblin 2" wird "G2", "Thorin" wird "T". So bleiben gleichartige
        Gegner auf dem Tisch unterscheidbar.
        """
        name = self.name.strip()
        digits = re.search(r"(\d+)$", name)
        if digits is None:
            return name[0].upper()
        if digits.start() == 0:
            return digits.group(1)
        return name[0].upper() + digits.group(1)


def next_name(name: str) -> str:
    """Vorschlag für die nächste Figur: Zahl am Ende hochzählen.

    "Goblin 1" wird "Goblin 2", "Goblin" wird "Goblin 2". Wird der Name zu
    lang, bleibt er gleich.
    """
    stripped = name.strip()
    digits = re.search(r"(\d+)$", stripped)
    if digits:
        candidate = stripped[: digits.start()] + str(int(digits.group(1)) + 1)
    else:
        candidate = f"{stripped} 2"
    return candidate if len(candidate) <= MAX_NAME_LENGTH else stripped


def snap_to_grid(
    x: float, y: float, size: float, grid: GridSpec, length: float | None = None
) -> tuple[float, float]:
    """Rastet eine Token-Mitte auf dem Raster ein.

    Bei 1 oder 3 Feldern liegt die Mitte in einer Feldmitte, bei 2 oder 4
    Feldern auf einer Kreuzung der Linien. Kleine Token (½ Feld) rasten in
    der Feldmitte ein.

    Mit ``length`` (Fallenfläche) rastet die Senkrechte nach der Länge ein.

    Returns:
        Die eingerastete Mitte in Kartenpixeln.
    """
    cell = grid.cell_px

    def snap(value: float, offset: float, fields: float) -> float:
        on_line = fields >= 2 and int(fields) % 2 == 0  # noqa: PLR2004 - kleinste gerade Größe
        shift = 0.0 if on_line else cell / 2
        return round((value - offset - shift) / cell) * cell + offset + shift

    return snap(x, grid.offset_x, size), snap(y, grid.offset_y, length or size)
