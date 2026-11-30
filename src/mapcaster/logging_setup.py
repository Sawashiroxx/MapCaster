"""Einrichtung des Loggings über das Standardmodul ``logging``.

Alle Module holen sich ihren Logger mit ``logging.getLogger(__name__)``.
Diese Datei legt nur einmal beim Start fest, *wohin* geloggt wird:
in die Konsole (falls vorhanden) und in eine rotierende Logdatei.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"

# Rotation: höchstens 5 Dateien à 1 MB, damit das Log nie die Platte vollmacht.
MAX_LOG_BYTES = 1_000_000
LOG_BACKUP_COUNT = 4


def configure_logging(level: str, log_file: Path | None) -> None:
    """Richtet Konsolen- und Datei-Logging für die ganze Anwendung ein.

    Args:
        level: Log-Stufe, z. B. ``"INFO"``.
        log_file: Pfad der Logdatei oder ``None`` für nur Konsole.
    """
    handlers: list[logging.Handler] = []
    # Ohne Konsole (z. B. als .exe ohne Konsolenfenster) gibt es kein stderr.
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    file_error: OSError | None = None

    if log_file is not None:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            handlers.append(
                RotatingFileHandler(
                    log_file,
                    maxBytes=MAX_LOG_BYTES,
                    backupCount=LOG_BACKUP_COUNT,
                    encoding="utf-8",
                )
            )
        except OSError as error:
            # Ohne Logdatei kann das Programm trotzdem laufen; gemeldet wird es unten.
            file_error = error

    # force=True ersetzt eine evtl. schon vorhandene Konfiguration (z. B. in Tests).
    logging.basicConfig(level=level, format=LOG_FORMAT, handlers=handlers, force=True)

    if file_error is not None:
        logging.getLogger(__name__).error(
            "Logdatei %s kann nicht geöffnet werden, es wird nur in die Konsole geloggt: %s",
            log_file,
            file_error,
        )
