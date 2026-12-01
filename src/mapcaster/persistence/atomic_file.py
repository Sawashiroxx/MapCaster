"""Dateien so schreiben, dass ein Absturz die alte Fassung heil lässt."""

import os
from pathlib import Path


def write_text_atomic(path: Path, text: str) -> None:
    """Schreibt erst in eine Zwischendatei und ersetzt dann das Ziel (UTF-8).

    Der Ordner muss schon da sein.

    Raises:
        OSError: Wenn nicht geschrieben werden kann. Die alte Datei bleibt dann
            unverändert, die Zwischendatei wird entfernt.
    """
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8") as file:
            file.write(text)
            file.flush()
            # Erst auf die Platte, dann umbenennen: Sonst ist die Datei nach
            # einem Stromausfall womöglich leer.
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
