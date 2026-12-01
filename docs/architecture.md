# Architektur

## Überblick

MapCaster ist eine Desktop-Anwendung mit **zwei Fenstern auf einem Rechner**:

- **DM-Fenster** (Laptop): Steuerung durch den Spielleiter.
- **Beamer-Fenster** (zweiter Bildschirm, Vollbild): Ausgabe auf den Spieltisch.

Beide Fenster zeigen später denselben Zustand (Karte, Fog of War, Token). Das DM-Fenster sieht alles, das Beamer-Fenster nur das Freigegebene.

## Schichten

```
        ┌──────────────────────────────┐
        │  app.py  (Composition Root)  │  steckt alles zusammen
        └──────────────┬───────────────┘
       ┌───────────────┼────────────────┐
       ▼               ▼                ▼
    ┌──────┐   ┌──────────────┐   ┌─────────────┐
    │  ui  │──▶│ application  │◀──│ persistence │
    └──┬───┘   └──────┬───────┘   └─────────────┘
       │              ▼
       └──────▶  ┌────────┐
                 │ domain │   kennt niemanden
                 └────────┘
```

Pfeil = "importiert". **Abhängigkeiten zeigen nur nach innen**, Richtung `domain`.

| Paket | Aufgabe | Darf importieren | Darf **nicht** |
|---|---|---|---|
| `domain` | Reine Logik: Bildschirmauswahl, Karte, Raster, Fog, Ansicht (Maßstab), Kalibrierung, Token, Wände, Szene | nur Standardbibliothek | Qt, Dateien, andere Schichten |
| `application` | Anwendungsfälle und Einstellungen; verbindet Domäne mit dem Rest | `domain` | Qt, Dateizugriff |
| `persistence` | Dateien lesen/schreiben (JSON), Speicherorte | `application`, `domain`, `platformdirs` | Qt |
| `infrastructure` | Netzwerk und Betriebssystem: GitHub-Releases, geprüfter Download, Windows-Updater | `application`, `domain`, Standardbibliothek | Qt, UI |
| `ui` | Qt-Fenster, Übersetzung Qt ↔ Domäne, Update-Dialoge | `application`, `domain`, `infrastructure`, `PySide6` | Spiellogik |
| `app.py` | Startpunkt: Pfade, Logging, Einstellungen, Fenster | alles | – |
| `builder_setup.py` | Teil des Startpunkts: verbindet den Karten-Baukasten | alles | – |
| `scene_setup.py` | Teil des Startpunkts: Szenen speichern/öffnen, Auto-Speichern, Fortsetzen | alles | – |
| `token_setup.py` | Teil des Startpunkts: Figuren, Monster, Fallen, Rätsel und Vorlagen | alles | – |
| `screen_setup.py` | Teil des Startpunkts: Beamer-Fenster platzieren, Bildschirm wählen, An- und Abstecken | alles | – |
| `table_setup.py` | Teil des Startpunkts: Überblick, Schwarzbild, Geräteprofile (Kalibrierung, Drehung, Helligkeit) | alles | – |
| `sight_setup.py` | Teil des Startpunkts: Nebel um Figuren lichten | alles | – |
| `combat_setup.py` | Teil des Startpunkts: Messen und Flächen für Zauber | alles | – |
| `benchmark.py` | Leistungstest (`--leistungstest`): zeichnet Karte, Licht mit echter Sichtberechnung und Wasser, misst die Zeit pro Bild | alles | – |

**Warum so streng?** Die Domäne ist das Herz (Fog-Logik, Kalibrier-Mathematik). Ohne Qt-Abhängigkeit lässt sie sich schnell und vollständig testen. Die UI bleibt dünn und austauschbar.

## Wichtige Abläufe

### Start

