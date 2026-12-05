# MapCaster

Desktop-Tool für Spielleiter: zeigt die Battlemap auf dem Spieltisch, per Beamer von oben oder auf einem Fernseher im Tisch. Mit Fog of War, echtem 1-Zoll-Maßstab für Miniaturen, Figuren, Türen und Kampf-Werkzeugen. Gebaut für D&D, für andere Pen-&-Paper-Systeme genauso brauchbar. Läuft standalone auf Windows und Linux.

> **Stand:** Version `0.23.0`. Was fertig ist und was kommt, steht im [Fahrplan](#fahrplan), die Bedienung im [Handbuch](docs/handbuch.md).

## Was MapCaster macht

- **Zwei Fenster, ein Rechner:** Am Laptop steuert der Spielleiter, auf dem Tisch sehen die Spieler nur, was freigegeben ist. Ohne Server und ohne Cloud, Internet braucht es nur für die Update-Suche.
- **Tisch:** Beamer oder Fernseher, im laufenden Spiel ansteckbar. Echter Maßstab, Überblick, Schwarzbild, drehen, dimmen, schräges Bild entzerren. Kalibrierung und Ansicht merkt sich MapCaster je Gerät.
- **Weltkarten:** im Welt-Baukasten aus Waben malen (Gelände, Orte, Straßen, Flüsse, Namen), Reiseweg in Tagen, Orte öffnen ihre Szene. Den Spielern im Nebel zeigen, wo sie sind.
- **Handouts:** Briefe, Porträts oder gefundene Karten groß auf den Tisch.
- **Karten:** PNG, JPG und WEBP öffnen, Universal-VTT-Karten (Dungeondraft & Co.) samt Wänden und Türen, oder im Karten-Baukasten selbst bauen.
- **Nebel:** mit Pinsel und Rechteck, mit Rückgängig. Auf Wunsch lichtet er sich um die Figuren, Wände halten die Sicht auf.
- **Figuren, Monster, Fallen, Rätsel:** aus Vorlagen oder frei, mit Zuständen, Trefferpunkten und Notizen nur für den Spielleiter. Suchen mit Wurf und passive Wahrnehmung zeigen dir, welche Falle entdeckt werden kann.
- **Licht:** Karte abdunkeln, Fackeln und Figuren leuchten, Wände werfen Schatten.
- **Wände und Türen:** Bildkarten nachzeichnen, Baukasten-Karten bringen sie mit. Türen offen, zu, verschlossen oder geheim.
- **Kampf-Werkzeuge** (zuschaltbar): Entfernungen messen, Flächen für Zauber. Metrisch oder imperial.
- **Szenen:** automatisch gesichert, beim nächsten Start geht es dort weiter.
- **Updates:** meldet neue Versionen und spielt sie auf Wunsch selbst ein, auch ohne Internet aus einer ZIP.

## Windows-Programm (ohne Python)

1. Unter [**Releases**](https://github.com/Sawashiroxx/MapCaster/releases/latest) die Datei `MapCaster-<Version>-windows.zip` herunterladen.
2. ZIP entpacken und im Ordner `MapCaster.exe` starten. Der Ordner `_internal` muss daneben liegen bleiben.

Zwischenstände ohne Release: Unter **Actions** im letzten grünen **CI**-Lauf das Artefakt `MapCaster-windows` (14 Tage aufbewahrt).

Selbst bauen (Windows, mit uv): `pwsh packaging/build-windows.ps1` → `dist/MapCaster/MapCaster.exe`.

Hinweis: Das Programm ist nicht signiert. Windows kann beim ersten Start warnen ("Der Computer wurde durch Windows geschützt" → "Weitere Informationen" → "Trotzdem ausführen").

## Linux: Arch und CachyOS

Unter [**Releases**](https://github.com/Sawashiroxx/MapCaster/releases/latest) die Datei `mapcaster-<Version>-1-x86_64.pkg.tar.zst` herunterladen, dann:

```bash
sudo pacman -U mapcaster-*-x86_64.pkg.tar.zst
```

Danach steht MapCaster im Startmenü, im Terminal heißt es `mapcaster`. Neue Versionen installierst du genauso darüber. Entfernen: `sudo pacman -R mapcaster`.

Andere Distributionen: `MapCaster-<Version>-linux-x86_64.tar.gz` entpacken und `MapCaster` starten. Gebaut auf Ubuntu, probeweise gestartet nur unter Arch.

Macht das Vollbild unter Wayland Ärger: `QT_QPA_PLATFORM=xcb mapcaster`.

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

- **Zwei Bildschirme**: Das Fenster für den Tisch geht automatisch im Vollbild auf den Bildschirm, der *nicht* der Hauptbildschirm ist.
- **Ein Bildschirm**: Es öffnet sich als normales Fenster, damit du das DM-Fenster weiter bedienen kannst.
- **Zum Ausprobieren**: *Datei → Beispielkarte öffnen* lädt "Die versunkene Gruft" (25 × 18 Felder zu 100 px).

Die ganze Bedienung samt Tastenübersicht steht im [Handbuch](docs/handbuch.md).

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
| `beamer_pixels_per_inch` | `null` | Kalibrierung aus der Zeit vor den Geräteprofilen. Das erste Gerät im Vollbild übernimmt sie, danach steht hier `null`. |
| `display_profiles` | `{}` | Kalibrierung, Drehung, Helligkeit und Ecken je Gerät. Trägt MapCaster selbst ein. |
| `auto_reveal` | `false` | Nebel um Figuren lichten. Einfacher über *Nebel → Sicht der Figuren*. |
| `show_combat` | `false` | Kampf-Werkzeuge einblenden. Einfacher über *Ansicht → Kampf-Werkzeuge*. |
| `units` | `"metrisch"` | Maßeinheiten: `metrisch` oder `imperial`. Einfacher über *Ansicht → Maßeinheiten*. |
| `recent_scenes` | `[]` | Zuletzt benutzte Szenen, höchstens acht. Trägt MapCaster selbst ein. |
| `theme` | `"drachenhort"` | Farbthema: `drachenhort` (dunkel, D&D), `drachenblut` (schwarz-rot, Goth), `mitternacht` (dunkel), `pergament` (hell). Einfacher über *Ansicht → Theme*. |

Ist die Datei kaputt, startet MapCaster trotzdem mit Standardwerten, schreibt den Fehler ins Log und sichert die Datei als `settings.json.kaputt`, damit das nächste Speichern nichts überschreibt. Im selben Ordner liegen die letzte Sitzung (`zuletzt.mcscene`), die zuletzt abgelehnte (`abgelehnt.mcscene`) und die eigenen Vorlagen (`vorlagen.json`).

## Entwicklung

| Befehl | Was er macht |
|---|---|
| `uv run pytest` | alle Tests |
| `uv run pytest --cov` | Tests + Testabdeckung der Logikschicht (Minimum 80 %) |
| `uv run ruff format .` | Code formatieren |
| `uv run ruff check .` | Linting |
| `uv run mypy` | statische Typprüfung (strikt) |

Alles davon läuft auch in der CI (GitHub Actions) bei jedem Pull Request und bei jedem Push auf `main`, auf Linux und Windows mit Python 3.14 und 3.15. Danach baut die CI das Windows-Programm und spielt mit der echten `.exe` ein Update ein. Wie gearbeitet wird (Branches, Commits, Definition of Done), steht in [CONTRIBUTING.md](CONTRIBUTING.md).

## Projektstruktur

```
src/mapcaster/
├── domain/        reine Logik, kein Qt, keine Dateien
├── application/   Anwendungsfälle + Einstellungen
├── persistence/   Dateizugriff (JSON, Speicherorte)
├── infrastructure/ Netzwerk und Windows: Update-Abruf und -Installation
├── ui/            Qt-Fenster, Karte, Themes, Icon (PySide6)
├── app.py         Startpunkt: steckt die Schichten zusammen
├── *_setup.py     Teile des Startpunkts, je Bereich einer (Tisch, Figuren, Kampf, Szenen …)
├── benchmark.py   Leistungstest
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
| 0.15.0 | Maßeinheiten metrisch/imperial, Doku überarbeitet ✅ |
| 0.16.0 | Dunkelheit, Licht und Schatten (stehend) ✅ |
| 0.17.0 | 4-Ecken-Entzerrung für schräg stehende Beamer ✅ |
| 0.18.0 | Rückgängig für alles, zuletzt benutzte Szenen ✅ |
| 0.19.0 | Baukasten: Rechteck, Füllen, Größe ändern, automatisch sichern ✅ |
| 0.19.1 | Stabilitätsrunde: Spoiler durch Licht behoben, Baukasten schneller ✅ |
| 0.19.2 | Kein Datenverlust beim Kartenwechsel, Tisch bleibt wach ✅ |
| 0.19.3 | Leere Menüs erklären sich, Hinweis zum Licht ✅ |
| 0.19.4 | Linux-Programm, Paket für Arch und CachyOS vorbereitet ✅ |
| 0.20.0 | Hinweise statt Stille, Symbole und Flächen für Fallen, Initiative-Leiste, Trefferpunkte ✅ |
| 0.21.0 | Fallen entdecken (Suchen, passive Wahrnehmung), Universal-VTT-Karten, Rand am Tisch, große Bugprüfung ✅ |
| 0.22.0 | Welt-Baukasten (Waben, Orte, Straßen, Flüsse), Reiseweg in Tagen, Initiative und „Bemerkt“ in der Szene ✅ |
| 0.23.0 | Orte öffnen ihre Szene, Rundenzähler, lange Fallen, Handout, Welt-Sicherung ✅ |
| 0.23.x | Fehlerbehebungen nach dem Test am Tisch |
| **1.0.0** | Ein ganzer Spielabend am echten Tisch lief ohne Fehler |
| 1.1.0 | Animationen (Flackern, Wasser) |
| 1.2.0 | Kamera erkennt, auf welchem Feld eine Miniatur steht |

**Nicht in Version 1:** Projection Mapping auf 3D-Gelände, Würfel, Charakterbögen, Online-Spiel, Sound.

## Windows-Warnung beim ersten Start

MapCaster ist nicht signiert. Beim ersten Start einer heruntergeladenen Version fragt Windows (SmartScreen) deshalb nach: *Weitere Informationen → Trotzdem ausführen*. Vermeiden lässt sich das, wenn du vor dem Entpacken in den Eigenschaften der ZIP **"Zulassen"** anhakst. Updates, die MapCaster selbst lädt, betrifft das normalerweise nicht. Warum es keine Signatur gibt: [ADR 0010](docs/adr/0010-signatur-ueber-microsoft-store.md).

## Lizenz

[PolyForm Noncommercial 1.0.0](LICENSE): kostenlos für private und andere nicht-kommerzielle Zwecke, auch zum Ändern und Weitergeben. **Verkaufen oder in einem bezahlten Produkt oder Dienst nutzen ist nur mit Erlaubnis von Joshua Blum erlaubt.**

Mitgelieferte Bibliotheken behalten ihre eigenen Lizenzen, z. B. Qt/PySide6 unter LGPL-3.0.
