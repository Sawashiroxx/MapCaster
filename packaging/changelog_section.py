"""Gibt den CHANGELOG-Abschnitt einer Version aus (für die Release-Notizen).

Aufruf:  python packaging/changelog_section.py 0.1.0 notes.md
Ergebnis: notes.md (UTF-8) mit dem Text zwischen "## [0.1.0] ..." und der
nächsten "## ["-Überschrift.

Geschrieben wird direkt in eine Datei, weil die Windows-Konsole nicht jedes
Zeichen (z. B. "→") ausgeben kann.
Beendet sich mit Fehler, wenn es den Abschnitt nicht gibt, damit kein
Release ohne Änderungsbeschreibung entsteht.
"""

import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"


def extract_section(changelog: str, version: str) -> str:
    """Schneidet den Abschnitt einer Version aus dem CHANGELOG-Text.

    Args:
        changelog: Kompletter Inhalt von CHANGELOG.md.
        version: Versionsnummer ohne "v", z. B. ``"0.1.0"``.

    Returns:
        Der Abschnitt ohne Überschrift, ohne Leerzeilen am Rand.

    Raises:
        LookupError: Wenn es keinen Abschnitt für die Version gibt oder er leer ist.
    """
    heading = f"## [{version}]"
    lines = changelog.splitlines()
    try:
        start = next(i for i, line in enumerate(lines) if line.startswith(heading))
    except StopIteration:
        msg = f"Kein Abschnitt '{heading}' in CHANGELOG.md."
        raise LookupError(msg) from None

    section: list[str] = []
    for line in lines[start + 1 :]:
        # Nächster Versionsabschnitt oder Linkliste am Ende beendet den Abschnitt.
        if line.startswith("## [") or (line.startswith("[") and "]: http" in line):
            break
        section.append(line)

    text = "\n".join(section).strip()
    if not text:
        msg = f"Abschnitt '{heading}' ist leer."
        raise LookupError(msg)
    return text


def main(argv: list[str]) -> int:
    """Kommandozeilen-Einstieg: ``<version> <ausgabedatei>``."""
    if len(argv) != 2:  # noqa: PLR2004 - genau zwei Argumente
        sys.stderr.write("Aufruf: changelog_section.py <version> <ausgabedatei>\n")
        return 2
    version, output = argv
    try:
        section = extract_section(CHANGELOG.read_text(encoding="utf-8"), version)
    except LookupError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    Path(output).write_text(section + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
