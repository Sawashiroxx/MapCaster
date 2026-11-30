"""Anwendungsfall: prüfen, ob es eine neuere MapCaster-Version gibt.

Woher die Release-Infos kommen (GitHub), steckt hinter der Schnittstelle
:class:`ReleaseFeed`. Die Umsetzung liegt in
:mod:`mapcaster.infrastructure.github_releases`.
"""

import logging
from dataclasses import dataclass
from typing import Protocol

from mapcaster.domain.version import Version

logger = logging.getLogger(__name__)


class UpdateError(Exception):
    """Prüfen, Herunterladen oder Installieren eines Updates ist gescheitert."""


@dataclass(frozen=True, slots=True)
class ReleaseInfo:
    """Ein veröffentlichtes Release mit Windows-Download.

    Attributes:
        version: Versionsnummer des Releases.
        page_url: Webseite des Releases.
        notes: Änderungen (Text aus dem CHANGELOG).
        download_url: Adresse der ZIP-Datei.
        download_size: Größe der ZIP-Datei in Bytes.
        sha256: Prüfsumme der ZIP-Datei (64 Hex-Zeichen, klein).
    """

    version: Version
    page_url: str
    notes: str
    download_url: str
    download_size: int
    sha256: str


class ReleaseFeed(Protocol):
    """Liefert das neueste veröffentlichte Release."""

    def latest(self) -> ReleaseInfo:
        """Gibt das neueste Release zurück.

        Raises:
            UpdateError: Wenn keine Verbindung besteht oder die Antwort unbrauchbar ist.
        """
        ...


def find_update(feed: ReleaseFeed, current: str) -> ReleaseInfo | None:
    """Prüft, ob es eine neuere Version als die laufende gibt.

    Args:
        feed: Quelle der Release-Infos.
        current: Laufende Version, z. B. ``"0.1.0"``.

    Returns:
        Das neuere Release oder ``None``, wenn MapCaster aktuell ist oder die
        laufende Version keine Release-Version ist (z. B. ``0.2.0.dev0`` beim
        Entwickeln).

    Raises:
        UpdateError: Wenn die Prüfung selbst scheitert (z. B. offline).
    """
    try:
        running = Version.parse(current)
    except ValueError:
        logger.info("Entwicklungsversion %s: keine Update-Prüfung.", current)
        return None

    release = feed.latest()
    if release.version > running:
        logger.info("Update verfügbar: %s (laufend: %s)", release.version, running)
        return release
    logger.info("MapCaster ist aktuell (%s).", running)
    return None
