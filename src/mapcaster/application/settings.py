"""Benutzereinstellungen der Anwendung.

Die Einstellungen sind ein unveränderliches Objekt. Wer etwas ändern will,
erzeugt mit :func:`dataclasses.replace` eine neue Instanz. Gespeichert und
geladen wird über :mod:`mapcaster.persistence.settings_repository`.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.themes import DEFAULT_THEME_ID, theme_ids
from mapcaster.domain.grid import check_pixels_per_inch
from mapcaster.domain.units import Units

# Erlaubte Log-Stufen, wie sie das Standardmodul ``logging`` kennt.
LOG_LEVELS: frozenset[str] = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})

# So viele Szenen stehen im Menü.
MAX_RECENT_SCENES = 8
# Suchradius in Feldern: 3 Felder = 15 Fuß, mehr als 24 (120 Fuß) ergibt keinen Sinn.
DEFAULT_SEARCH_RADIUS = 3
MAX_SEARCH_RADIUS = 24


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
            auf dem Tisch 1 Zoll messen. Aus der Zeit vor den Geräteprofilen;
            das erste Tisch-Gerät im Vollbild übernimmt den Wert.
        display_profiles: Kalibrierung, Drehung und Helligkeit je Gerät.
        auto_reveal: Nebel um Figuren mit Sichtweite lichten.
        show_combat: Kampf-Werkzeuge einblenden.
        recent_scenes: Zuletzt benutzte Szenen (Pfade), die neueste zuerst.
        units: Maßeinheiten, siehe :class:`mapcaster.domain.units.Units`.
        search_radius: So weit (Felder) reicht Suchen und passive Wahrnehmung.
    """

    log_level: str = "INFO"
    beamer_display_name: str | None = None
    theme: str = DEFAULT_THEME_ID
    check_for_updates: bool = True
    beamer_pixels_per_inch: float | None = None
    display_profiles: Mapping[str, DisplayProfile] = field(default_factory=dict)
    auto_reveal: bool = False
    show_combat: bool = False
    units: str = Units.METRIC.value
    recent_scenes: tuple[str, ...] = ()
    search_radius: int = DEFAULT_SEARCH_RADIUS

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

        for name in ("auto_reveal", "show_combat"):
            if not isinstance(getattr(self, name), bool):
                msg = f"{name} muss true oder false sein."
                raise TypeError(msg)

        _check_units(self.units)
        _check_search_radius(self.search_radius)
        # Aus JSON kommt eine Liste.
        object.__setattr__(self, "recent_scenes", _texts(self.recent_scenes))
        profiles = self.display_profiles
        if not isinstance(profiles, Mapping) or not all(
            isinstance(key, str) and isinstance(profile, DisplayProfile)
            for key, profile in profiles.items()
        ):
            msg = "display_profiles muss Geräte auf Profile abbilden."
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


def _check_search_radius(radius: object) -> None:
    if isinstance(radius, bool) or not isinstance(radius, int):
        msg = "search_radius muss eine ganze Zahl sein."
        raise TypeError(msg)
    if not 1 <= radius <= MAX_SEARCH_RADIUS:
        msg = f"search_radius muss zwischen 1 und {MAX_SEARCH_RADIUS} liegen."
        raise ValueError(msg)


def _check_units(value: object) -> None:
    if not isinstance(value, str):
        msg = "units muss ein Text sein."
        raise TypeError(msg)
    if value not in {units.value for units in Units}:
        msg = f"Unbekannte Maßeinheiten '{value}'."
        raise ValueError(msg)


def _texts(value: object) -> tuple[str, ...]:
    if not isinstance(value, list | tuple) or not all(isinstance(item, str) for item in value):
        msg = "recent_scenes muss eine Liste von Texten sein."
        raise TypeError(msg)
    return tuple(value)[:MAX_RECENT_SCENES]
