"""Rundenzähler: Effekte an Figuren, die nach einigen Kampfrunden enden.

Zum Beispiel "Gift, noch 3 Runden" oder "Konzentration, 10 Runden". Ein
Effekt merkt sich die Runde, in der er endet; so stimmt die Anzeige auch,
wenn der DM in der Initiative zurückgeht.
"""

from dataclasses import dataclass

MAX_EFFECT_NAME = 20
MAX_EFFECT_ROUNDS = 100
# Mehr Effekte gleichzeitig braucht kein Kampf; schützt vor manipulierten Dateien.
MAX_EFFECTS = 100


@dataclass(frozen=True, slots=True)
class Effect:
    """Ein Effekt an einer Figur.

    Attributes:
        token_id: Figur, an der der Effekt hängt.
        name: Kurzer Name, z. B. "Gift".
        until_round: In dieser Runde endet er (zu Beginn der Runde).
    """

    token_id: int
    name: str
    until_round: int

    def __post_init__(self) -> None:
        """Prüft die Werte.

        Raises:
            ValueError: Name leer oder zu lang, Runde ungültig.
        """
        if not self.name.strip() or len(self.name) > MAX_EFFECT_NAME:
            msg = f"Der Name eines Effekts hat 1 bis {MAX_EFFECT_NAME} Zeichen."
            raise ValueError(msg)
        valid = isinstance(self.until_round, int) and not isinstance(self.until_round, bool)
        if not valid or self.until_round < 1:
            msg = "Die Runde eines Effekts muss eine ganze Zahl ab 1 sein."
            raise ValueError(msg)

    def remaining(self, current_round: int) -> int:
        """Wie viele Runden der Effekt noch läuft."""
        return max(0, self.until_round - current_round)