1. `AppPaths.for_current_user()` ermittelt Einstellungs- und Log-Ordner (über `platformdirs`).
2. Logging wird eingerichtet (Konsole + rotierende Datei). `SingleInstance` (UI) sorgt dafür, dass MapCaster nur einmal läuft: Die erste Instanz hält die Sperrdatei `mapcaster.lock`, eine zweite holt über einen lokalen Kanal das vorhandene Fenster nach vorn und beendet sich.
3. `JsonSettingsRepository` lädt `settings.json`. Fehlt die Datei: Standardwerte. Ist sie kaputt: Fehler ins Log, dann Standardwerte.
4. Qt meldet die Bildschirme. `ui/qt_displays.py` übersetzt sie in Domänen-`Display`-Objekte.
5. `plan_beamer_placement` (Anwendung) → `select_beamer_display` (Domäne) entscheidet, wo das Beamer-Fenster hingeht.
6. Beamer-Fenster und DM-Fenster werden angezeigt. Schließen des DM-Fensters beendet die Anwendung.

### Fog of War

Rückgängig: `FogEditor` sichert vor jeder Änderung den Nebel zlib-komprimiert (höchstens 30 Stände). Ein Pinselstrich zählt als ein Schritt: `MapView.brush_started` beim Drücken, gesichert wird beim ersten Punkt, der wirklich etwas ändert. Neue Karte oder geladene Szene leeren den Verlauf.

1. `FogLayer` (Domäne) ist ein Raster aus Zellen über der Karte (0 = aufgedeckt, 255 = verdeckt), gespeichert als `bytearray`. Bei großen Karten fasst eine Zelle mehrere Pixel zusammen, die längere Seite hat höchstens 2048 Zellen. Pinsel deckt jede Zelle, deren Mitte im Kreis liegt.
2. `FogEditor` (Anwendung) hält Nebel, Werkzeug und Pinselgröße und meldet jede Änderung an die Zuhörer.
3. Die Maus im DM-Fenster (`MapView`, interaktiv) rechnet Fensterpunkte mit `view_to_map()` (Domäne) in Kartenpixel um und sendet `brush_point` bzw. `rect_finished`.
4. `app.py` macht aus dem Nebel einmal ein Alpha-Bild (`fog_to_image`) und gibt es beiden Ansichten: Beamer zeichnet es deckend schwarz, DM mit 60 % Deckkraft.

### Raster und echter Maßstab (ADR 0009)

1. `GridSpec` (Domäne): Feldgröße und Versatz in Kartenpixeln, liefert die Linienpositionen.
2. Kalibrierung: Der Beamer zeigt eine Linie bekannter Pixellänge (`CalibrationPattern`), der DM misst sie in cm. `pixels_per_inch()` rechnet das in Beamerpixel pro Zoll um, gespeichert in `settings.json` je Gerät (`display_profiles`, Schlüssel ist `Display.profile_key` aus Gerät und Auflösung).
3. `TableView` (Anwendung) hält Raster, Maßstab an/aus und die Mitte des Beamer-Ausschnitts. Maßstab = Beamerpixel pro Zoll ÷ Kartenpixel pro Feld.
4. `ViewTransform` (Domäne) beschreibt, wie die Karte im Fenster liegt: `fit` (ganze Karte, DM und Beamer ohne Maßstab) oder `centered` (fester Maßstab um einen Kartenpunkt). `MapView` gibt sie dem `QPainter` als Transformation; Karte, Raster und Nebel werden deshalb alle in Kartenpixeln gezeichnet.
5. Der DM sieht den Beamer-Ausschnitt als Rahmen und verschiebt ihn mit der rechten Maustaste (`pan_dragged`).

### Updates (ADR 0008)

1. Nach dem Start (abschaltbar) oder über *Hilfe → Nach Updates suchen* startet `UpdateController.check()` einen Hintergrund-Thread.
2. `find_update()` (Anwendung) holt über `GitHubReleaseFeed` (Infrastruktur) das neueste Release und vergleicht mit `Version` (Domäne).
3. Ist es neuer, fragt das DM-Fenster nach. Bei Ja: `download_verified()` prüft Größe und SHA-256, `prepare_update()` entpackt mit Schutz gegen unsichere Pfade, `launch_detached()` startet das PowerShell-Skript mit versteckter Konsole (`CREATE_NO_WINDOW`, aus einem Windows-Job gelöst) und wartet, bis es seine `update.log` angelegt hat. Erst dann beendet sich MapCaster; läuft das Skript nicht an, bleibt MapCaster offen und meldet den Fehler.
4. Das Skript wartet auf das Ende, tauscht die Dateien mit Rücksicherung und startet MapCaster neu. Nach einem Fehlschlag startet es die alte Fassung mit `--update-failed <Protokoll>`, sie zeigt dann eine Meldung.
5. Ergebnisse aus Threads kommen per Qt-Signal (QueuedConnection) sicher im UI-Thread an.

