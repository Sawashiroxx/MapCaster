"""Laden und Speichern der Einstellungen als JSON-Datei.

Format der Datei (alle Felder optional)::

    {
      "log_level": "INFO",
      "beamer_display_name": "HDMI-1"
    }

Unbekannte Felder werden mit einer Warnung ignoriert, damit eine neuere
Konfigurationsdatei eine ältere Programmversion nicht abstürzen lässt.
"""

import json
import logging
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

from mapcaster.application.display_profile import DisplayProfile
from mapcaster.application.settings import AppSettings
from mapcaster.persistence.atomic_file import write_text_atomic

logger = logging.getLogger(__name__)


# Endung für die Sicherung einer kaputten Einstellungsdatei.
BROKEN_SUFFIX = ".kaputt"


class SettingsFileError(Exception):
    """Die Einstellungsdatei existiert, ist aber nicht lesbar oder ungültig."""


class JsonSettingsRepository:
    """Liest und schreibt :class:`AppSettings` in eine JSON-Datei."""

    def __init__(self, file_path: Path) -> None:
        """Legt fest, mit welcher Datei gearbeitet wird.

        Args:
            file_path: Pfad zur Einstellungsdatei.
        """
        self._file_path = file_path

    @property
    def file_path(self) -> Path:
        """Pfad zur Einstellungsdatei."""
        return self._file_path

    def load(self) -> AppSettings:
        """Lädt die Einstellungen.

        Returns:
            Die gelesenen Einstellungen oder die Standardwerte, wenn die
            Datei noch nicht existiert (erster Start).

        Raises:
            SettingsFileError: Wenn die Datei kaputt ist oder ungültige Werte enthält.
        """
        if not self._file_path.exists():
            logger.info("Keine Einstellungsdatei unter %s, nutze Standardwerte.", self._file_path)
            return AppSettings()

        try:
            raw = json.loads(self._file_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
            msg = f"Einstellungsdatei {self._file_path} ist nicht lesbar: {error}"
            raise SettingsFileError(msg) from error

        if not isinstance(raw, dict):
            msg = f"Einstellungsdatei {self._file_path} muss ein JSON-Objekt enthalten."
            raise SettingsFileError(msg)

        return self._to_settings(raw)

    def save(self, settings: AppSettings) -> None:
        """Speichert die Einstellungen und legt den Ordner bei Bedarf an.

        Args:
            settings: Die zu speichernden Einstellungen.

        Raises:
            OSError: Wenn die Datei nicht geschrieben werden kann.
        """
        text = json.dumps(asdict(settings), indent=2, ensure_ascii=False)
        self._file_path.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(self._file_path, text + "\n")
        logger.info("Einstellungen gespeichert: %s", self._file_path)

    def back_up_broken_file(self) -> Path | None:
        """Benennt eine unlesbare Einstellungsdatei in ``<name>.kaputt`` um.

        So überschreibt das nächste Speichern nicht die Einträge des Nutzers.
        Eine ältere Sicherung wird dabei ersetzt.

        Returns:
            Pfad der Sicherung oder ``None``, wenn es keine Datei gab.

        Raises:
            OSError: Wenn das Umbenennen scheitert.
        """
        if not self._file_path.exists():
            return None
        backup = self._file_path.with_name(self._file_path.name + BROKEN_SUFFIX)
        self._file_path.replace(backup)
        return backup

    def _to_settings(self, raw: dict[str, Any]) -> AppSettings:
        """Wandelt das gelesene JSON-Objekt in :class:`AppSettings` um."""
        known = {field.name for field in fields(AppSettings)}
        unknown = sorted(raw.keys() - known)
        if unknown:
            logger.warning("Unbekannte Einstellungen werden ignoriert: %s", ", ".join(unknown))

        values = {key: value for key, value in raw.items() if key in known}
        try:
            if "display_profiles" in values:
                values["display_profiles"] = {
                    key: _profile(profile) for key, profile in values["display_profiles"].items()
                }
            return AppSettings(**values)
        except (AttributeError, TypeError, ValueError, OverflowError) as error:
            msg = f"Ungültiger Wert in {self._file_path}: {error}"
            raise SettingsFileError(msg) from error


def _profile(raw: object) -> DisplayProfile:
    """Ein Geräteprofil; Felder einer neueren Version werden übersprungen statt abgelehnt."""
    if not isinstance(raw, dict):
        msg = "Ein Geräteprofil muss ein Objekt sein."
        raise TypeError(msg)
    known = {field.name for field in fields(DisplayProfile)}
    unknown = sorted(raw.keys() - known)
    if unknown:
        logger.warning("Unbekannte Profilwerte werden ignoriert: %s", ", ".join(unknown))
    return DisplayProfile(**{key: value for key, value in raw.items() if key in known})
