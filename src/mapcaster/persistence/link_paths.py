"""Pfade verknüpfter Szenen: relativ zur Datei speichern, beim Laden wiederfinden.

So bleiben die Orte einer Weltkarte verknüpft, wenn der DM den ganzen
Kampagnenordner verschiebt oder auf einem anderen Rechner öffnet.
"""

import os
from pathlib import Path, PureWindowsPath


def stored_link(link: str, base_dir: Path) -> str:
    """Wie ein Pfad gespeichert wird: relativ zu ``base_dir``, wenn das geht."""
    try:
        return Path(os.path.relpath(Path(link).absolute(), base_dir.absolute())).as_posix()
    except ValueError:
        # Unter Windows: Szene auf einem anderen Laufwerk.
        return link


def loaded_link(stored: str, base_dir: Path) -> str:
    """Pfad aus der Datei: relativ zu ``base_dir``, sonst absolut.

    Fehlt die Datei unter dem gespeicherten Pfad (ältere Dateien, anderer
    Rechner), wird sie unter ihrem Namen neben der Datei gesucht.
    """
    path = Path(stored)
    if not path.is_absolute() and "\\" not in stored and ":" not in stored:
        return os.path.normpath(base_dir.absolute() / path)
    if path.is_file():
        return stored
    nearby = base_dir / PureWindowsPath(stored).name
    return str(nearby) if nearby.is_file() else stored