### Karten-Baukasten

1. `TileMap` (Domäne): Raster aus Feldern mit Untergrund (`Terrain`) und höchstens einem Objekt (`Prop`). Wände werden nicht gespeichert, sie ergeben sich aus "offen grenzt an Fels". Speicherformat JSON (`to_dict`/`from_dict`), eine Zeile = ein Text aus Buchstaben.
2. `MapBuilder` (Anwendung): Werkzeug, Malen/Radieren, Rückgängig pro Strich (höchstens 50 Schritte).
3. `tile_renderer.render_tile_map` (UI): malt Feld für Feld. Jedes Feld hat einen festen Zufall aus Startwert und Position, deshalb ändert Malen nur das betroffene Feld. Derselbe Zeichner erzeugt auch die Beispielkarte (`packaging/make_sample_map.py`).
4. `BuilderWindow` und `BuilderCanvas` (UI) melden Dateiwünsche per Signal. `builder_setup.py` (Composition Root, wie `app.py`) verbindet sie mit `persistence/tile_map_file.py` und der `MapSession`. "Auf den Tisch" rendert mit 100 px pro Feld in den Temp-Ordner und lädt die Karte wie jede andere.

### Figuren, Monster, Fallen, Rätsel (Token)

0. `Token.kind` (`TokenKind`: Figur, Monster, Falle, Rätsel) bestimmt die Form auf der Karte (rund, Achteck, Dreieck, Raute) und ob neue Objekte versteckt starten; `Token.notes` sind Notizen nur für den DM (höchstens 500 Zeichen). `TokenTemplate` (Domäne) ist ein Token ohne Position; `BUILTIN_TEMPLATES` liefert typische Monster, Fallen und Rätsel. `TemplateLibrary` (Anwendung) verwaltet eingebaute und eigene Vorlagen, gespeichert über `persistence/template_file.py` in `vorlagen.json` (Zwischendatei + `os.replace`, typgeprüft, höchstens 200). `token_setup.py` (Composition Root) verbindet Fläche, Ansichten, `TokenBoard` und Vorlagen.

1. `Token` (Domäne): Nummer, Name, Mitte in Kartenpixeln, Größe in Rasterfeldern (½ bis 4), Farbe, versteckt. Radius = Größe x Feldgröße / 2, damit eine mittlere Figur im echten Maßstab 1 Zoll misst. `snap_to_grid()` rastet ungerade Größen in Feldmitten, gerade auf Linienkreuzungen ein.
2. `TokenBoard` (Anwendung): setzt, wählt, verschiebt (bleibt auf der Karte, gezogene Figur kommt nach oben), versteckt, entfernt; höchstens 200 Figuren. Neue Karte räumt ab, Szenen spielen ihre Figuren mit `restore()` zurück.
3. `MapView` (UI): Beamer malt Figuren **unter** den Nebel und lässt versteckte weg; der DM sieht sie **über** dem Nebel, versteckte gestrichelt. Linksklick auf eine Figur zieht sie (Signale `token_pressed`, `token_dragged`, `token_dropped`), sonst wirkt der Nebel-Pinsel wie bisher.
4. `TokenPanel` (UI) meldet Anlegen, Verstecken, Entfernen per Signal; `app.py` verbindet alles. Geändertes Raster zeichnet die Figuren in neuer Größe.

### Wände

1. `Wall` (Domäne): Strecke in Kartenpixeln, optional Tür. `walls_from_tile_map()` leitet die Wände einer Baukasten-Karte ab: Kanten zwischen offenem Feld und Fels, gerade Stücke zu langen Strecken zusammengefasst (Beispielkarte: 34 Strecken statt einiger Hundert Kanten), dazu eine Tür quer durch jedes Türfeld.
2. `WallBoard` (Anwendung): zeichnen (mit Raster an Linienkreuzungen eingerastet), nächste Wand löschen, alle löschen, letzte Änderung zurücknehmen (höchstens 30 Schritte); höchstens 20 000 Wände.
3. `MapView` zeichnet Wände nur im DM-Fenster. Ist ein Wand-Werkzeug aktiv, gehen Mausklicks nur an die Wände, nicht an Nebel oder Figuren. Die Lösch-Toleranz sind 10 Bildschirmpixel, umgerechnet in Kartenpixel.
4. `builder_setup.py` übernimmt die Wände bei "Auf den Tisch" und beim Öffnen der Beispielkarte (aus `beispielkarte.mcmap`).

