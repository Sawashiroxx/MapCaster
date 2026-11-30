# ADR 0004: Einstellungen als JSON im Benutzerverzeichnis

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

Anforderung: Einstellungen in einer Konfigurationsdatei, nichts hart im Code. Szenen und Kalibrierprofile werden laut Anforderungen ohnehin als JSON gespeichert.

## Entscheidung

- Einstellungen liegen in `settings.json`, gelesen und geschrieben mit dem Standardmodul `json`.
- Der Ordner kommt von **platformdirs** (`user_config_path`, `user_log_path`), damit Windows- und Linux-Konventionen eingehalten werden.
- `AppSettings` ist eine unveränderliche Dataclass und prüft ihre Werte selbst.
- Fehlende Datei → Standardwerte. Kaputte Datei → `SettingsFileError`, beim Start geloggt, dann Standardwerte. Unbekannte Felder → Warnung, ignoriert.

## Begründung

- Ein Format (JSON) für alle Dateien des Projekts.
- Python kann TOML nur lesen (`tomllib`), zum Schreiben wäre eine Zusatzbibliothek nötig.
- Der DM soll am Spieltisch nie wegen einer vertippten Einstellung ohne Programm dastehen.

## Folgen

- JSON erlaubt keine Kommentare. Die Felder sind deshalb im README und im Handbuch erklärt.
- Wird `AppSettings` umfangreicher, kann eine Validierungsbibliothek (z. B. pydantic) nötig werden. Dafür gäbe es ein neues ADR.
