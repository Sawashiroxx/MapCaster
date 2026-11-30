# MapCaster – Benutzerhandbuch

> Stand: Version 0.3.0. Dieses Handbuch wächst mit jeder neuen Funktion.

## Wofür ist MapCaster?

Du stellst einen Beamer so auf, dass er von oben auf euren Spieltisch leuchtet. MapCaster zeigt dort die Battlemap. Du als Spielleiter steuerst alles am Laptop, die Spieler sehen auf dem Tisch nur das, was du freigibst.

## Installieren (Windows)

1. Den Ordner `MapCaster` irgendwohin kopieren, z. B. auf den Desktop.
2. Darin `MapCaster.exe` doppelklicken. Python brauchst du nicht.
3. Warnt Windows beim ersten Start: "Weitere Informationen" → "Trotzdem ausführen".

## Aufbau am Tisch

1. Beamer an den Laptop anschließen (z. B. per HDMI).
2. In den Bildschirmeinstellungen deines Computers **"Erweitern"** wählen, nicht "Duplizieren" (unter Windows: `Windows-Taste + P`). Der Beamer muss ein eigener, zweiter Bildschirm sein.
3. MapCaster starten.

## Was du nach dem Start siehst

- **Auf dem Laptop:** das Fenster "MapCaster" mit dem Hinweis "Noch keine Karte geladen."
- **Auf dem Tisch:** eine schwarze Fläche. Schwarz bedeutet beim Beamer "kein Licht", der Tisch bleibt also dunkel.

Ist kein Beamer angeschlossen, öffnet sich die schwarze Fläche als kleineres Fenster auf dem Laptop. So kannst du zu Hause vorbereiten.

## Beenden

Schließ das MapCaster-Fenster auf dem Laptop oder drück **Strg+Q**. Die schwarze Fläche auf dem Tisch geht dann auch zu.

## Karte öffnen

1. Im MapCaster-Fenster **Datei → Karte öffnen …** (oder `Strg+O`).
2. Ein Kartenbild auswählen: PNG, JPG oder WEBP.
3. Die Karte erscheint auf dem Laptop und auf dem Tisch. Sie wird so groß wie möglich angezeigt, ohne verzogen zu werden. Der Rest des Tisches bleibt dunkel.

Lässt sich eine Datei nicht öffnen, zeigt MapCaster eine Meldung. Die bisherige Karte bleibt dann stehen.

## Fog of War (Nebel)

Eine neu geöffnete Karte ist für die Spieler **komplett verdeckt**, der Tisch bleibt dunkel. Du siehst die Karte am Laptop leicht abgedunkelt und weißt so immer, was die Spieler noch nicht sehen.

Oben im MapCaster-Fenster ist die Leiste **Nebel**:

| Werkzeug | Taste | So geht's |
|---|---|---|
| Pinsel auf | `1` | Mit gedrückter linker Maustaste über die Karte fahren |
| Pinsel zu | `2` | Genauso, legt den Nebel wieder drüber |
| Rechteck auf | `3` | Ein Rechteck aufziehen, beim Loslassen wird es aufgedeckt |
| Rechteck zu | `4` | Genauso, verdeckt das Rechteck |

- **Pinselgröße**: mit dem Regler oder den Tasten `[` (kleiner) und `]` (größer). Der gestrichelte Kreis unter der Maus zeigt, wie groß der Pinsel gerade ist.
- **Alles auf / Alles zu**: Fragt vorher nach, damit du die Karte nicht aus Versehen verrätst.
- Öffnest du eine neue Karte, ist sie wieder komplett verdeckt.

## Aussehen ändern (Theme)

Im MapCaster-Fenster oben auf **Ansicht → Theme** und eins auswählen:

- **Drachenhort**: dunkel mit Gold und Rot, der Standard
- **Drachenblut**: tiefschwarz mit Blutrot, düster
- **Mitternacht**: dunkel mit Türkis
- **Pergament**: hell, wie altes Papier

Die Wahl gilt sofort und bleibt beim nächsten Start erhalten. Das Bild auf dem Tisch bleibt immer schwarz, egal welches Theme.

## Updates

MapCaster schaut beim Start nach, ob es eine neue Version gibt. Wenn ja, fragt es dich:

- **Ja**: Das Update wird geladen und geprüft, MapCaster schließt sich kurz und startet in der neuen Version wieder. Eigene Dateien im MapCaster-Ordner bleiben liegen.
- **Nein**: Du arbeitest normal weiter und wirst beim nächsten Start wieder gefragt.

Selbst nachsehen: **Hilfe → Nach Updates suchen**. Abschalten: **Hilfe → Beim Start nach Updates suchen** (Haken weg).

Ohne Internet passiert einfach nichts. MapCaster funktioniert trotzdem.

Tipp: Lege den MapCaster-Ordner z. B. auf den Desktop oder in *Dokumente*. In *C:\Programme* darf MapCaster sich nicht selbst aktualisieren.

## Wenn das Bild auf dem falschen Bildschirm landet

MapCaster nimmt automatisch den Bildschirm, der nicht dein Hauptbildschirm ist. Hast du mehrere Monitore, kannst du den Beamer fest einstellen:

1. MapCaster einmal starten und wieder beenden.
2. Die Logdatei öffnen. Darin steht eine Zeile wie `Gefundene Bildschirme: 'eDP-1', 'HDMI-1'` mit den Namen aller Bildschirme. Wo die Logdatei liegt, steht im README unter "Einstellungen".
3. Im selben Ordner wie die Einstellungen die Datei `settings.json` anlegen oder öffnen und eintragen:

   ```json
   {
     "beamer_display_name": "HDMI-1"
   }
   ```

4. MapCaster neu starten.

Ist der eingetragene Beamer gerade nicht angeschlossen, nimmt MapCaster wieder automatisch einen Bildschirm.

## Kommt später

Karte laden, Fog of War, Raster in echten 1-Zoll-Feldern, Beamer-Kalibrierung über die vier Ecken, Figuren und das Speichern ganzer Begegnungen.
