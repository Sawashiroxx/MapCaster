"""Anwendungsfall: Einstellungen während des Betriebs ändern und speichern."""

import dataclasses
import logging
from typing import Protocol

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.settings import MAX_RECENT_SCENES, AppSettings
from mapcaster.application.themes import Theme, get_theme
from mapcaster.domain.units import Units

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

    def set_auto_reveal(self, enabled: bool) -> None:
        """Schaltet das Lichten des Nebels um Figuren ein oder aus und speichert das."""
        self._settings = dataclasses.replace(self._settings, auto_reveal=enabled)
        self._save(f"Sicht der Figuren: {'an' if enabled else 'aus'}")

    def set_search_radius(self, fields: int) -> None:
        """Merkt sich, wie weit Suchen und passive Wahrnehmung reichen."""
        if fields == self._settings.search_radius:
            return
        self._settings = dataclasses.replace(self._settings, search_radius=fields)
        self._save(f"Suchradius: {fields} Felder")

    def set_show_combat(self, visible: bool) -> None:
        """Merkt sich, ob die Kampf-Werkzeuge eingeblendet sind."""
        self._settings = dataclasses.replace(self._settings, show_combat=visible)
        self._save(f"Kampf-Werkzeuge: {'an' if visible else 'aus'}")

    def add_recent_scene(self, path: str) -> None:
        """Setzt eine Szene an die Spitze der zuletzt benutzten."""
        others = [known for known in self._settings.recent_scenes if known != path]
        self._set_recent((path, *others))

    def forget_recent_scene(self, path: str) -> None:
        """Nimmt eine Szene aus der Liste, z. B. weil es die Datei nicht mehr gibt."""
        if path in self._settings.recent_scenes:
            self._set_recent(tuple(p for p in self._settings.recent_scenes if p != path))

    def _set_recent(self, paths: tuple[str, ...]) -> None:
        self._settings = dataclasses.replace(
            self._settings, recent_scenes=paths[:MAX_RECENT_SCENES]
        )
        self._save("Zuletzt benutzte Szenen")

    def set_units(self, units: Units) -> None:
        """Speichert die Maßeinheiten."""
        self._settings = dataclasses.replace(self._settings, units=units.value)
        self._save(f"Maßeinheiten: {units.value}")

    def set_beamer_display_name(self, name: str | None) -> None:
        """Speichert, auf welchen Bildschirm das Beamer-Fenster gehört.

        Args:
            name: Name des Bildschirms oder ``None`` für "automatisch".

        Raises:
            ValueError: Name leer. Dann ändert sich nichts.
        """
        self._settings = dataclasses.replace(self._settings, beamer_display_name=name)
        self._save(f"Beamer-Bildschirm: {name or 'automatisch'}")

    def profile(self, key: str) -> DisplayProfile:
        """Einstellungen eines Tisch-Geräts; unbekannte Geräte haben die Standardwerte."""
        return self._settings.display_profiles.get(key, DisplayProfile())

    def set_profile(self, key: str, profile: DisplayProfile) -> None:
        """Speichert die Einstellungen eines Tisch-Geräts.

        Args:
            key: Schlüssel des Geräts (``Display.profile_key``).
            profile: Die neuen Werte.
        """
        profiles = {**self._settings.display_profiles, key: profile}
        self._settings = dataclasses.replace(self._settings, display_profiles=profiles)
        self._save(f"Tisch-Gerät {key}: {profile}")

    def adopt_calibration(self, key: str) -> None:
        """Übergibt die Kalibrierung aus der Zeit vor den Geräteprofilen an ein Gerät.

        Nur beim ersten Gerät; hat es schon eine eigene Kalibrierung, bleibt sie.
        """
        old = self._settings.beamer_pixels_per_inch
        if old is None:
            return
        profile = self.profile(key)
        if profile.pixels_per_inch is None:
            profile = dataclasses.replace(profile, pixels_per_inch=old)
        self._settings = dataclasses.replace(self._settings, beamer_pixels_per_inch=None)
        self.set_profile(key, profile)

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
