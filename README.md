# MapCaster

Desktop-Tool für D&D-Spielleiter: projiziert die Battlemap per Beamer von oben auf den Spieltisch – mit Fog of War, Token und 1-Zoll-Raster. Auch für einen Fernseher im Tisch. Läuft standalone auf Windows und Linux.

> **Stand:** Version `0.14.0`. Karten öffnen, eigene Karten im Baukasten bauen, Beispielkarte, Fog of War, Raster mit echten 1-Zoll-Feldern, Figuren, Monster, Fallen und Rätsel mit Vorlagen, Wände und Türen, Szenen mit Auto-Speichern, Themes, Windows-Programm mit automatischen Updates. Licht/Sicht und Animationen kommen als Nächstes (siehe [Fahrplan](#fahrplan)).

## Was MapCaster macht

- **DM-Fenster** auf dem Laptop: Hier steuert der Spielleiter alles.
- **Beamer-Fenster** im Vollbild auf dem zweiten Bildschirm (dem Beamer): Die Spieler sehen nur, was freigegeben ist.
- Alles läuft auf **einem Rechner**, ohne Server und ohne Cloud. Internet braucht es nur für die Update-Suche.
- **Figuren, Monster, Fallen, Rätsel**: aus Vorlagen oder frei setzen, eigene Vorlagen speichern, Notizen nur für den DM, ziehen, einrasten, vor den Spielern verstecken.
- **Wände und Türen**: für Bildkarten nachzeichnen, Baukasten-Karten bringen sie mit. Türen offen, zu oder verschlossen; die Spieler sehen sie auf dem Tisch.
- **Szenen**: Karte, Nebel, Figuren, Wände, Raster und Ausschnitt werden automatisch gesichert; beim nächsten Start geht es dort weiter. Eigene Szenen über *Datei → Szene speichern/öffnen*.
- **Updates**: MapCaster meldet neue Versionen und spielt sie auf Wunsch selbst ein (*Hilfe → Nach Updates suchen*). Ohne Internet: `MapCaster.exe --install-update <ZIP>` (siehe Handbuch).
- **Leistungstest**: `MapCaster.exe --leistungstest` misst, ob der Rechner Licht und Animationen schafft (siehe Handbuch).

## Windows-Programm (ohne Python)

1. Unter [**Releases**](https://github.com/Sawashiroxx/MapCaster/releases/latest) die Datei `MapCaster-<Version>-windows.zip` herunterladen.
2. ZIP entpacken und im Ordner `MapCaster.exe` starten. Der Ordner `_internal` muss daneben liegen bleiben.

Zwischenstände ohne Release: Unter **Actions** im letzten grünen **CI**-Lauf das Artefakt `MapCaster-windows` (14 Tage aufbewahrt).

Selbst bauen (Windows, mit uv): `pwsh packaging/build-windows.ps1` → `dist/MapCaster/MapCaster.exe`.

Hinweis: Das Programm ist nicht signiert. Windows kann beim ersten Start warnen ("Der Computer wurde durch Windows geschützt" → "Weitere Informationen" → "Trotzdem ausführen").

## Voraussetzungen (Entwicklung)

| Was | Version | Wofür |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.14 oder 3.15 | Laufzeit |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | 0.13.x | Installiert Python-Pakete exakt nach `uv.lock` |
| Git | beliebig aktuell | Versionsverwaltung |

uv kann Python auch selbst installieren: `uv python install 3.14`.

## Installation (Entwicklung)

```bash
git clone https://github.com/Sawashiroxx/MapCaster.git
cd MapCaster
uv sync
```

`uv sync` legt die virtuelle Umgebung `.venv` an und installiert genau die Versionen aus `uv.lock`.

## Starten

```bash
uv run mapcaster
```

Alternativ: `uv run python -m mapcaster`.

- **Zwei Bildschirme** (Laptop + Beamer): Das Beamer-Fenster geht automatisch im Vollbild auf den Bildschirm, der *nicht* der Hauptbildschirm ist.
- **Ein Bildschirm**: Das Beamer-Fenster öffnet sich als normales Fenster, damit du das DM-Fenster weiter bedienen kannst.
- **Karte öffnen**: *Datei → Karte öffnen …* oder `Strg+O` (PNG, JPG, WEBP). Die Karte erscheint im DM-Fenster und auf dem Beamer, eingepasst ohne Verzerrung.
- **Beenden**: DM-Fenster schließen oder `Strg+Q`. Das Beamer-Fenster geht dann mit zu.
- **Beispielkarte**: *Datei → Beispielkarte öffnen* lädt "Die versunkene Gruft" (25 × 18 Felder zu 100 px) zum Ausprobieren.
- **Karten-Baukasten**: *Datei → Karten-Baukasten* (Strg+B): eigene Dungeons Feld für Feld malen (Boden, Wasser, Gras, Türen, Säulen, Fackeln …), Wände entstehen automatisch. Speichern als `.mcmap`, Export als PNG, "Auf den Tisch" öffnet die Karte sofort.
- **Fog of War**: Neue Karten sind komplett verdeckt. Fläche *Nebel* in der Seitenleiste: `1` Pinsel auf, `2` Pinsel zu, `3` Rechteck auf, `4` Rechteck zu, `[` / `]` Pinselgröße. Auf dem Beamer ist Verdecktes schwarz, im DM-Fenster nur abgedunkelt.
- **Raster und echter Maßstab**: Fläche *Raster*: `G` Raster an/aus, Feldgröße und Versatz der Karte einstellen. Einmal *Beamer kalibrieren* (Linie mit dem Lineal messen), dann `M` *Echter Maßstab*: 1 Feld = 1 Zoll auf dem Tisch. Rechte Maustaste im DM-Fenster verschiebt den Ausschnitt.
- **Theme wechseln**: *Ansicht → Theme*. Die Wahl wird sofort gespeichert. Das Beamer-Bild bleibt immer schwarz.

## Einstellungen

MapCaster liest beim Start `settings.json`. Fehlt die Datei, gelten die Standardwerte.

| Betriebssystem | Einstellungsdatei | Logdatei |
|---|---|---|
| Linux | `~/.config/MapCaster/settings.json` | `~/.local/state/MapCaster/log/mapcaster.log` |
| Windows | `%LOCALAPPDATA%\MapCaster\settings.json` | `%LOCALAPPDATA%\MapCaster\Logs\mapcaster.log` |

Die Pfade ermittelt die Bibliothek [platformdirs](https://platformdirs.readthedocs.io/). Der genaue Pfad steht beim Start immer im Log.

Beispiel:

```json
{
  "log_level": "INFO",
  "beamer_display_name": "HDMI-1",
  "theme": "drachenhort"
}
```

| Feld | Standard | Bedeutung |
|---|---|---|
| `log_level` | `"INFO"` | `DEBUG`, `INFO`, `WARNING`, `ERROR` oder `CRITICAL` |
| `beamer_display_name` | `null` | Name des Beamer-Bildschirms. `null` = automatisch wählen. Einfacher über *Beamer → Bildschirm*. |
| `check_for_updates` | `true` | Beim Start nach einer neuen Version suchen. Auch über *Hilfe → Beim Start nach Updates suchen*. |
| `beamer_pixels_per_inch` | `null` | Ergebnis der Kalibrierung (Beamerpixel pro Zoll auf dem Tisch). `null` = noch nicht kalibriert. Einfacher über *Beamer kalibrieren*. |
| `display_profiles` | `{}` | Kalibrierung, Drehung und Helligkeit je Gerät. Trägt MapCaster selbst ein. |
| `auto_reveal` | `false` | Nebel um Figuren lichten. Einfacher über *Nebel → Sicht der Figuren*. |
| `show_combat` | `false` | Kampf-Werkzeuge einblenden. Einfacher über *Ansicht → Kampf-Werkzeuge*. |
| `theme` | `"drachenhort"` | Farbthema: `drachenhort` (dunkel, D&D), `drachenblut` (schwarz-rot, Goth), `mitternacht` (dunkel), `pergament` (hell). Einfacher über *Ansicht → Theme*. |

Ist die Datei kaputt, startet MapCaster trotzdem mit Standardwerten, schreibt den Fehler ins Log und sichert die Datei als `settings.json.kaputt`, damit das nächste Speichern nichts überschreibt.

## Entwicklung

| Befehl | Was er macht |
|---|---|
| `uv run pytest` | alle Tests |
| `uv run pytest --cov` | Tests + Testabdeckung der Logikschicht (Minimum 80 %) |
| `uv run ruff format .` | Code formatieren |
| `uv run ruff check .` | Linting |
| `uv run mypy` | statische Typprüfung (strikt) |

Alles davon läuft auch in der CI (GitHub Actions) bei jedem Push und Pull Request, auf Linux und Windows mit Python 3.14 und 3.15. Danach baut die CI das Windows-Programm. Wie gearbeitet wird (Branches, Commits, Definition of Done), steht in [CONTRIBUTING.md](CONTRIBUTING.md).

## Projektstruktur

```
src/mapcaster/
├── domain/        reine Logik, kein Qt, keine Dateien
├── application/   Anwendungsfälle + Einstellungen
├── persistence/   Dateizugriff (JSON, Speicherorte)
├── infrastructure/ Netzwerk und Windows: Update-Abruf und -Installation
├── ui/            Qt-Fenster, Karte, Themes, Icon (PySide6)
├── app.py         Startpunkt: steckt die Schichten zusammen
└── logging_setup.py
tests/             gleiche Ordnerstruktur wie src/mapcaster
docs/              Architektur, Entscheidungen (ADR), Handbuch
packaging/         Windows-Build (build-windows.ps1), Programm-Icon, Beispielkarte
.github/           CI-Pipeline und Ruleset-Vorlage
```

Details: [docs/architecture.md](docs/architecture.md).

## Fahrplan

| Version | Inhalt |
|---|---|
| 0.1.0 | Grundgerüst, Windows-Programm, Themes, Karte öffnen ✅ |
| 0.2.0 | Automatische Updates ✅ |
| 0.3.0 | Fog of War ✅ |
| 0.4.0 | Raster + 1-Zoll-Kalibrierung ✅ |
| 0.5.0 | Seitenleiste, Karten-Baukasten, Beispielkarte ✅ |
| 0.6.0 | Szenen speichern/laden, Auto-Speichern, Figuren (Token), Update ohne Internet ✅ |
| 0.7.0 | Wände ✅ |
| 0.8.0 | Nebel rückgängig, Türen auf/zu, Sichtberechnung, Leistungstest ✅ |
| 0.9.0 | Monster, Fallen, Rätsel mit Vorlagen; Türen für Spieler sichtbar, verschlossene Türen ✅ |
| 0.9.1, 0.9.2 | Fehlerbehebungen, MapCaster läuft nur einmal ✅ |
| 0.10.0 | Beamer-Bildschirm wählen, an- und abstecken, Zoom im DM-Fenster ✅ |
| 0.11.0, 0.11.1 | Türen auf Bildkarten zeichnen, Geheimtüren, Figuren nachträglich ändern ✅ |
| 0.12.0 | Überblick, Schwarzbild, Bild drehen und dimmen, Werte je Gerät ✅ |
| 0.13.0 | Nebel lichtet sich um Figuren (zuschaltbar) ✅ |
| 0.14.0 | Kampf-Werkzeuge (Messen, Flächen), Zustände an Figuren ✅ |
| … | Licht und Sicht, Animationen |
| … | Kalibriermodus Beamer (4-Ecken-Entzerrung, Profile) |
| später | Kamera erkennt Figuren auf dem Tisch |

**Nicht in Version 1:** Projection Mapping auf 3D-Gelände, Würfel, Charakterbögen, Online-Spiel, Sound.

## Windows-Warnung beim ersten Start

MapCaster ist nicht signiert. Beim ersten Start einer heruntergeladenen Version fragt Windows (SmartScreen) deshalb nach: *Weitere Informationen → Trotzdem ausführen*. Vermeiden lässt sich das, wenn du vor dem Entpacken in den Eigenschaften der ZIP **"Zulassen"** anhakst. Updates, die MapCaster selbst lädt, betrifft das normalerweise nicht. Warum es keine Signatur gibt: [ADR 0010](docs/adr/0010-signatur-ueber-microsoft-store.md).

## Lizenz

[PolyForm Noncommercial 1.0.0](LICENSE): kostenlos für private und andere nicht-kommerzielle Zwecke, auch zum Ändern und Weitergeben. **Verkaufen oder in einem bezahlten Produkt oder Dienst nutzen ist nur mit Erlaubnis von Joshua Blum erlaubt.**

Mitgelieferte Bibliotheken behalten ihre eigenen Lizenzen, z. B. Qt/PySide6 unter LGPL-3.0.
