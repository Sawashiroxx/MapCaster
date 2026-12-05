"""Frühere Stände: Szenen, die vor einem Kartenwechsel beiseitegelegt wurden."""

import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# So viele Stände bleiben liegen.
MAX_ENTRIES = 8
SUFFIX = ".mcscene"
# Lange Kartennamen kürzen, sonst wird der Pfad unter Windows zu lang.
MAX_NAME_LENGTH = 40
_TIME_FORMAT = "%Y%m%d-%H%M%S-%f"
_PATTERN = re.compile(r"stand-(\d{8}-\d{6}-\d{6})-(.+)")


@dataclass(frozen=True, slots=True)
class HistoryEntry:
    """Ein früherer Stand.

    Attributes:
        path: Szenendatei.
        map_name: Name der Karte.
        saved_at: Wann er beiseitegelegt wurde.
    """

    path: Path
    map_name: str
    saved_at: datetime


class SceneHistory:
    """Ordner mit den früheren Ständen."""

    def __init__(self, folder: Path) -> None:
        """Merkt sich den Ordner; er entsteht beim ersten Stand."""
        self.folder = folder

    def new_path(self, map_path: Path, now: datetime) -> Path:
        """Dateiname für einen neuen Stand; legt den Ordner an.

        Raises:
            OSError: Ordner lässt sich nicht anlegen.
        """
        self.folder.mkdir(parents=True, exist_ok=True)
        name = _plain_name(map_path.stem)[:MAX_NAME_LENGTH]
        return self.folder / f"stand-{now.strftime(_TIME_FORMAT)}-{name}{SUFFIX}"

    def entries(self) -> list[HistoryEntry]:
        """Alle Stände, der neueste zuerst."""
        found = []
        for path in self.folder.glob(f"stand-*{SUFFIX}"):
            match = _PATTERN.fullmatch(path.stem)
            if match is None:
                continue
            try:
                saved_at = datetime.strptime(match[1], _TIME_FORMAT)
            except ValueError:
                continue
            found.append(HistoryEntry(path, match[2], saved_at))
        return sorted(found, key=lambda entry: entry.saved_at, reverse=True)

    def prune(self, in_use: Path | None, opening: Path | None = None) -> None:
        """Entfernt die ältesten Stände über :data:`MAX_ENTRIES` samt Kartenkopie.

        Args:
            in_use: Karte, die gerade offen ist. Ihr Stand bleibt.
            opening: Stand, der gerade geöffnet wird. Er bleibt samt Kartenkopie,
                sonst wäre er weg, während er noch geladen wird.
        """
        for entry in self.entries()[MAX_ENTRIES:]:
            if opening is not None and entry.path.resolve() == opening.resolve():
                continue
            copies = list(self.folder.glob(f"{_escape(entry.path.stem)}-karte.*"))
            if in_use is not None and in_use.resolve() in [copy.resolve() for copy in copies]:
                continue
            try:
                for file in (entry.path, *copies):
                    file.unlink(missing_ok=True)
            except OSError:
                logger.exception("Alter Stand konnte nicht entfernt werden: %s", entry.path)


def _plain_name(stem: str) -> str:
    """Name ohne den Vorsatz, wenn die Karte selbst aus einem Stand kommt."""
    match = _PATTERN.fullmatch(stem)
    return match[2].removesuffix("-karte") if match is not None else stem


def _escape(stem: str) -> str:
    """Sonderzeichen für ``glob`` entschärfen (Kartennamen können ``[1]`` enthalten)."""
    return re.sub(r"([\[\]*?])", r"[\1]", stem)
