# ADR 0008: Automatische Updates über GitHub Releases

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

MapCaster ist ein Standalone-Programm ohne eigenen Server. Neue Versionen sollen trotzdem ohne Handarbeit beim Nutzer ankommen.

## Entscheidung

- Quelle ist das **neueste GitHub Release** des öffentlichen Repos, abgefragt über die GitHub-REST-API ohne Anmeldung (`/repos/Sawashiroxx/MapCaster/releases/latest`).
- MapCaster prüft beim Start im Hintergrund (abschaltbar: *Hilfe → Beim Start nach Updates suchen*, Feld `check_for_updates` in `settings.json`) und auf Wunsch über *Hilfe → Nach Updates suchen*.
- Nur mit Zustimmung des Nutzers wird geladen. Danach werden **Größe und SHA-256** gegen die Angaben von GitHub (`digest` des Release-Assets) geprüft. Ohne Prüfsumme gibt es kein Update.
- Downloads werden nur von `https://github.com/Sawashiroxx/MapCaster/releases/download/` angenommen. ZIP-Einträge, die aus dem Zielordner hinausführen, werden abgelehnt.
- Unter Windows startet ein PowerShell-Skript. Es wartet auf das Ende von MapCaster, tauscht nur die mitgelieferten Dateien (`MapCaster.exe`, `_internal`, `LICENSE.txt`), holt bei einem Fehler den alten Stand zurück und startet MapCaster neu. Eigene Dateien im Programmordner bleiben.
- Läuft MapCaster nicht als .exe (Entwicklung), wird nur die Release-Seite geöffnet. Entwicklungsversionen wie `0.2.0.dev0` prüfen gar nicht.
- Netzwerk und Installation liegen in der neuen Schicht `infrastructure`, Dialoge im `UpdateController` (UI).

## Begründung

- Kein eigener Server, keine Kosten. Die Releases baut die CI ohnehin (`release.yml`).
- Die Prüfsumme verhindert, dass eine abgebrochene oder manipulierte Datei installiert wird.
- Ein laufendes Windows-Programm kann seine eigene .exe nicht überschreiben, deshalb das getrennte Skript.

## Folgen

- Ohne Internet passiert nichts, MapCaster läuft normal weiter (Fehler nur im Log, bei manueller Suche als Meldung).
- Die GitHub-API erlaubt ohne Anmeldung eine begrenzte Zahl Anfragen pro Stunde. Eine Prüfung pro Start ist weit darunter.
- Liegt MapCaster in einem schreibgeschützten Ordner (z. B. `C:\Program Files`), scheitert der Austausch. Dann bleibt die alte Version, und das Skript schreibt den Fehler in `update.log` im Temp-Ordner.
- Wer von 0.1.0 kommt, hat noch keinen Updater und muss 0.2.0 einmal von Hand holen.
