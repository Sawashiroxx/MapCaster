"""Update-Datei herunterladen und ihre Prüfsumme kontrollieren."""

import hashlib
import logging
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from mapcaster.application.updates import UpdateError

logger = logging.getLogger(__name__)

CHUNK_SIZE = 256 * 1024
TIMEOUT_SECONDS = 30

ProgressCallback = Callable[[int, int], None]
"""Wird mit (geladene Bytes, Gesamtgröße) aufgerufen."""


def download_verified(
    url: str,
    target: Path,
    expected_size: int,
    expected_sha256: str,
    progress: ProgressCallback | None = None,
) -> Path:
    """Lädt eine Datei herunter und prüft Größe und SHA-256.

    Stimmt etwas nicht, wird die Datei gelöscht. So wird nie eine
    manipulierte oder abgebrochene Datei installiert.

    Args:
        url: Download-Adresse.
        target: Zieldatei (wird überschrieben).
        expected_size: Erwartete Größe in Bytes.
        expected_sha256: Erwartete Prüfsumme (64 Hex-Zeichen).
        progress: Optional, meldet den Fortschritt.

    Returns:
        Pfad der geprüften Datei.

    Raises:
        UpdateError: Bei Netzwerkfehler, falscher Größe oder falscher Prüfsumme.
    """
    sha256 = hashlib.sha256()
    loaded = 0
    try:
        with (
            urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response,
            target.open("wb") as file,
        ):
            while chunk := response.read(CHUNK_SIZE):
                file.write(chunk)
                sha256.update(chunk)
                loaded += len(chunk)
                if loaded > expected_size:
                    msg = "Die Datei ist größer als angekündigt."
                    raise UpdateError(msg)
                if progress is not None:
                    progress(loaded, expected_size)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        target.unlink(missing_ok=True)
        msg = f"Download fehlgeschlagen: {error}"
        raise UpdateError(msg) from error
    except UpdateError:
        target.unlink(missing_ok=True)
        raise

    if loaded != expected_size:
        target.unlink(missing_ok=True)
        msg = f"Download unvollständig ({loaded} von {expected_size} Bytes)."
        raise UpdateError(msg)
    if sha256.hexdigest() != expected_sha256:
        target.unlink(missing_ok=True)
        msg = "Prüfsumme stimmt nicht, die Datei wird nicht verwendet."
        raise UpdateError(msg)

    logger.info("Update heruntergeladen und geprüft: %s", target)
    return target