5. Türen haben einen Zustand (`Wall.open`, `Wall.locked`; offen und verschlossen schließen sich aus). Werkzeug "Schloss" verschließt/öffnet (`toggle_lock_near`). Die Spieler sehen Türen auf dem Beamer (unter dem Nebel): Holzbalken, offen um 90 Grad um die Angel geschwenkt, verschlossen mit Schloss. Damit sie nicht doppelt erscheinen, rendert der Baukasten Karten für den Tisch ohne gemalte Türen (`render_tile_map(doors=False)`), ebenso die Beispielkarte; nebeneinanderliegende Türfelder werden zu einer Tür zusammengefasst. Tür-Zustand: Werkzeug "Tür auf/zu" schaltet die nächste Tür um (`WallBoard.toggle_door_near`). Szenen speichern offen und verschlossen als sechsten und siebten Wert, bei Geheimtüren einen achten; ältere Szenen mit weniger Werten laden weiter (fehlende Werte = nein). `draw_door` zeichnet Türen, rastet sie in die Wand ein und schneidet die Lücke (`cut_out`). Geheimtüren (`Wall.secret`) gibt `app.py` gar nicht erst an das Beamer-Fenster weiter; Öffnen macht sie zu normalen Türen.
6. `domain/visibility.py`: `visibility_polygon()` berechnet, was ein Punkt bis zu einem Radius sieht. Strahlen zu allen Wandenden in Reichweite und knapp daneben, dazu 64 Strahlen für den Kreisrand; offene Türen werden übersprungen. `polygon_contains()` prüft Punkte. Damit lichtet `sight_setup.py` den Nebel um Figuren (`seen_areas`, `FogLayer.reveal_polygon`); Grundlage auch für Licht.

Wände sind heute nur Daten; Sicht und Licht bauen darauf auf. Gezeichnet werden die Effekte vorerst mit QPainter (ADR 0011, gemessen mit `MapCaster.exe --leistungstest`, Code in `benchmark.py`).

### Szenen

1. `Scene` (Domäne): Kartenpfad und -größe, Raster, Raster sichtbar, echter Maßstab, Ausschnitt-Mitte, Nebel als `FogSnapshot`, Figuren, Wände (kompakt als `[x0, y0, x1, y1, Tür]`). Die Kalibrierung gehört zum Beamer, nicht zur Szene, und bleibt in den Einstellungen.
2. `SceneKeeper` (Anwendung): `capture()` holt den Stand aus `MapSession`, `FogEditor` und `TableView`; `apply()` lädt die Karte und spielt Raster, Ausschnitt und Nebel zurück. Hat die Karte inzwischen eine andere Größe, passt der Nebel nicht mehr: Raster und Ausschnitt kommen zurück, der Nebel bleibt zu.
3. `persistence/scene_file.py`: `.mcscene` ist JSON mit `format` und `version` (für spätere Erweiterungen um Token, Wände, Licht). Der Nebel steht zlib-komprimiert als Base64 drin; beim Lesen wird höchstens die erwartete Länge entpackt (Schutz vor manipulierten Dateien). Der Kartenpfad steht relativ zur Szene und absolut; relativ gewinnt, damit sich ein Ordner samt Karte verschieben lässt. Geschrieben wird über eine Zwischendatei und `os.replace`, ein Absturz beim Schreiben zerstört die alte Datei nicht.
4. `scene_setup.py`: Jede Änderung an Karte, Nebel oder Tischansicht startet einen 2-Sekunden-Timer; danach wird `zuletzt.mcscene` im Einstellungsordner geschrieben (gemessen: rund 20 ms bei 2000 x 1500 Nebelzellen). Beim Schließen wird sofort gesichert. Beim Start fragt MapCaster, ob die gesicherte Sitzung weitergehen soll. Karten aus dem Baukasten ("Auf den Tisch") liegen im Temp-Ordner und werden überschrieben, deshalb kopiert das Speichern sie neben die Szene.

