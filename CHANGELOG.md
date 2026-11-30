# Changelog

Alle wichtigen Änderungen an MapCaster stehen hier.
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

### Hinzugefügt

- Karte öffnen (*Datei → Karte öffnen …*, `Strg+O`): PNG, JPG, WEBP. Anzeige im DM-Fenster und auf dem Beamer, seitenverhältnistreu und mittig; außerhalb der Karte bleibt der Beamer schwarz. Fehlerhafte Dateien führen zu einer Meldung, die alte Karte bleibt.
- Themes: Drachenhort (dunkel, D&D-Stil, Standard), Drachenblut (schwarz-rot, Goth), Mitternacht (dunkel), Pergament (hell). Auswahl unter *Ansicht → Theme*, gespeichert in `settings.json`. Lesbarkeit per Kontrasttest nach WCAG geprüft.
- Programm-Icon (Beamer projiziert auf einen W20 und eine Battlemap) für die .exe, Fenster und Taskleiste.
- Windows-Programm: `packaging/build-windows.ps1` baut `MapCaster.exe` mit PyInstaller. Die CI baut es nach grünen Tests, startet es zur Probe und stellt es als Artefakt `MapCaster-windows` bereit.
- Ohne Konsole (die .exe) wird nur in die Logdatei geloggt.

- Projekt-Grundgerüst mit Python 3.14+, PySide6 und uv (Abhängigkeiten fest in `uv.lock`).
- Schichtenaufbau `domain` / `application` / `persistence` / `ui`.
- DM-Fenster mit Menü "Datei → Beenden" (`Strg+Q`).
- Schwarzes, randloses Beamer-Fenster. Bei zwei Bildschirmen automatisch im Vollbild auf dem zweiten, bei einem Bildschirm als normales Fenster.
- Einstellungsdatei `settings.json` (Log-Stufe, Beamer-Bildschirm) im Benutzerverzeichnis.
- Logging in Konsole und rotierende Logdatei.
- Tests (pytest, pytest-qt) mit Mindestabdeckung 80 % der Logikschicht.
- Architektur-Test, der die Schichtenregeln und das `print()`-Verbot erzwingt.
- CI mit GitHub Actions: Ruff, mypy und Tests auf Linux und Windows mit Python 3.14 und 3.15.
- Dokumentation: README, CONTRIBUTING, Architektur, Entscheidungsprotokolle (ADR), Benutzerhandbuch.
