# ADR 0005: PyInstaller für das Windows-Programm

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

Erstes Auslieferungsziel ist Windows. Der Nutzer soll MapCaster starten können, ohne Python oder uv zu installieren. ADR 0001 hatte das Werkzeug offengelassen.

## Entscheidung

- **PyInstaller 6.22.3** (gepinnt in der Abhängigkeitsgruppe `build`).
- Modus **`--onedir`** (ein Ordner mit `MapCaster.exe` und `_internal/`), nicht `--onefile`.
- **`--windowed`**: kein Konsolenfenster.
- Gebaut wird mit `packaging/build-windows.ps1`, lokal und in der CI identisch.
- Die CI baut die .exe nur, wenn Lint und alle Tests grün sind, startet sie zur Probe und lädt den Ordner als Artefakt `MapCaster-windows` hoch (14 Tage).

## Begründung

- PyInstaller baut für das Betriebssystem, auf dem es läuft. Deshalb baut ein Windows-Runner der CI.
- **Lizenz:** Laut PyInstaller-Doku dürfen damit gebaute Programme jede Lizenz tragen, solange die Lizenzen der Abhängigkeiten eingehalten werden. Die eigene Lizenz (ADR 0007) bleibt also möglich.
- `--onedir`: Die Qt-Bibliotheken liegen als einzelne Dateien im Ordner `_internal/` statt in eine Datei verpackt. Das ist für die LGPL von Qt/PySide6 relevant, deren Bedingungen beim späteren Veröffentlichen genau zu prüfen sind.
- `--windowed`: Ohne Konsole gibt es kein `stderr`. `logging_setup.py` lässt die Konsolenausgabe dann weg und loggt nur in die Datei (getestet).

## Folgen

- Der Programmordner ist groß (Probebau unter Linux: rund 174 MB, fast alles Qt). Verkleinern ist ein späteres Thema.
- Noch kein Installer (.msi) und keine Code-Signatur. Windows SmartScreen kann beim ersten Start warnen.
- Linux-Paket (.deb o. Ä.) folgt später mit eigenem ADR.
