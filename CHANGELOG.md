# Changelog

Alle wichtigen Änderungen an MapCaster stehen hier.
Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen nach [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

## [0.23.1] - 2026-12-06

### Geändert

- `Strg+S` speichert in die offene Szene, ohne jedes Mal nach dem Namen zu fragen; der Name steht im Fenstertitel. Neu: *Datei → Szene speichern unter …* (`Strg+Umschalt+S`). Nach einer neuen Karte oder einem wiederhergestellten Stand fragt `Strg+S` wieder.
- Menü *Datei* aufgeräumt: *Letzte Sitzung fortsetzen*, *Abgelehnte Sitzung öffnen* und *Frühere Stände* stehen unter *Datei → Wiederherstellen*.
- Das Menü *Beamer* heißt *Tisch* (gilt auch für den Fernseher im Tisch) und enthält jetzt auch *Tisch kalibrieren …*.
- Menü *Ansicht*: Zoom und Kampf-Werkzeuge oben, Theme und Maßeinheiten unten.
- Seitenleiste: Die Fläche *Reise* steht auf der Weltkarte gleich unter *Tisch*.
- Einheitliche Knöpfe: *Letzte löschen* / *Alle löschen* (Kampf), *Pinsel aus* (Nebel, Taste `5`), *Aufnehmen …* / *Entfernen* (Initiative), *Wand zurück* (Wände).
- Karten- und Welt-Baukasten: `Strg+S` speichert in die geöffnete Datei und fragt nur beim ersten Mal; neu *Speichern unter …* (`Strg+Umschalt+S`). Der Dateiname steht im Fenstertitel. Die Beispielkarte wird nie überschrieben.
- Baukästen: Die Fläche *Datei* (mit *Auf den Tisch*) steht oben, die Größe in einer eigenen Fläche unten. *Rückgängig* hat einen Knopf.

### Behoben

- Rückfragen zeigten englische Knöpfe („Yes“/„No“, „Cancel“) und die Menüs „Ctrl“ statt „Strg“. Jetzt ist alles deutsch.
- Update unter Windows: Startete das Update-Skript auf einem ausgelasteten Rechner langsamer als 15 Sekunden, brach das Update mit „Update-Skript ist nicht angelaufen“ ab. MapCaster wartet jetzt bis zu 45 Sekunden.
- Weltkarte in der Weltkarte: Wer in einem Ort, der selbst eine Weltkarte ist, noch einen Ort öffnete, überschrieb ohne Rückfrage den Rückweg zur vorigen Weltkarte; deren Nebel und Reiseweg waren weg. MapCaster fragt jetzt nach und legt den alten Rückweg unter *Frühere Stände*.

## [0.23.0] - 2026-12-05

### Hinzugefügt

- Orte auf der Weltkarte öffnen ihre Szene: im Welt-Baukasten mit Modus *Szene* verknüpfen, am Tisch mit *Ort öffnen* hineingehen und mit *Zurück zur Weltkarte* zurück (Nebel und Reiseweg bleiben).
- Welt-Baukasten sichert automatisch und bietet nach einem Absturz das Weiterbauen an.
- Rundenzähler in der Initiative: *Effekt …* hängt „Gift, 3 Runden“ an eine Figur; zählt mit den Runden herunter und meldet, wenn er abläuft. Mit der Szene gespeichert.
- Fallen mit eigener Länge (z. B. 2 × 4 Felder für einen Gang).
- Handout zeigen (Fläche *Tisch*): ein Bild groß am Tisch, gedreht und mit Rand wie die Karte.

### Behoben

- Ein Reiseweg am rechten Kartenrand konnte über die Karte hinauslaufen; danach ließen sich Szene und Autosave nicht mehr öffnen. Ein kaputter Zusatz (Kampf, Reise, Meldungen) kostet jetzt nur sich selbst, nicht die ganze Szene.
- Die Beschriftung des Reisewegs konnte am Tisch neben dem Nebel verraten, dass dort ein Weg endet.
- Der Nebel-Pinsel schaltete „Weg einzeichnen“ nicht ab; „Reise löschen“ fragt jetzt nach.
- Nach dem Neuladen meldete die passive Wahrnehmung eine neue Falle manchmal nicht (geerbte Nummer).
- Flüsse kippten beim Verlängern ihre Bögen; lange Namen wurden in der Vorschau angeschnitten.
- Nach der Weltkarte blieb das Raster auch bei der nächsten Karte aus. Große Weltkarten zeigen beim Vorbereiten die Sanduhr.
- Ein Handout am Tisch folgte nicht, wenn danach Drehung, Rand, Helligkeit oder Entzerrung geändert wurden.
- Lange Fallen wurden beim Suchen vom fernen Ende aus nicht gefunden (gemessen wurde nur zur Mitte).
- „Zurück“ in der Initiative brachte abgelaufene Effekte nicht wieder; eine Figur, die kurz aus der Initiative war, verlor ihre Effekte.
- Ort verlassen: MapCaster fragt jetzt, ob Nebel und Figuren in die Szene des Ortes sollen; vorher war der Fortschritt beim nächsten Besuch weg. Nach einem Absturz mitten im Ort gibt es den Weg zurück zur Weltkarte weiter.
- Eine gespeicherte Weltkarte konnte nach dem nächsten Ortsbesuch auf ein anderes Kartenbild zeigen.
- Verknüpfte Orte werden relativ gespeichert: Der Kampagnenordner darf umziehen (auch auf einen anderen Rechner).

## [0.22.0] - 2026-12-05

### Hinzugefügt

- Reiseweg auf der Weltkarte (Fläche *Reise*): Waben anklicken, durch die die Gruppe zieht; MapCaster zeigt Waben und Reisetage („10 Waben, 2,5 Tage“), Tempo einstellbar. Am Tisch liegt der Weg unter dem Nebel. Wird mit der Szene gespeichert.
- Welt-Baukasten: Straßen und Flüsse über die Waben ziehen. Flüsse schlängeln sich, Straßen sind gestrichelt; beide laufen als weiche Kurven.
- Welt-Baukasten (*Datei → Welt-Baukasten …*, `Strg+Umschalt+B`): Weltkarten aus Waben malen, mit Gelände (Meer, Ebene, Wald, Hügel, Berge, Sumpf, Wüste, Schnee), Orten (Stadt, Dorf, Burg, Turm, Tempel, Ruine, Höhle, Hafen) und Namen. Küsten zeichnen sich selbst. Speichern als `.mcworld`, als Bild oder *Auf den Tisch*: im Nebel und ohne Raster, aufgedeckt wird von dir.
- Die Initiative wird mit der Szene gespeichert, auch automatisch: Nach einem Absturz oder Neustart geht der Kampf mit Runde und dem, der dran ist, weiter.
- Die passive Wahrnehmung merkt sich mit der Szene, welche Fallen sie schon gemeldet hat. Ignorierte Fallen melden sich nach dem Neustart nicht wieder.

### Behoben

- Mit eingeblendeten Kampf-Werkzeugen war die linke Leiste zu schmal: Alle Flächen wurden rechts abgeschnitten. Die Leiste passt sich jetzt der breitesten Fläche an.

## [0.21.0] - 2026-12-05

### Hinzugefügt

- Rand am Tisch (*Beamer → Rand …*): je Seite in cm ein schwarzer Rand, z. B. unter dem Tischrahmen oder wo der Beamer über die Kante strahlt. Beim Einstellen zeigt ein Rahmen auf dem Tisch die Kante. Das Bild wird nur beschnitten, die Kalibrierung bleibt gültig. Je Gerät gespeichert.

- Universal-VTT-Karten (`.dd2vtt`, `.uvtt`, `.df2vtt` aus Dungeondraft, DungeonFog & Co.) öffnen sich über *Karte öffnen* samt Raster, Wänden, Türen und Lichtern. Nichts mehr nachzeichnen.
- Fallen und Rätsel haben einen SG zum Entdecken, Figuren eine passive Wahrnehmung (unter *Ändern*, `F2`; die Vorlagen bringen Werte mit).
- Suchen (`I`): Wurf eintragen, MapCaster zeigt, welche versteckten Fallen und Rätsel die Figur im Radius findet. Wände und geschlossene Türen halten die Suche auf. Aufgedeckt wird nur, was du abhakst.
- Passive Wahrnehmung: Kommt eine Figur einer passenden Falle nahe, erscheint am Laptop ein Hinweis mit *Aufdecken* oder *Ignorieren*. Am Tisch passiert nichts von selbst.

### Behoben

- Spoiler: Bei um 90° oder 270° gedrehtem Tischbild und Windows-Skalierung (z. B. 125 % oder 150 %) schien am Kartenrand ein feiner Streifen der Karte durch den Nebel. Das gedrehte Bild entsteht jetzt pixelgenau.
- Datenverlust: Wer unter *Datei → Frühere Stände* den ältesten Eintrag öffnete, verlor ihn. Er wurde beim Öffnen als „zu alt“ weggeräumt, samt Kartenkopie.
- `Entf` in der Initiative-Liste löschte die ausgewählte Figur von der Karte. Jetzt nimmt es nur den Eintrag aus der Reihenfolge.
- Nach dem Klick in eine Auswahlliste (Art, Vorlage, Größe, Farbe) lösten Buchstaben falsche Tastenkürzel aus, etwa `B` das Schwarzbild. Die Listen nehmen jetzt keine Tasten mehr an. Das TP-Feld gibt die Tasten nach Enter wieder frei.
- `Alt`+`B` öffnete nie das Menü *Beamer* (jetzt `Alt`+`E`), ähnlich bei *Beenden* und *Verkleinern*.
- `A` und `K` öffneten die Kampf-Werkzeuge auch ohne Karte.
- Nach dem Laden einer Szene meldete die passive Wahrnehmung Fallen hinter Wänden. Geht eine Tür auf, prüft sie jetzt neu.
- Universal-VTT: Dateien mit BOM, Türen ohne Grenzen und Wände unter Türen machen keine Probleme mehr.
- Bei Nacht nannte die Initiative-Leiste am Tisch auch Monster, die im Dunkeln stehen. Ab 90 % Dunkelheit stehen dort nur noch die, die im Licht sind.
- Ein totes Monster (0 TP) bekam beim Umbenennen unter *Ändern* (`F2`) wieder volle TP. Jetzt bleibt 0 eine 0, und das Feld zeigt "0" statt eines Strichs.
- Weiterer Schaden machte aus einem toten Helden einen bewusstlosen. Wer schon am Boden liegt, behält den Zustand, den du gesetzt hast.
- Tests liefen auf Laptops mit Windows-Skalierung (z. B. 125 %) teils rot, obwohl alles stimmte.

## [0.20.0] - 2026-12-04

### Hinzugefügt

- Fallen und Rätsel zeigen ein Bild statt nur "!" und "?": Grube, Pfeile, Netz, Feuer, Steine, Hebel, Gesicht, Schloss, Zahnrad. Die eingebauten Vorlagen bringen es mit, ändern lässt es sich unter *Ändern* (`F2`). Versteckt bleiben sie für die Spieler unsichtbar.
- Fallen zeigen ihre Felder als schraffierte Fläche (Größe 1 × 1 bis 4 × 4), das Warnzeichen steht in der Mitte. Nach dem Aufdecken sehen die Spieler genau, wo es gefährlich ist. Gegriffen wird die Falle am Warnzeichen; auf der Fläche malt der Pinsel weiter, und Figuren darin bleiben greifbar.
- Trefferpunkte: Monster-Vorlagen bringen TP mit (D&D-5e-Werte), `P` zieht Schaden ab oder heilt (mit Minus). Bei 0 TP ist ein Monster tot, eine Figur bewusstlos. Am Laptop zeigt ein Balken den Stand; am Tisch ist nichts davon zu sehen.
- Initiative: Fläche *Initiative* bei den Kampf-Werkzeugen, `N` für den Nächsten. Am Tisch eine Leiste mit Runde und Reihenfolge und ein Ring um den, der dran ist. Versteckte Monster erscheinen am Tisch nicht.

### Behoben

- `M` ohne Kalibrierung tat einfach nichts. Jetzt fragt MapCaster, ob du gleich kalibrieren willst.
- Fläche *Tisch* sagt, dass Überblick (`U`) und Verschieben mit der rechten Maustaste erst im echten Maßstab wirken.
- `A` (Messen) und `K` (Kreis) blenden die Kampf-Werkzeuge selbst ein, statt bei ausgeblendeter Fläche nichts zu tun.
- Die Rätsel-Vorlage *Geheimtür* heißt jetzt *Geheimer Mechanismus*: Sie wurde mit dem Wand-Werkzeug *Geheimtür* (`S`) verwechselt.
- Listen (z. B. die Initiative) waren im dunklen Aussehen hellgrau auf Weiß.

## [0.19.4] - 2026-12-01

### Hinzugefügt

- Linux-Programm und Paket für Arch Linux und CachyOS (`pacman -U`), samt Eintrag im Startmenü.
- Auch unter Linux bleibt der Bildschirm an, solange MapCaster läuft (KDE Plasma, GNOME).

## [0.19.3] - 2026-12-01

### Hinzugefügt

- Nebel-Werkzeug *Nur Figuren* (`5`): schaltet Pinsel und Rechteck ab, bis du wieder eins wählst.

### Behoben

- Leere Menüs *Zuletzt benutzte Szenen* und *Frühere Stände* waren nur grau. Jetzt steht drin, wie sie sich füllen.
- Eine beim Start abgelehnte Sitzung steht auch unter *Frühere Stände*.
- Sicht der Figuren: Der ganze Weg beim Ziehen wird aufgedeckt, nicht nur das Ziel. Führt der Weg durch eine Wand oder geschlossene Tür, zählt nur das Ziel.
- Ist die Sicht an, aber keine Figur hat eine Sichtweite, sagt die Fläche *Nebel* das.
- Trägt eine Figur Licht, aber es ist taghell, sagt die Fläche *Tisch*, dass Licht erst bei Dunkelheit zu sehen ist.

## [0.19.2] - 2026-12-01

### Behoben

- Datenverlust: Wer eine andere Karte oder Szene öffnete, ohne vorher zu speichern, verlor den bisherigen Stand. Jetzt legt MapCaster ihn beiseite; *Datei → Frühere Stände* holt ihn zurück (die letzten acht).
- Windows schaltet Tisch und Laptop nicht mehr ab, solange MapCaster läuft.
- Nach einem Stromausfall kann eine Sicherung nicht mehr leer sein.
- Klappt das automatische Sichern nicht (z. B. Platte voll), sagt MapCaster das. Vorher stand es nur im Protokoll.
- Eine unlesbare Sicherung wird aufgehoben statt überschrieben.

## [0.19.1] - 2026-12-01

### Behoben

- Versteckte Monster, Fallen und Rätsel leuchten nicht mehr und decken keinen Nebel auf. Vorher verriet der Lichtschein ihren Platz. Versteckte Figuren (Fackel, Gruppe) wirken weiter.
- Waren Einstellungen oder eigene Vorlagen nicht lesbar, sagt MapCaster das jetzt beim Start. Vorher stand es nur im Protokoll.

### Geändert

- Baukasten: Malen auf großen Karten ist viel schneller (100 x 100 Felder: rund 20 statt 800 ms je Feld).

## [0.19.0] - 2026-12-01

### Hinzugefügt

- Baukasten: Rechtecke aufziehen (`R`) und Flächen füllen (`F`), mit der rechten Maustaste radierend. Füllen macht an Türen halt.
- Baukasten: Größe der Karte ändern, ohne neu anzufangen; Felder kommen rechts und unten, links und oben oder ringsum dazu.
- Baukasten sichert automatisch. Nach einem Absturz bietet er die Karte wieder an; Verworfenes bleibt einmal als `baukasten-verworfen.mcmap` liegen.

## [0.18.0] - 2026-12-01

### Hinzugefügt

- Rückgängig auch für Figuren: setzen, ziehen, ändern, verstecken, Zustände, Notizen, entfernen (30 Schritte).
- *Datei → Zuletzt benutzte Szenen*: die letzten acht.

### Geändert

- Strg+Z nimmt immer die letzte Aktion zurück, egal ob Nebel, Figur, Wand, Tür oder Fläche. Vorher hing es vom gewählten Werkzeug ab.

## [0.17.0] - 2026-12-01

### Hinzugefügt

- 4-Ecken-Entzerrung für schräg stehende Beamer: *Beamer → Ecken anpassen*. Auf dem Tisch erscheint ein Gitter, die Ecken schiebst du mit den Pfeiltasten. Jedes Gerät merkt sich seine Ecken. Danach muss neu kalibriert werden.

## [0.16.0] - 2026-12-01

### Hinzugefügt

- Dunkelheit und Licht: Regler "Dunkelheit" in der Fläche "Tisch" (anfangs aus). Figuren mit Licht leuchten, Wände und geschlossene Türen werfen Schatten. Wird mit der Szene gesichert.
- Leuchtweite für Figuren und Vorlagen. Vorlagen "Fackel", "Laterne" und "Kerze": Die Spieler sehen nur den Lichtschein.

### Geändert

- Kampf-Flächen liegen auf dem Tisch über den Figuren, damit sie auch bei Dunkelheit zu sehen sind.

## [0.15.0] - 2026-12-01

### Hinzugefügt

- Maßeinheiten umschalten unter *Ansicht → Maßeinheiten*: metrisch (m, cm) oder imperial (Fuß, Zoll). Gilt für Messen, Kampf-Flächen, Sichtweite und Kalibrieren.

### Geändert

- Entfernungen stehen nur noch in der gewählten Einheit da, vorher in Fuß und Metern zugleich.
- Handbuch neu gegliedert, mit Schnellstart, Tastenübersicht und Hilfe bei Problemen. README und Architektur auf den aktuellen Stand gebracht, ADR 0012 ergänzt.

## [0.14.0] - 2026-12-01

### Hinzugefügt

- Kampf-Werkzeuge, zuschaltbar unter *Ansicht → Kampf-Werkzeuge*: Entfernung messen (A) und Flächen für Zauber als Kreis (K), Kegel, Linie oder Würfel. Größe in Feldern, Fuß und Metern. Auf dem Tisch liegen sie unter dem Nebel.
- Zustände an Figuren (C): liegend, vergiftet, betäubt, gepackt, verängstigt, konzentriert, bewusstlos, tot. Auf dem Tisch als Abzeichen zu sehen und mit der Szene gesichert.

## [0.13.0] - 2026-12-01

### Hinzugefügt

- "Sicht der Figuren" (F, anfangs aus): Figuren mit Sichtweite lichten den Nebel um sich. Wände und geschlossene Türen halten die Sicht auf. Aufgedeckt wird beim Loslassen, nicht beim Ziehen; Strg+Z nimmt es zurück.
- Sichtweite für Figuren und Vorlagen. Vorlage "Gruppe": auf dem Tisch unsichtbar, für echte Miniaturen.

### Behoben

- Die Sichtberechnung ließ vereinzelt Strahlen durch Raumecken entwischen.

## [0.12.0] - 2026-12-01

### Hinzugefügt

- Fläche "Tisch": **Überblick** (U) zeigt die ganze Karte, der Nebel bleibt und ein Rahmen zeigt, wo die Gruppe ist. **Schwarz** (B) schaltet den Tisch sofort dunkel. Dazu ein Regler für die Helligkeit.
- Bild drehen (90, 180, 270 Grad) unter *Beamer → Bild drehen*, z. B. für einen Fernseher im Tisch.
- Jedes Gerät (Beamer, Fernseher) merkt sich Kalibrierung, Drehung und Helligkeit selbst.

### Geändert

- Die bisherige Kalibrierung übernimmt das erste Gerät im Vollbild. Weitere Geräte müssen einmal kalibriert werden, auch nach einer anderen Auflösung oder Skalierung.
- Wird das Gerät kurz abgesteckt, bleibt der echte Maßstab danach eingeschaltet.

## [0.11.1] - 2026-12-01

### Behoben

- Spoiler: Figuren und offene Türen am Kartenrand ragten über den Nebel hinaus und waren auf dem Tisch zu sehen. An manchen Fenstergrößen schimmerte am Rand eine Linie der verdeckten Karte durch.
- Kam das Loslassen der Maustaste nicht an (z. B. Dialog dazwischen), klebte die Figur an der Maus oder der Pinsel tat nichts mehr.
- Zwei Türen übereinander: Beim Öffnen blieb eine zu. Eine neue Tür ersetzt jetzt die alte.
- Zoomen per Tastatur mitten im Pinselstrich malte eine Linie.
- Beschädigte Szenen, Karten, Vorlagen und Einstellungen mit unmöglichen Werten führen zu einer Meldung statt zu einem unbehandelten Fehler.
- Ließ sich die letzte Sitzung nicht öffnen (z. B. Karte fehlt), ging sie beim Öffnen einer anderen Karte verloren. Sie bleibt jetzt als abgelehnte Sitzung erhalten.
- Unerwartete Fehler landen jetzt im Log. Vorher verschwanden sie in der EXE spurlos.

## [0.11.0] - 2026-12-01

### Hinzugefügt

- Türen auf Bildkarten: Werkzeug "Tür ziehen" (D). Die Tür rastet in die Wand darunter ein und schneidet die passende Lücke.
- Geheimtüren: Werkzeug "Geheimtür" (S). Die Spieler sehen die Tür erst, wenn du sie öffnest; im DM-Fenster ist sie lila gestrichelt.
- Figuren, Monster, Fallen und Rätsel nachträglich ändern: "Ändern …" (F2) für Name, Größe und Farbe.

### Geändert

- Szenen mit Geheimtüren lassen sich nur ab 0.11.0 öffnen. Szenen ohne bleiben für ältere Versionen lesbar.

## [0.10.0] - 2026-12-01

### Hinzugefügt

- Menü *Beamer*: Bildschirm wählen (wird gespeichert) und das Beamer-Fenster wieder zeigen (F9), z. B. nach Alt+F4.
- Beamer an- oder abstecken geht im laufenden Spiel: Das Beamer-Fenster zieht automatisch um. Vorher half nur ein Neustart.
- Zoom im DM-Fenster: Mausrad, Strg++ und Strg+-, Strg+0 für die ganze Karte. Verschieben mit der mittleren Maustaste oder Strg + rechter Maustaste. Auf dem Beamer ändert sich dabei nichts.

## [0.9.2] - 2026-12-01

### Hinzugefügt

- MapCaster läuft nur noch einmal. Ein zweiter Start holt das offene Fenster nach vorn. Vorher konnten sich zwei Fenster das Auto-Speichern überschreiben und Updates blockieren.
- Scheitert ein Update, sagt MapCaster das nach dem Neustart und nennt das Protokoll.

### Geändert

- `--install-update` bricht ab (Exit-Code 3), solange MapCaster läuft.
- Einstellungen und Baukasten-Karten werden erst in eine Zwischendatei geschrieben. Ein Absturz beim Speichern lässt die alte Datei heil.

## [0.9.1] - 2026-12-01

### Behoben

- Szenen aus einer fortgesetzten Sitzung verwiesen auf die Kartenkopie der automatischen Sicherung und zeigten später eine andere Karte. Die Karte wird jetzt neben die Szene kopiert.
- Eine unlesbare `vorlagen.json` wurde beim nächsten Speichern überschrieben. Sie wird jetzt als `vorlagen.json.kaputt` gesichert.
- Strg+Z beim Wand-Werkzeug nahm immer die letzte Wand weg, auch nach "Wand löschen" oder "Tür auf/zu". Jetzt wird die letzte Änderung zurückgenommen.
- Ein Klick auf eine Figur verschob sie unter den Mauszeiger; am Rand rasteten Figuren halb außerhalb der Karte ein.
- Der Nebelpinsel ließ bei schnellen Bewegungen Lücken. Wirkungslose Schritte belegten Strg+Z, und ein Klick mit dem Rechteck deckte ein Loch auf.
- Baukasten- und Beispielkarte übernahmen das Raster der vorherigen Karte statt 100 px pro Feld.
- Der Beamer-Ausschnitt ließ sich ganz von der Karte schieben.
- Nach einem Verbindungsabbruch reagierte die Update-Suche bis zum Neustart nicht mehr.
- Das Update-Skript tauschte Dateien aus, obwohl MapCaster noch lief (offene Rückfrage im Baukasten).
- Arbeitsordner früherer Updates blieben im Temp-Ordner liegen. Sie werden nach einem Tag gelöscht.
- Kein Start, wenn `settings.json` nicht als UTF-8 gespeichert war; unbehandelter Fehler bei einer `.mcmap` ohne Objektliste.
- Zu lange Notizen gingen nach der Fehlermeldung verloren.
- Eine beim Start abgelehnte Sitzung wurde überschrieben. Sie lässt sich jetzt über *Datei → Abgelehnte Sitzung öffnen* laden.

## [0.9.0] - 2026-12-01

### Hinzugefügt

- Monster, Fallen und Rätsel: Fläche "Figuren & Objekte" mit Art (Figur, Monster, Falle, Rätsel), eigener Form auf der Karte (rund, Achteck, Dreieck mit "!", Raute mit "?") und Notizen nur für den DM. Fallen und Rätsel starten versteckt.
- Vorlagen: eingebaute Monster (Ratte bis Riese), Fallen (Fallgrube, Giftpfeile, Netz, Feuerrune, einstürzende Decke) und Rätsel (Hebel, Statue, verschlossene Tür, Geheimtür). Eigene Vorlagen speichern und löschen (`vorlagen.json`).
- Türen für die Spieler: Auf dem Beamer sind Türen zu sehen (zu, offen aufgeschwenkt, verschlossen mit Schloss), im Nebel nicht.
- Verschlossene Türen: Werkzeug "Schloss" (L) in der Fläche "Wände".

### Geändert

- Offene Türen im DM-Fenster deutlicher: grün mit aufgeschwenktem Türblatt und Bogen; geschlossene kräftig orange.
- Nebeneinanderliegende Türfelder aus dem Baukasten ergeben eine Tür (vorher je Feld eine halbe).
- Beispielkarte und "Auf den Tisch" ohne gemalte Türen, damit eine offene Tür nicht doppelt erscheint; der PNG-Export enthält sie weiter.
- Notizfelder folgen dem Theme.

### Behoben

- Mehrere neu gesetzte Objekte lagen exakt übereinander (alle in der Bildmitte); jetzt bekommt jedes das nächste freie Feld daneben.

## [0.8.0] - 2026-12-01

### Hinzugefügt

- Leistungstest: `MapCaster.exe --leistungstest` misst Karte, Licht mit Schatten und Wasser-Animation in den Auflösungen der angeschlossenen Bildschirme sowie in Full-HD und 4K und speichert das Ergebnis als `leistungstest.txt` im Log-Ordner.
- Nebel rückgängig: Strg+Z bzw. *Bearbeiten → Rückgängig* nimmt den letzten Pinselstrich, das letzte Rechteck oder "Alles auf/zu" zurück (bis zu 30 Schritte). Bei gewähltem Wand-Werkzeug trifft Strg+Z die letzte Wand.
- Türen öffnen und schließen: Werkzeug "Tür auf/zu" (T) in der Fläche "Wände". Offene Türen sind gepunktet und werden in Szenen gespeichert.

### Intern

- Sichtberechnung (Sichtpolygon aus Wänden, offene Türen lassen durch) als Grundlage für Licht und automatisch aufdeckenden Nebel. Noch nicht sichtbar.
- Messskript `packaging/benchmark_render.py` durch den eingebauten Leistungstest ersetzt.

## [0.7.0] - 2026-12-01

### Hinzugefügt

- Wände: Fläche "Wände" mit Wand ziehen (W), Wand löschen (E), Letzte zurück (Strg+Z), Alle löschen und Ein-/Ausblenden. Mit Raster rasten die Enden an Linienkreuzungen ein. Nur der DM sieht Wände (Türen orange).
- Beispielkarte und Baukasten-Karten ("Auf den Tisch") bringen ihre Wände und Türen automatisch mit.
- Szenen speichern die Wände mit.

## [0.6.0] - 2026-12-01

### Hinzugefügt

- Figuren (Token): Fläche "Figuren" mit Name, Größe (½ bis 4 Felder) und Farbe. Ziehen mit der Maus, Einrasten im Raster, Verstecken vor den Spielern (H), Entfernen (Entf). Auf dem Beamer liegen Figuren unter dem Nebel; im Feld steht das Kürzel ("G3").
- Szenen: *Datei → Szene speichern …* (Strg+S) und *Szene öffnen …* (Strg+Umschalt+O) sichern Karte, Nebel, Figuren, Raster und Ausschnitt als `.mcscene`. Karten aus dem Baukasten werden neben die Szene kopiert.
- Auto-Speichern: Der Stand wird kurz nach jeder Änderung und beim Beenden gesichert. Beim Start fragt MapCaster, ob es mit der letzten Sitzung weitergehen soll; auch über *Datei → Letzte Sitzung fortsetzen*.
- Update ohne Internet: `MapCaster.exe --install-update <ZIP>` spielt eine heruntergeladene Release-ZIP ein und startet MapCaster neu.

### Geändert

- Seitenleiste scrollt, wenn nicht alle Flächen auf den Bildschirm passen. Textfelder, Auswahllisten und Scrollleisten folgen dem Theme.

### Intern

- CI: Die gebaute `MapCaster.exe` spielt ein Update auf sich selbst ein. Das prüft den echten Weg (Skript starten, beenden, austauschen, neu starten) bei jedem Build.

## [0.5.3] - 2026-12-01

### Behoben

- Automatisches Update: MapCaster lud das Update, schloss sich, und dann passierte nichts. Das Update-Skript lief nie an (keine `update.log`), weil es ohne Konsole gestartet wurde. Jetzt startet es mit versteckter Konsole, und MapCaster schließt sich erst, wenn das Skript wirklich läuft. Läuft es nicht an, bleibt MapCaster offen und zeigt eine Fehlermeldung.

> Wer 0.5.2 oder älter hat, muss 0.5.3 **einmal von Hand** herunterladen und entpacken. Ab 0.5.3 laufen Updates wieder von selbst.

## [0.5.2] - 2026-12-01

### Entfernt

- Store-Paket (MSIX) und die Erkennung der Store-Version. Für das Store-Konto verlangt Microsoft einen Ausweis, der Weg wird nicht verfolgt (ADR 0010, verworfen). MapCaster bleibt unsigniert; die README erklärt die Windows-Warnung beim ersten Start.

## [0.5.1] - 2026-12-01

### Behoben

- Automatisches Update: War beim Austausch eine Datei kurz gesperrt (z. B. durch den Virenscanner), brach das Update halb ab. Dann fehlte `MapCaster.exe` (lag als `MapCaster.exe.alt` daneben) und MapCaster startete nicht neu. Jetzt versucht das Update gesperrte Dateien mehrmals, nimmt bei einem Fehler jeden Schritt zurück und startet die vorhandene Fassung neu.

## [0.5.0] - 2026-12-01

### Hinzugefügt

- Karten-Baukasten (*Datei → Karten-Baukasten*, Strg+B): eigene Karten Feld für Feld malen. Untergrund Stein, Holz, Gras, Wasser, Fels; Objekte Tür, Säule, Truhe, Fackel, Treppe, Geröll. Wände automatisch, Fackellicht, Rückgängig pro Strich. Speichern als `.mcmap`, Export als PNG, "Auf den Tisch" öffnet die Karte sofort.
- Beispielkarte "Die versunkene Gruft" zum Ausprobieren: *Datei → Beispielkarte öffnen*, im Baukasten auch zum Weiterbauen. Mit dem Baukasten-Zeichner erzeugt (`packaging/make_sample_map.py`), frei von fremden Rechten.
- Store-Paket (MSIX) für den Microsoft Store, an jedem Release als `MapCaster-<Version>-store-upload.msix`. Anleitung in `docs/store.md`.
- Die Store-Version erkennt sich selbst und überlässt Updates dem Store.

### Geändert

- DM-Fenster mit Seitenleiste: Nebel und Raster liegen links auf abgerundeten Flächen statt in zwei Leisten oben. Die Karte bekommt mehr Platz.
- Fläche Raster zeigt, ob der Beamer kalibriert ist und mit welchem Wert.

### Behoben

- Steht in `settings.json` eine ganze Zahl als Kalibrierung (z. B. `100`), stürzte die neue Anzeige ab. Vor dem Release gefunden.

## [0.4.1] - 2026-11-30

### Behoben

- Handyfotos mit EXIF-Drehung: Nebel und Raster lagen verzerrt über dem Bild, weil die Größe ungedreht gelesen wurde.
- Große Karten (über ca. 8000 × 8000 Pixel) ließen sich nicht öffnen ("Unable to read image data"). Jetzt bis etwa 16000 × 16000 Pixel, darüber eine verständliche Meldung.
- Raster bremste das Zeichnen großer Karten stark aus (halbdurchsichtige Linien). Ein Pinselstrich auf einer 9000-px-Karte dauert jetzt rund 18 ms statt rund 60 ms.
- Eine kaputte `settings.json` wurde beim nächsten Speichern mit Standardwerten überschrieben. Jetzt wird sie vorher als `settings.json.kaputt` gesichert.

## [0.4.0] - 2026-11-30

### Hinzugefügt

- Raster über der Karte (Werkzeugleiste "Raster", Taste `G`): Feldgröße und Versatz in Kartenpixeln einstellbar, sichtbar im DM-Fenster und auf dem Beamer (unter dem Nebel).
- Beamer kalibrieren: Der Beamer zeigt eine Messlinie, der DM gibt die gemessene Länge in cm ein. Wird gespeichert.
- Echter Maßstab (Taste `M`): 1 Rasterfeld = 1 Zoll auf dem Tisch. Der Beamer zeigt einen Ausschnitt, im DM-Fenster als blauer Rahmen zu sehen und mit der rechten Maustaste verschiebbar.
- Eingabefelder passen sich dem Theme an.

### Behoben

- Handbuch und README nannten Fog of War noch als "kommt später".

## [0.3.0] - 2026-11-30

### Hinzugefügt

- Fog of War: Jede neue Karte ist zuerst komplett verdeckt. Der DM deckt mit Pinsel oder Rechteck auf und zu (Werkzeugleiste "Nebel", Tasten `1` bis `4`). Pinselgröße per Regler oder `[` / `]`, mit Vorschau unter der Maus.
- Auf dem Beamer ist Verdecktes schwarz, im DM-Fenster nur abgedunkelt, damit der DM die ganze Karte sieht.
- "Alles auf" und "Alles zu", jeweils mit Sicherheitsabfrage.
- Werkzeugleisten, Schalter und Regler passen sich dem gewählten Theme an.

### Behoben

- Update-Suche: Kein Absturz des Hintergrund-Threads mehr, wenn MapCaster während der Suche geschlossen wird.

## [0.2.0] - 2026-11-30

### Hinzugefügt

- Automatische Updates: Beim Start (abschaltbar) und über *Hilfe → Nach Updates suchen* fragt MapCaster bei GitHub nach einer neuen Version. Nach Zustimmung wird sie geladen, per SHA-256 geprüft, eingespielt und MapCaster neu gestartet. Eigene Dateien im Programmordner bleiben erhalten.
- Menü *Hilfe* mit Update-Suche, Schalter für die Update-Suche beim Start und *Über MapCaster*.
- Neue Einstellung `check_for_updates` in `settings.json`.

### Geändert

- Releases entstehen automatisch, sobald eine neue Version auf `main` landet.

## [0.1.0] - 2026-11-30

Erste Version zum Ausprobieren: Karte öffnen und auf den Beamer bringen. Fog of War, Raster, Kalibrierung und Token folgen.

### Geändert

- Lizenz: PolyForm Noncommercial 1.0.0 statt MIT. Private Nutzung frei, kommerzielle Nutzung nur mit Erlaubnis (ADR 0007).

### Hinzugefügt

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
- Ohne Konsole (die .exe) wird nur in die Logdatei geloggt.
- Windows-Programm: `packaging/build-windows.ps1` baut `MapCaster.exe` mit PyInstaller. Die CI baut es nach grünen Tests, startet es zur Probe und stellt es als Artefakt `MapCaster-windows` bereit.
- Programm-Icon (Beamer projiziert auf einen W20 und eine Battlemap) für die .exe, Fenster und Taskleiste.
- Themes: Drachenhort (dunkel, D&D-Stil, Standard), Drachenblut (schwarz-rot, Goth), Mitternacht (dunkel), Pergament (hell). Auswahl unter *Ansicht → Theme*, gespeichert in `settings.json`. Lesbarkeit per Kontrasttest nach WCAG geprüft.
- Karte öffnen (*Datei → Karte öffnen …*, `Strg+O`): PNG, JPG, WEBP. Anzeige im DM-Fenster und auf dem Beamer, seitenverhältnistreu und mittig; außerhalb der Karte bleibt der Beamer schwarz. Fehlerhafte Dateien führen zu einer Meldung, die alte Karte bleibt.

[Unreleased]: https://github.com/Sawashiroxx/MapCaster/compare/v0.23.1...HEAD
[0.23.1]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.23.1
[0.23.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.23.0
[0.22.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.22.0
[0.21.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.21.0
[0.20.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.20.0
[0.19.4]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.19.4
[0.19.3]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.19.3
[0.19.2]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.19.2
[0.19.1]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.19.1
[0.19.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.19.0
[0.18.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.18.0
[0.17.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.17.0
[0.16.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.16.0
[0.15.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.15.0
[0.14.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.14.0
[0.13.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.13.0
[0.12.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.12.0
[0.11.1]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.11.1
[0.11.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.11.0
[0.10.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.10.0
[0.9.2]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.9.2
[0.9.1]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.9.1
[0.9.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.9.0
[0.8.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.8.0
[0.7.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.7.0
[0.6.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.6.0
[0.5.3]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.5.3
[0.5.2]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.5.2
[0.5.1]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.5.1
[0.5.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.5.0
[0.4.1]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.4.1
[0.4.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.4.0
[0.3.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.3.0
[0.2.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.2.0
[0.1.0]: https://github.com/Sawashiroxx/MapCaster/releases/tag/v0.1.0
