"""Neuestes Release von GitHub abrufen (Umsetzung von ``ReleaseFeed``).

Nutzt die öffentliche GitHub-REST-API ohne Anmeldung. Das klappt nur, weil das
Repository öffentlich ist. Abgerufen wird nur die Release-Info, kein Code.
"""

import http.client
import json
import logging
import re
import urllib.request
from collections.abc import Callable
from typing import Any

from mapcaster.application.updates import ReleaseInfo, UpdateError
from mapcaster.domain.version import Version

logger = logging.getLogger(__name__)

REPOSITORY = "Sawashiroxx/MapCaster"
API_URL = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
# Downloads werden nur von genau dieser Adresse angenommen.
DOWNLOAD_PREFIX = f"https://github.com/{REPOSITORY}/releases/download/"
TIMEOUT_SECONDS = 10

_SHA256 = re.compile(r"^sha256:([0-9a-f]{64})$")

JsonFetcher = Callable[[str], Any]


def fetch_json(url: str) -> Any:
    """Lädt JSON per HTTPS, wie es die GitHub-Doku für die REST-API vorsieht.

    Args:
        url: Adresse der API.

    Returns:
        Die geparste Antwort.

    Raises:
        UpdateError: Bei Netzwerkfehlern oder ungültigem JSON.
    """
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "MapCaster-Updater",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    # OSError umfasst URLError, Zeitüberschreitung und Verbindungsabbruch beim Lesen.
    except (
        OSError,
        http.client.HTTPException,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as error:
        msg = f"Update-Info konnte nicht abgerufen werden: {error}"
        raise UpdateError(msg) from error


class GitHubReleaseFeed:
    """Liest das neueste Release von GitHub."""

    def __init__(self, fetch: JsonFetcher = fetch_json) -> None:
        """Legt fest, wie JSON geholt wird.

        Args:
            fetch: Funktion, die eine URL in JSON verwandelt (in Tests ersetzbar).
        """
        self._fetch = fetch

    def latest(self) -> ReleaseInfo:
        """Gibt das neueste Release mit Windows-ZIP zurück.

        Raises:
            UpdateError: Wenn die Antwort fehlt, unvollständig oder nicht
                vertrauenswürdig ist (keine Prüfsumme, fremde Download-Adresse).
        """
        data = self._fetch(API_URL)
        try:
            return _parse_release(data)
        except (KeyError, TypeError, ValueError) as error:
            msg = f"Release-Info von GitHub ist unbrauchbar: {error}"
            raise UpdateError(msg) from error


def _parse_release(data: Any) -> ReleaseInfo:
    version = Version.parse(str(data["tag_name"]))
    expected_name = f"MapCaster-{version}-windows.zip"
    asset = next((a for a in data["assets"] if a["name"] == expected_name), None)
    if asset is None:
        msg = f"Release {version} hat keine Datei {expected_name}."
        raise ValueError(msg)

    url = str(asset["browser_download_url"])
    if not url.startswith(DOWNLOAD_PREFIX):
        msg = f"Unerwartete Download-Adresse: {url}"
        raise ValueError(msg)

    digest = _SHA256.match(str(asset.get("digest") or ""))
    if digest is None:
        # Ohne Prüfsumme lässt sich die Datei nicht verifizieren: lieber kein Update.
        msg = f"{expected_name} hat keine SHA-256-Prüfsumme."
        raise ValueError(msg)

    return ReleaseInfo(
        version=version,
        page_url=str(data["html_url"]),
        notes=str(data.get("body") or ""),
        download_url=url,
        download_size=int(asset["size"]),
        sha256=digest.group(1),
    )
