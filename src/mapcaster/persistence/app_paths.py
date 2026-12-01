"""Speicherorte der Anwendung je Betriebssystem.

Die Pfade kommen von der Bibliothek ``platformdirs``, damit MapCaster sich an
die Regeln von Windows und Linux hält (z. B. ``%LOCALAPPDATA%`` bzw.
``~/.config``) und nichts hart im Code steht.
"""

from dataclasses import dataclass
from pathlib import Path

from platformdirs import PlatformDirs

APP_NAME = "MapCaster"
SETTINGS_FILE_NAME = "settings.json"
LOG_FILE_NAME = "mapcaster.log"
AUTOSAVE_FILE_NAME = "zuletzt.mcscene"
TEMPLATES_FILE_NAME = "vorlagen.json"
LOCK_FILE_NAME = "mapcaster.lock"


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Alle Verzeichnisse und Dateien, die MapCaster benutzt.

    Attributes:
        config_dir: Ordner für Einstellungen.
        log_dir: Ordner für Logdateien.
    """

    config_dir: Path
    log_dir: Path

    @property
    def settings_file(self) -> Path:
        """Pfad der Einstellungsdatei."""
        return self.config_dir / SETTINGS_FILE_NAME

    @property
    def autosave_file(self) -> Path:
        """Automatisch gespeicherte letzte Szene."""
        return self.config_dir / AUTOSAVE_FILE_NAME

    @property
    def templates_file(self) -> Path:
        """Eigene Vorlagen für Monster, Fallen und Rätsel."""
        return self.config_dir / TEMPLATES_FILE_NAME

    @property
    def lock_file(self) -> Path:
        """Sperrdatei: MapCaster läuft nur einmal."""
        return self.config_dir / LOCK_FILE_NAME

    @property
    def log_file(self) -> Path:
        """Pfad der Logdatei."""
        return self.log_dir / LOG_FILE_NAME

    @classmethod
    def for_current_user(cls) -> AppPaths:
        """Ermittelt die Standardpfade für den angemeldeten Benutzer.

        Returns:
            Die Pfade. Die Ordner werden hier *nicht* angelegt; das passiert
            erst beim Schreiben.
        """
        # appauthor=False: unter Windows kein zusätzlicher Firmen-Unterordner.
        dirs = PlatformDirs(appname=APP_NAME, appauthor=False)
        return cls(config_dir=dirs.user_config_path, log_dir=dirs.user_log_path)
