"""Bildschirme und die Entscheidung, wo das Beamer-Bild landet.

Die Domäne arbeitet mit einer eigenen, Qt-freien Beschreibung eines
Bildschirms (:class:`Display`). Die UI-Schicht übersetzt die echten
Qt-Bildschirme in diese Form. So bleibt die Auswahllogik ohne Grafiksystem
testbar.
"""

from collections.abc import Sequence
from dataclasses import dataclass


class NoDisplayError(Exception):
    """Wird ausgelöst, wenn überhaupt kein Bildschirm gemeldet wurde."""


@dataclass(frozen=True, slots=True)
class Display:
    """Ein angeschlossener Bildschirm (Monitor oder Beamer).

    Attributes:
        name: Vom Betriebssystem gemeldeter Name, z. B. ``"HDMI-1"``.
        x: Linke Kante im virtuellen Gesamtdesktop in Pixeln.
        y: Obere Kante im virtuellen Gesamtdesktop in Pixeln.
        width: Breite in Pixeln.
        height: Höhe in Pixeln.
        is_primary: ``True`` für den Hauptbildschirm des Systems.
        device: Hersteller, Modell und Seriennummer, soweit bekannt.
    """

    name: str
    x: int
    y: int
    width: int
    height: int
    is_primary: bool
    device: str = ""

    def __post_init__(self) -> None:
        """Prüft, dass die Größe sinnvoll ist."""
        if self.width <= 0 or self.height <= 0:
            msg = f"Ungültige Bildschirmgröße {self.width}x{self.height} für '{self.name}'"
            raise ValueError(msg)

    @property
    def profile_key(self) -> str:
        """Schlüssel für die Einstellungen dieses Geräts.

        Windows vergibt Namen wie ``DISPLAY2`` je nach Anschluss neu, deshalb
        zählt das Gerät. Die Auflösung gehört dazu: Mit anderer Auflösung oder
        Skalierung stimmt die Kalibrierung nicht mehr.
        """
        return f"{self.device or self.name} {self.width}x{self.height}".strip()


@dataclass(frozen=True, slots=True)
class BeamerPlacement:
    """Ergebnis der Auswahl: auf welchem Bildschirm und ob im Vollbild.

    Attributes:
        display: Bildschirm, auf dem das Beamer-Fenster erscheint.
        fullscreen: ``True``, wenn das Fenster den Bildschirm komplett
            ausfüllen soll. ``False`` nur dann, wenn kein zweiter
            Bildschirm da ist - sonst würde das Beamer-Bild das
            DM-Fenster verdecken.
    """

    display: Display
    fullscreen: bool


def select_beamer_display(
    displays: Sequence[Display], preferred_name: str | None = None
) -> BeamerPlacement:
    """Wählt den Bildschirm für das Beamer-Fenster aus.

    Reihenfolge der Regeln:

    1. Ist ``preferred_name`` gesetzt und vorhanden, wird dieser Bildschirm
       genommen (im Vollbild, sofern mehr als ein Bildschirm da ist).
    2. Sonst der erste Bildschirm, der *nicht* der Hauptbildschirm ist
       (im Vollbild) - das ist im Normalfall der Beamer.
    3. Gibt es nur einen Bildschirm, wird dieser genommen, aber *ohne*
       Vollbild, damit das DM-Fenster bedienbar bleibt.

    Args:
        displays: Alle angeschlossenen Bildschirme.
        preferred_name: Name aus der Konfiguration oder ``None``.

    Returns:
        Die gewählte Platzierung.

    Raises:
        NoDisplayError: Wenn ``displays`` leer ist.
    """
    if not displays:
        msg = "Es wurde kein Bildschirm gefunden."
        raise NoDisplayError(msg)

    if preferred_name is not None:
        for display in displays:
            if display.name == preferred_name:
                return BeamerPlacement(display=display, fullscreen=len(displays) > 1)

    for display in displays:
        if not display.is_primary:
            return BeamerPlacement(display=display, fullscreen=True)

    # Alle Bildschirme sind Hauptbildschirme, also gibt es praktisch nur einen:
    # Fenstermodus, damit das DM-Fenster sichtbar bleibt.
    return BeamerPlacement(display=displays[0], fullscreen=False)
