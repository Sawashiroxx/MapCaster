"""Benutzereinstellungen der Anwendung.

Die Einstellungen sind ein unveränderliches Objekt. Wer etwas ändern will,
erzeugt mit :func:`dataclasses.replace` eine neue Instanz. Gespeichert und
geladen wird über :mod:`mapcaster.persistence.settings_repository`.
"""

from dataclasses import dataclass

from mapcaster.application.themes import DEFAULT_THEME_ID, theme_ids
from mapcaster.domain.grid import check_pixels_per_inch

# Erlaubte Log-Stufen, wie sie das Standardmodul ``logging`` kennt.
LOG_LEVELS: frozenset[str] = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


@dataclass(frozen=True, slots=True)
class AppSettings:
    """Alle Einstellungen, die der Nutzer in der Konfigurationsdatei setzen kann.

    Attributes:
        log_level: Wie ausführlich geloggt wird, z. B. ``"INFO"``.
        beamer_display_name: Name des Bildschirms, auf dem das Beamer-Bild
            erscheinen soll. ``None`` heißt: automatisch wählen.
        theme: Kennung des Farbthemas, siehe :mod:`mapcaster.application.themes`.
        check_for_updates: Beim Start im Internet nach einer neuen Version suchen.
        beamer_pixels_per_inch: Ergebnis der Kalibrierung: wie viele Beamerpixel
            auf dem Tisch 1 Zoll messen. ``None`` heißt: noch nicht kalibriert.
    """

    log_level: str = "INFO"
    beamer_display_name: str | None = None
    theme: str = DEFAULT_THEME_ID
    check_for_updates: bool = True
    beamer_pixels_per_inch: float | None = None

    def __post_init__(self) -> None:
        """Prüft die Werte direkt beim Erzeugen, damit nie ungültige Einstellungen existieren.

        Raises:
            TypeError: Wenn ein Wert den falschen Typ hat (z. B. Zahl statt Text).
            ValueError: Wenn ein Wert außerhalb des erlaubten Bereichs liegt.
        """
        # Typen prüfen, weil die Werte aus einer von Hand bearbeiteten Datei kommen können.
        if not isinstance(self.log_level, str):
            msg = "log_level muss ein Text sein."
            raise TypeError(msg)
        if self.beamer_display_name is not None and not isinstance(self.beamer_display_name, str):
            msg = "beamer_display_name muss ein Text oder null sein."
            raise TypeError(msg)
        if not isinstance(self.theme, str):
            msg = "theme muss ein Text sein."
            raise TypeError(msg)
        if not isinstance(self.check_for_updates, bool):
            msg = "check_for_updates muss true oder false sein."
            raise TypeError(msg)

        ppi = self.beamer_pixels_per_inch
        # bool ist in Python eine Unterklasse von int, deshalb extra ausschließen.
        if ppi is not None and (isinstance(ppi, bool) or not isinstance(ppi, int | float)):
            msg = "beamer_pixels_per_inch muss eine Zahl oder null sein."
            raise TypeError(msg)

        if self.log_level not in LOG_LEVELS:
            allowed = ", ".join(sorted(LOG_LEVELS))
            msg = f"Ungültige Log-Stufe '{self.log_level}'. Erlaubt: {allowed}"
            raise ValueError(msg)
        if self.beamer_display_name is not None and not self.beamer_display_name.strip():
            msg = "beamer_display_name darf nicht leer sein (für automatisch: weglassen)."
            raise ValueError(msg)
        if self.theme not in theme_ids():
            allowed = ", ".join(sorted(theme_ids()))
            msg = f"Unbekanntes Theme '{self.theme}'. Erlaubt: {allowed}"
            raise ValueError(msg)
        if ppi is not None:
            check_pixels_per_inch(ppi)
