"""Anwendungsfall: Einstellungen während des Betriebs ändern und speichern."""

import dataclasses
import logging
from typing import Protocol

from mapcaster.application.settings import AppSettings
from mapcaster.application.themes import Theme, get_theme

logger = logging.getLogger(__name__)


class SettingsStore(Protocol):
    """Alles, was Einstellungen speichern kann.

    Die Anwendungsschicht kennt nur diese Schnittstelle, nicht die
    JSON-Datei dahinter. :class:`mapcaster.persistence.settings_repository.JsonSettingsRepository`
    erfüllt sie.
    """

    def save(self, settings: AppSettings) -> None:
        """Speichert die Einstellungen."""


class SettingsService:
    """Hält die aktuellen Einstellungen und speichert Änderungen sofort."""

    def __init__(self, settings: AppSettings, store: SettingsStore) -> None:
        """Startet mit bereits geladenen Einstellungen.

        Args:
            settings: Die beim Start geladenen Einstellungen.
            store: Wohin Änderungen gespeichert werden.
        """
        self._settings = settings
        self._store = store

    @property
    def current(self) -> AppSettings:
        """Die aktuell gültigen Einstellungen."""
        return self._settings

    @property
    def current_theme(self) -> Theme:
        """Das aktuell gewählte Theme."""
        return get_theme(self._settings.theme)

    def set_check_for_updates(self, enabled: bool) -> None:
        """Schaltet die Update-Suche beim Start ein oder aus und speichert das.

        Args:
            enabled: ``True`` für "beim Start suchen".
        """
        self._settings = dataclasses.replace(self._settings, check_for_updates=enabled)
        self._save(f"Update-Suche beim Start: {'an' if enabled else 'aus'}")

    def set_beamer_display_name(self, name: str | None) -> None:
        """Speichert, auf welchen Bildschirm das Beamer-Fenster gehört.

        Args:
            name: Name des Bildschirms oder ``None`` für "automatisch".

        Raises:
            ValueError: Name leer. Dann ändert sich nichts.
        """
        self._settings = dataclasses.replace(self._settings, beamer_display_name=name)
        self._save(f"Beamer-Bildschirm: {name or 'automatisch'}")

    def set_beamer_pixels_per_inch(self, value: float) -> None:
        """Speichert das Ergebnis der Beamer-Kalibrierung.

        Args:
            value: Beamerpixel pro Zoll auf dem Tisch.

        Raises:
            ValueError: Wert unplausibel (siehe :class:`AppSettings`). Dann ändert sich nichts.
        """
        self._settings = dataclasses.replace(self._settings, beamer_pixels_per_inch=value)
        self._save(f"Kalibrierung: {value:.2f} Pixel pro Zoll")

    def change_theme(self, theme_id: str) -> Theme:
        """Wechselt das Theme und speichert die Wahl.

        Kann die Datei nicht geschrieben werden, gilt das Theme trotzdem für
        diese Sitzung. Der Fehler wird geloggt, beim nächsten Start ist dann
        wieder das alte Theme aktiv.

        Args:
            theme_id: Kennung des neuen Themes.

        Returns:
            Das neue Theme.

        Raises:
            UnknownThemeError: Wenn es das Theme nicht gibt. Dann ändert sich nichts.
        """
        theme = get_theme(theme_id)
        self._settings = dataclasses.replace(self._settings, theme=theme.theme_id)
        self._save(f"Theme gewechselt: {theme.theme_id}")
        return theme

    def _save(self, what: str) -> None:
        """Speichert; ein Schreibfehler wird geloggt, die Änderung gilt trotzdem."""
        try:
            self._store.save(self._settings)
        except OSError:
            logger.exception("Einstellung nicht gespeichert (%s).", what)
        else:
            logger.info(what)