### Karte laden

1. *Datei → Karte öffnen* im DM-Fenster öffnet `QFileDialog` und meldet den Pfad per Signal `map_file_chosen`.
2. `app.py` ruft `MapSession.load_map()` (Anwendung). Die prüft Existenz und Dateityp und liest die Bildgröße über die Schnittstelle `ImageSizeReader`. Die Qt-Umsetzung `QtImageSizeReader` liegt in der UI-Schicht.
3. Die Session meldet die neue `BattleMap` (Domäne) an alle Zuhörer. `app.py` lädt das Bild einmal als `QPixmap` und gibt es beiden Fenstern.
4. Scheitert ein Schritt (`MapLoadError`), bleibt die alte Karte, und das DM-Fenster zeigt eine Meldung.
5. `MapView` zeichnet das Bild mit `fit_into()` (Domäne) seitenverhältnistreu und mittig.

### Themes

1. `application/themes.py`: Themes als reine Daten (Kennung, Name, Farben `#rrggbb`), kein Qt.
2. `application/settings_service.py`: hält die aktuellen Einstellungen. `change_theme()` prüft das Theme und speichert sofort. Gespeichert wird über die Schnittstelle `SettingsStore`, die Anwendungsschicht kennt die JSON-Datei nicht.
3. `ui/theming.py`: einmalig Grundstil `Fusion`, dann pro Theme ein Stylesheet. Laut Qt-Doku soll `setPalette` nicht zusammen mit Stylesheets benutzt werden, deshalb nur Stylesheets.
4. `ui/dm_window.py`: *Ansicht → Theme* meldet die Wahl per Signal `theme_selected`. `app.py` ruft Service und `apply_theme` auf.
5. Das Beamer-Fenster hat ein eigenes Stylesheet und bleibt immer schwarz (getestet für jedes Theme anhand echter Pixel).

### Auswahl des Beamer-Bildschirms (`domain/display.py`)

1. Bildschirm aus `beamer_display_name` in den Einstellungen (Menü *Beamer → Bildschirm*), falls vorhanden.
2. Sonst der erste Bildschirm, der nicht der Hauptbildschirm ist → Vollbild.
3. Nur ein Bildschirm → Fenstermodus, damit das DM-Fenster nicht verdeckt wird.

### Vollbild auf einem bestimmten Bildschirm (`ui/beamer_window.py`)

Laut Qt-Dokumentation zu `QWidget.setScreen` wandert ein Fenster in einem virtuellen Desktop mit mehreren Bildschirmen **nicht** von selbst auf den neuen Bildschirm. Deshalb: `setScreen(screen)`, dann `move(screen.geometry().topLeft())`, dann `showFullScreen()`.

Die Qt-Doku weist außerdem darauf hin, dass Vollbild unter X11 vom Fenstermanager abhängt. **Noch nicht an echter Hardware geprüft:** Verhalten mit zwei echten Bildschirmen unter Windows, X11 und Wayland.

## Werkzeuge

| Zweck | Werkzeug |
|---|---|
| GUI | PySide6 (Qt for Python), Paket `PySide6-Essentials` |
| Pakete + Python-Versionen | uv, Build-Backend `uv_build` |
| Speicherorte | platformdirs |
| Logging | Standardmodul `logging` |
| Tests | pytest, pytest-qt, pytest-cov |
| Formatierung + Linting | Ruff |
| Typprüfung | mypy (strict) |
| CI | GitHub Actions |
| Windows-Programm | PyInstaller (`packaging/build-windows.ps1`) |
| Icon | Quelle `packaging/icon/mapcaster.svg`, daraus `.ico` (exe) und `src/mapcaster/ui/assets/mapcaster.png` (Fenster) |

Die Schichtenregeln und das `print()`-Verbot prüft `tests/test_architecture.py` automatisch.

Die Begründungen stehen in den Entscheidungsprotokollen unter [docs/adr/](adr/).
