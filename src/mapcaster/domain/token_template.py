"""Vorlagen für Token: fertige Monster, Fallen und Rätsel zum schnellen Setzen.

Eingebaute Vorlagen decken typische Fälle ab. Eigene Vorlagen legt der DM
selbst an (aus den gerade eingestellten Werten); sie werden gespeichert.
Werte in den Notizen folgen den üblichen D&D-5e-Größenordnungen (SG 10 leicht,
15 mittel, 20 schwer) und sind als Vorschlag gedacht.
"""

from dataclasses import dataclass

from mapcaster.domain.token import Token, TokenIcon, TokenKind

RED, GREEN, GREY, PURPLE, YELLOW, BLUE = (
    "#c0392b",
    "#1e9e57",
    "#6b7280",
    "#8e44ad",
    "#d4a017",
    "#2e6fd8",
)

# 8 Felder = 40 Fuß, so weit reicht eine Fackel.
HERO_SIGHT = 8
# Passive Wahrnehmung ohne Bonus (10 + Weisheit 0); der DM trägt den echten Wert ein.
HERO_PERCEPTION = 10


@dataclass(frozen=True, slots=True)
class TokenTemplate:
    """Vorlage für ein Token (ohne Position und Nummer).

    Attributes:
        name: Name, den das Token bekommt (wird beim Setzen hochgezählt).
        kind: Art des Tokens.
        size: Größe in Rasterfeldern.
        color: Farbe ``#rrggbb``.
        notes: Notizen für den DM.
        hidden: Ob das Token versteckt gesetzt wird.
        builtin: Eingebaut (nicht löschbar) oder vom DM angelegt.
        sight: Sichtweite in Feldern; 0 = lichtet keinen Nebel.
        light: Leuchtweite in Feldern; 0 = trägt kein Licht.
        icon: Bild im Objekt.
        hp_max: Trefferpunkte; 0 = ohne TP.
        dc: SG zum Entdecken; 0 = keiner.
        perception: Passive Wahrnehmung; 0 = keine.
    """

    name: str
    kind: TokenKind
    size: float = 1.0
    color: str = RED
    notes: str = ""
    hidden: bool = False
    builtin: bool = False
    sight: int = 0
    light: int = 0
    icon: TokenIcon = TokenIcon.NONE
    hp_max: int = 0
    dc: int = 0
    perception: int = 0
    length: float = 0.0

    def __post_init__(self) -> None:
        """Prüft die Werte mit denselben Regeln wie ein Token.

        Raises:
            ValueError: Ungültiger Name, Größe, Farbe, Art oder Notizen.
        """
        self.to_token(0, 0.0, 0.0)

    def to_token(self, token_id: int, x: float, y: float) -> Token:
        """Token aus der Vorlage an einer Stelle."""
        return Token(
            token_id,
            self.name.strip(),
            x,
            y,
            self.size,
            self.color,
            self.hidden,
            self.kind,
            self.notes,
            self.sight,
            light=self.light,
            icon=self.icon,
            hp=self.hp_max,
            hp_max=self.hp_max,
            dc=self.dc,
            perception=self.perception,
            length=self.length,
        )


def _monster(name: str, hp: int, size: float = 1.0, notes: str = "") -> TokenTemplate:
    return TokenTemplate(name, TokenKind.MONSTER, size, RED, notes, builtin=True, hp_max=hp)


def _lamp(name: str, light: int) -> TokenTemplate:
    return TokenTemplate(
        name, TokenKind.FIGURE, 0.5, YELLOW, hidden=True, builtin=True, light=light
    )


def _trap(name: str, icon: TokenIcon, notes: str, dc: int) -> TokenTemplate:
    return TokenTemplate(
        name, TokenKind.TRAP, 1.0, YELLOW, notes, hidden=True, builtin=True, icon=icon, dc=dc
    )


def _puzzle(name: str, icon: TokenIcon, notes: str, dc: int = 0) -> TokenTemplate:
    return TokenTemplate(
        name, TokenKind.PUZZLE, 1.0, PURPLE, notes, hidden=True, builtin=True, icon=icon, dc=dc
    )


BUILTIN_TEMPLATES: tuple[TokenTemplate, ...] = (
    TokenTemplate(
        "Held 1",
        TokenKind.FIGURE,
        1.0,
        BLUE,
        builtin=True,
        sight=HERO_SIGHT,
        perception=HERO_PERCEPTION,
    ),
    # Für echte Miniaturen: auf dem Tisch unsichtbar, lichtet aber den Nebel.
    TokenTemplate(
        "Gruppe",
        TokenKind.FIGURE,
        1.0,
        BLUE,
        hidden=True,
        builtin=True,
        sight=HERO_SIGHT,
        perception=HERO_PERCEPTION,
    ),
    # Lichtquellen: das Zeichen sehen die Spieler nicht, nur den Lichtschein.
    _lamp("Fackel", 8),
    _lamp("Laterne", 12),
    _lamp("Kerze", 2),
    TokenTemplate("NSC 1", TokenKind.FIGURE, 1.0, GREEN, builtin=True),
    # Trefferpunkte nach dem D&D-5e-Grundregelwerk (Durchschnittswerte).
    _monster("Ratte 1", 1, 0.5),
    _monster("Goblin 1", 7),
    _monster("Kobold 1", 5),
    _monster("Ork 1", 15),
    _monster("Skelett 1", 13, notes="Verwundbar gegen Wuchtschaden"),
    _monster("Zombie 1", 22),
    _monster("Wolf 1", 11),
    _monster("Riesenspinne 1", 26, 2.0),
    _monster("Oger 1", 59, 2.0),
    _monster("Troll 1", 84, 2.0, "Regeneriert, außer nach Feuer- oder Säureschaden"),
    _monster("Junger Drache 1", 178, 2.0),
    _monster("Riese 1", 105, 3.0),
    _trap(
        "Fallgrube",
        TokenIcon.PIT,
        "Wahrnehmung SG 15 zum Entdecken. Geschicklichkeit SG 15, sonst Sturz.",
        15,
    ),
    _trap(
        "Giftpfeile",
        TokenIcon.ARROWS,
        "Druckplatte. Wahrnehmung SG 15. Treffer: Giftschaden, Konstitution SG 13.",
        15,
    ),
    _trap(
        "Fallendes Netz",
        TokenIcon.NET,
        "Stolperdraht. Wahrnehmung SG 10. Gefangen bis Stärke SG 10.",
        10,
    ),
    _trap(
        "Feuerrune",
        TokenIcon.FIRE,
        "Arkane Kunde SG 15 zum Erkennen. Geschicklichkeit SG 13 halbiert Feuerschaden.",
        15,
    ),
    _trap(
        "Einstürzende Decke",
        TokenIcon.ROCKS,
        "Wahrnehmung SG 10 (Risse). Geschicklichkeit SG 15 halbiert Wuchtschaden.",
        10,
    ),
    _puzzle("Hebelrätsel", TokenIcon.LEVER, "Lösung:"),
    _puzzle("Sprechende Statue", TokenIcon.FACE, "Rätselfrage:\nAntwort:"),
    _puzzle("Verschlossene Tür", TokenIcon.LOCK, "Schloss knacken SG 15 oder Lösung:"),
    _puzzle(
        "Geheimer Mechanismus",
        TokenIcon.GEAR,
        "Wahrnehmung SG 15 zum Finden. Öffnet durch:\n(Die Tür selbst: Fläche Wände, Geheimtür S)",
        15,
    ),
)
