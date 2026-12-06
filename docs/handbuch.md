# MapCaster – Benutzerhandbuch

> Stand: Version 0.23.0.

**Inhalt:** [Schnellstart](#schnellstart) · [Tasten](#alle-tasten-auf-einen-blick) · [Aufbau](#aufbau-am-tisch) · [Karten](#karte-öffnen) · [Baukasten](#eigene-karten-bauen-baukasten) · [Weltkarte](#weltkarte-bauen-welt-baukasten) · [Tisch](#was-der-tisch-zeigt) · [Nebel](#fog-of-war-nebel) · [Figuren](#figuren-monster-fallen-und-rätsel) · [Kampf](#kampf-werkzeuge-zuschaltbar) · [Wände und Türen](#wände-und-türen) · [Raster und Maßstab](#raster-und-echter-maßstab) · [Szenen](#szenen-speichern-und-weitermachen) · [Aussehen und Einheiten](#aussehen-und-maßeinheiten) · [Updates](#updates) · [Probleme](#wenn-etwas-nicht-klappt)

## Wofür ist MapCaster?

MapCaster zeigt die Battlemap auf eurem Spieltisch: mit einem **Beamer** von oben oder mit einem **Fernseher im Tisch**. Eure Miniaturen stehen direkt auf den Feldern. Du als Spielleiter steuerst alles am Laptop, die Spieler sehen auf dem Tisch nur, was du freigibst.

In diesem Handbuch heißt das Bild auf dem Tisch kurz **Tisch**, egal ob Beamer oder Fernseher.

## Schnellstart

1. Beamer oder Fernseher anschließen, unter Windows **"Erweitern"** wählen (`Windows-Taste + P`).
2. `MapCaster.exe` starten.
3. **Datei → Beispielkarte öffnen**.
4. Mit gedrückter linker Maustaste über die Karte fahren: Der Nebel geht auf, auf dem Tisch erscheint die Karte.

## Alle Tasten auf einen Blick

| Taste | Was passiert |
|---|---|
| `1` `2` `3` `4` `5` | Nebel: Pinsel auf, Pinsel zu, Rechteck auf, Rechteck zu, nur Figuren |
| `[` `]` | Pinsel kleiner, größer |
| `F` | Sicht der Figuren an/aus |
| `U` `B` | Tisch: Überblick, Schwarz |
| `F9` | Fenster auf dem Tisch (wieder) zeigen |
| `G` `M` | Raster, echter Maßstab |
| `H` `C` `F2` `Entf` | Ausgewählte Figur: verstecken, Zustände, ändern, entfernen |
| `P` | Ausgewählte Figur: Schaden abziehen oder heilen (Trefferpunkte) |
| `I` | Ausgewählte Figur sucht: Wurf eingeben, Fallen und Rätsel in der Nähe finden |
| `W` `D` `E` | Wand ziehen, Tür ziehen, Wand löschen |
| `T` `L` `S` | Tür auf/zu, Schloss, Geheimtür |
| `A` `K` | Kampf: Messen, Kreis (blendet die Kampf-Werkzeuge ein) |
| `N` / `Umschalt`+`N` | Initiative: der Nächste / der Vorige ist dran (bei eingeblendeten Kampf-Werkzeugen) |
| Mausrad, `Strg` `+` / `-` / `0` | Ansicht am Laptop: größer, kleiner, ganze Karte |
| `Strg+Z` | Die letzte Aktion zurücknehmen |
| `Strg+O` | Karte öffnen |
| `Strg+S` | Szene speichern (in die offene Szene; beim ersten Mal fragt MapCaster nach dem Namen) |
| `Strg+Umschalt+S`, `Strg+Umschalt+O` | Szene speichern unter, Szene öffnen |
| `Strg+B` | Karten-Baukasten |
| `Strg+Umschalt+B` | Welt-Baukasten |
| `Strg+Q` | Beenden |

**Im Baukasten:**

| Taste | Was passiert |
|---|---|
| `P` `R` `F` | Pinsel, Rechteck, Füllen |
| `Strg+Z` | Rückgängig |
| `Strg+O`, `Strg+S` | Baukasten-Karte öffnen, speichern (fragt nur beim ersten Mal nach dem Namen) |
| `Strg+Umschalt+S` | Speichern unter: in eine neue Datei |
| `Strg+Enter` | Auf den Tisch |

`Strg+Z` nimmt immer die letzte Aktion zurück, egal ob Nebel, Figur, Wand, Tür oder Fläche. Je Bereich gehen etwa 30 Schritte (Flächen: 20). Eine neue Karte oder geladene Szene ist ein neuer Anfang.

## Installieren (Windows)

1. Die ZIP entpacken und den Ordner `MapCaster` irgendwohin legen, z. B. auf den Desktop. Nicht nach *C:\Programme*, dort kann MapCaster sich nicht selbst aktualisieren.
2. Darin `MapCaster.exe` doppelklicken. Python brauchst du nicht.
3. Warnt Windows beim ersten Start: "Weitere Informationen" → "Trotzdem ausführen".
   Das passiert, weil MapCaster nicht signiert ist. Damit Windows gar nicht erst fragt: Vor dem Entpacken Rechtsklick auf die ZIP → *Eigenschaften* → unten **"Zulassen"** anhaken → OK.

MapCaster läuft immer nur einmal. Startest du es noch einmal, kommt das offene Fenster nach vorn.

## Installieren (Arch Linux, CachyOS)

1. Unter [Releases](https://github.com/Sawashiroxx/MapCaster/releases/latest) die Datei `mapcaster-<Version>-1-x86_64.pkg.tar.zst` herunterladen.
2. Im Download-Ordner: `sudo pacman -U mapcaster-*-x86_64.pkg.tar.zst`
3. MapCaster aus dem Startmenü starten.

Neue Versionen installierst du genauso darüber. Macht das Bild auf dem Tisch unter Wayland Ärger, starte im Terminal `QT_QPA_PLATFORM=xcb mapcaster`.

## Aufbau am Tisch

1. Beamer oder Fernseher an den Laptop anschließen (z. B. per HDMI).
2. In den Bildschirmeinstellungen **"Erweitern"** wählen, nicht "Duplizieren" (Windows: `Windows-Taste + P`). Der Tisch muss ein eigener, zweiter Bildschirm sein.
3. MapCaster starten.

Danach siehst du:

- **Am Laptop:** das Fenster "MapCaster" mit dem Hinweis "Noch keine Karte geladen."
- **Auf dem Tisch:** eine schwarze Fläche. Beim Beamer heißt Schwarz "kein Licht", der Tisch bleibt also dunkel.

Ist kein zweiter Bildschirm da, öffnet sich die schwarze Fläche als kleineres Fenster am Laptop. So kannst du zu Hause vorbereiten.

**Anstecken im laufenden Spiel** geht: Das Bild zieht von selbst auf den neuen Bildschirm um. Ist es weg (z. B. nach Alt+F4), holt **Tisch → Tisch-Fenster zeigen** (`F9`) es zurück.

**Falscher Bildschirm?** MapCaster nimmt automatisch den, der nicht dein Hauptbildschirm ist. Einen anderen wählst du unter **Tisch → Bildschirm**. Die Wahl wird gespeichert, **Automatisch** hebt sie auf. Ist der gewählte gerade nicht angeschlossen, nimmt MapCaster wieder automatisch einen.

**Bleibt wach:** Solange MapCaster läuft, schaltet Windows die Bildschirme nicht wegen Untätigkeit ab (unter Linux mit KDE Plasma oder GNOME ebenso). Zuklappen des Laptops und der Energiesparmodus des Beamers oder Fernsehers selbst gehen weiter.

**Beenden:** Fenster am Laptop schließen oder `Strg+Q`. Das Bild auf dem Tisch geht mit zu.

## Karte öffnen

1. **Datei → Karte öffnen …** (`Strg+O`).
2. Ein Kartenbild auswählen: PNG, JPG oder WEBP, bis etwa 16000 × 16000 Pixel. Fotos vom Handy werden richtig herum angezeigt.
3. Die Karte erscheint am Laptop und, noch komplett im Nebel, auf dem Tisch.

### Karten mit Wänden und Türen (Universal VTT)

Viele fertige Karten gibt es auch als **Universal-VTT-Datei** (`.dd2vtt`, `.uvtt`, `.df2vtt`), z. B. aus Dungeondraft, DungeonFog oder von Kartenzeichnern. Darin stecken Bild, Feldgröße, Wände, Türen und Lichter.

- Einfach über **Datei → Karte öffnen …** wählen. Raster, Wände und Türen sind sofort da, du musst nichts nachzeichnen.
- Lichter werden zu versteckten Zeichen **Licht 1**, **Licht 2** … Sie leuchten erst, wenn es dunkel ist (siehe [Dunkelheit und Licht](#dunkelheit-und-licht)). Nicht gebraucht? Anklicken und `Entf`.
- Das Bild legt MapCaster neben seinen Einstellungen im Ordner `importe` ab. Gespeicherte Szenen finden es dort wieder.
- Geschlossene Türen halten die [Sicht der Figuren](#sicht-der-figuren-zuschaltbar) auf, bis du sie öffnest (`T`).

**Zum Ausprobieren:** **Datei → Beispielkarte öffnen**. "Die versunkene Gruft" hat 25 × 18 Felder, samt Wänden, Türen und passendem Raster.

Lässt sich eine Datei nicht öffnen, zeigt MapCaster eine Meldung. Die bisherige Karte bleibt dann stehen.

### Ansicht am Laptop vergrößern

- **Mausrad** über der Karte: vergrößern und verkleinern, genau dort, wo die Maus steht. Auch mit `Strg` und `+` oder `-`.
- **Verschieben:** mit gedrückter **mittlerer** Maustaste ziehen. Am Touchpad: `Strg` halten und mit der rechten Taste ziehen.
- **Ganze Karte:** `Strg` + `0` oder **Ansicht → Ganze Karte**.

Das ändert nur deine Ansicht, nicht das Bild auf dem Tisch.

## Eigene Karten bauen (Baukasten)

Über **Datei → Karten-Baukasten** (`Strg+B`) baust du eigene Dungeons Feld für Feld.

1. Links ein Werkzeug wählen:
   - **Untergrund:** Steinboden, Holzboden, Gras, Wasser, Fels
   - **Objekte:** Tür, Säule, Truhe, Fackel, Treppe, Geröll
2. Unter **Malen mit** wählen:
   - **Pinsel** (`P`): mit gedrückter linker Maustaste über die Felder malen.
   - **Rechteck** (`R`): aufziehen, z. B. ein ganzer Raum. Die andere Maustaste bricht ab.
   - **Füllen** (`F`): ein Klick füllt die Fläche mit gleichem Untergrund, bis zur nächsten Tür. Ein Objekt kommt nur auf das angeklickte Feld.
3. **Rechte Maustaste** radiert: mit dem Pinsel erst das Objekt, dann wird das Feld zu Fels. Rechteck und Füllen machen alles gleich zu Fels.
4. **Rückgängig** (Knopf unter *Malen mit*, `Strg+Z`) nimmt den letzten Schritt zurück (bis zu 50).

Wände musst du nicht malen: Sie entstehen automatisch dort, wo Boden an Fels grenzt. Fackeln sind im Kartenbild gemalt; für echtes Licht bei Dunkelheit setzt du Lichtquellen (siehe [Dunkelheit und Licht](#dunkelheit-und-licht)). Eine Tür stellt sich quer zum Gang.

Die Fläche **Datei** steht oben, die Fläche **Größe** unten.

| Knopf | Was passiert |
|---|---|
| Neu (leer) | Neue Karte in der Größe, die unter **Größe** eingestellt ist (4 bis 100 Felder je Richtung) |
| **Größe ändern** | Gleiche Karte in der eingestellten Größe. **Ändern** legt fest, wo Felder dazukommen oder wegfallen: rechts und unten, links und oben oder ringsum |
| Beispiel | Öffnet "Die versunkene Gruft" zum Weiterbauen. Strg+S fragt danach nach einem eigenen Namen, das Beispiel bleibt unverändert |
| Öffnen / Speichern | Baukasten-Datei (`.mcmap`), um weiterzubauen. **Speichern** fragt nur beim ersten Mal nach dem Namen, danach steht er im Fenstertitel. **Speichern unter …** legt eine neue Datei an |
| Als Bild | Speichert die Karte als PNG (100 Pixel pro Feld) |
| **Auf den Tisch** | Öffnet die Karte sofort, mit Wänden, Türen und passendem Raster, Nebel komplett zu (`Strg+Enter`) |

Hast du nicht gespeichert, fragt der Baukasten vor dem Schließen nach. Außerdem sichert er alle paar Sekunden automatisch: Nach einem Absturz fragt er beim nächsten Öffnen, ob du weiterbauen willst. Was du verwirfst, bleibt einmal als `baukasten-verworfen.mcmap` im Einstellungsordner liegen.

## Weltkarte bauen (Welt-Baukasten)

Für die große Übersicht: eine Weltkarte aus Waben (Hexfeldern), z. B. wenn die Gruppe eine Karte findet oder wissen will, wo sie ist.

1. **Datei → Welt-Baukasten …** (`Strg+Umschalt+B`). Eine neue Weltkarte ist ganz Meer.
2. Links ein **Gelände** wählen (Ebene, Wald, Hügel, Berge, Sumpf, Wüste, Schnee, Meer) und mit der linken Maustaste malen. Die rechte Maustaste macht die Wabe wieder zu Meer. Küsten zeichnen sich selbst.
3. **Füllen** (`F`): ein Klick füllt zusammenhängendes gleiches Gelände.
4. **Orte**: Stadt, Dorf, Burg, Turm, Tempel, Ruine, Höhle, Hafen. Wählen und auf eine Wabe klicken; rechts klicken entfernt den Ort.
5. **Wege**: *Straße* oder *Fluss* wählen und mit gedrückter linker Maustaste über die Waben ziehen. Flüsse schlängeln sich, Straßen sind gestrichelt. Rechts über eine Wabe ziehen nimmt Straße bzw. Fluss dort weg.
6. **Namen**: Modus *Namen*, dann eine Wabe anklicken und den Namen eintippen (leer = keiner).
7. **Speichern** (`Strg+S`) sichert die Weltkarte zum Weiterbauen (`.mcworld`); nach dem ersten Mal ohne Rückfrage in dieselbe Datei. **Speichern unter …** legt eine neue an, **Als Bild …** speichert ein PNG. **Rückgängig** (`Strg+Z`) steht unter *Malen mit*.
8. **Auf den Tisch** (`Strg+Enter`): Die Weltkarte öffnet sich wie jede Karte, **komplett im Nebel und ohne Raster**. Du deckst auf, was die Gruppe kennt, oder alles mit **Alles auf**, wenn sie eine vollständige Karte gefunden hat. Die Gruppe setzt du als Figur und verschiebst sie.

`Strg+Z` nimmt im Welt-Baukasten den letzten Strich zurück. Mit der Szene gespeichert, bleibt der aufgedeckte Stand erhalten.

**Automatisch gesichert:** Solange die Weltkarte ungespeicherte Änderungen hat, sichert MapCaster sie alle paar Sekunden. Nach einem Absturz fragt der Welt-Baukasten beim nächsten Öffnen, ob du weiterbauen willst.

**Orte mit Szenen verknüpfen:**

1. Im Welt-Baukasten den Modus **Szene** wählen und eine Wabe anklicken (z. B. die Höhle).
2. Die gespeicherte Szene des Dungeons wählen (`.mcscene`). Die Wabe bekommt in der Vorschau einen goldenen Punkt; am Tisch ist davon nichts zu sehen.
3. Rechts klicken im Modus **Szene** löst die Verknüpfung.

### Reiseweg am Tisch

Liegt eine Weltkarte aus dem Welt-Baukasten auf dem Tisch, erscheint links die Fläche **Reise**:

1. **Weg einzeichnen** einschalten und die Waben anklicken, durch die die Gruppe zieht. Lücken füllt MapCaster mit dem kürzesten Weg. Die vorletzte Wabe noch einmal anklicken nimmt den letzten Schritt zurück.
2. **Pro Tag**: wie viele Waben die Gruppe am Tag schafft. Bei 6-Meilen-Waben sind 4 normales Tempo (24 Meilen).
3. Am Ziel steht die Dauer, z. B. „10 Waben, 2,5 Tage“. Halbe Tage werden aufgerundet.
4. **Schritt zurück** und **Reise löschen** räumen auf.

Am Tisch liegt der Weg **unter dem Nebel**: Die Spieler sehen nur, was du schon aufgedeckt hast. Weg und Tempo werden mit der Szene gespeichert.

**Ort öffnen:** In der Fläche **Reise** auf **Ort öffnen** klicken, dann die verknüpfte Wabe anklicken. MapCaster sichert die Weltkarte samt Nebel und Reiseweg und öffnet die Szene. Oben in der Seitenleiste steht dann **Weltkarte → Zurück zur Weltkarte**: Ein Klick, und die Weltkarte ist wieder da, genau wie vorher. Hat sich im Ort etwas getan (Nebel aufgedeckt, Monster besiegt), fragt MapCaster vorher, ob das in die Szene des Ortes soll; dann ist beim nächsten Besuch alles so, wie die Gruppe es verlassen hat. Verknüpfte Orte werden relativ zur Weltkarte gespeichert: Leg Weltkarte und Szenen in einen Kampagnenordner, dann darf der Ordner umziehen.

## Was der Tisch zeigt

Die Fläche **Tisch** steht ganz oben in der Seitenleiste:

- **Überblick** (`U`, nur im echten Maßstab): Der Tisch zeigt die ganze Karte, z. B. wenn die Gruppe wissen will, wo sie ist. Der Nebel bleibt, Unentdecktes also schwarz. Im echten Maßstab zeigt ein Rahmen, wo ihr gerade spielt. Nochmal drücken: zurück.
- **Schwarz** (`B`): Der Tisch ist sofort dunkel. Nochmal drücken: zurück.
- **Helligkeit**: dunkelt das ganze Bild ab, z. B. weil der Fernseher blendet.
- **Dunkelheit**: macht es auf der Karte dunkel, siehe [Dunkelheit und Licht](#dunkelheit-und-licht).

### Dunkelheit und Licht

Anfangs ist es taghell. Mit dem Regler **Dunkelheit** wird es auf der Karte dunkel, bei 100 % stockfinster.

1. **Dunkelheit** einstellen, z. B. 85 %.
2. Lichtquellen setzen: Vorlage **Fackel**, **Laterne** oder **Kerze** (Art "Figur"). Die Spieler sehen nur den Lichtschein, nicht das Zeichen.
3. Trägt ein Held die Fackel, gib ihm unter **Ändern …** (`F2`) eine Weite bei **Licht**. Das Licht wandert dann mit.

**Nichts zu sehen?** Bei Dunkelheit "aus" ist überall Tag, dann fällt kein Licht auf. Erst den Regler nach rechts schieben.

**Sicht oder Licht?** *Sicht* deckt den Nebel auf (nur mit **Sicht der Figuren**, `F`). *Licht* macht hell, was schon aufgedeckt ist (nur bei Dunkelheit). Das eine ersetzt das andere nicht.

Wände und geschlossene Türen werfen Schatten. Licht deckt keinen Nebel auf: Was im Nebel liegt, bleibt schwarz. Am Laptop ist die Dunkelheit schwächer, damit du die Karte noch erkennst. Sie wird mit der Szene gesichert; eine neue Karte ist wieder taghell.

### Handout zeigen

**Handout zeigen …** in der Fläche **Tisch**: ein Bild wählen (Brief, Porträt, gefundene Karte). Es erscheint groß am Tisch, gedreht, entzerrt und mit Rand wie die Karte. Noch einmal klicken, und die Karte ist zurück. **Schwarz** (`B`) geht vor.

### Drehen und Geräte

**Bild drehen:** Sitzt die Gruppe auf der anderen Seite, dreht **Tisch → Bild drehen** das Bild um 90, 180 oder 270 Grad. Praktisch beim Fernseher im Tisch.

**Schräg stehender Beamer:** Ist das Bild auf dem Tisch ein Trapez, rücke es gerade:

1. **Tisch → Ecken anpassen …** Auf dem Tisch erscheint ein Gitter.
2. Im Dialog eine Ecke wählen und mit den **Pfeiltasten** schieben, mit `Umschalt` schneller. Die Ecken gehen nur nach innen.
3. Wiederholen, bis das Gitter auf dem Tisch rechteckig ist, dann OK. **Zurücksetzen** hebt die Entzerrung auf.
4. Den Tisch [neu kalibrieren](#1-tisch-kalibrieren-einmal-je-gerät): Die alte Messung gilt nicht mehr.

Beim Fernseher brauchst du das nicht.

### Rand am Tisch

Liegt ein Rahmen über dem Fernseher oder strahlt der Beamer über die Tischkante, stellst du einen schwarzen **Rand** ein:

1. Erst den Tisch [kalibrieren](#1-tisch-kalibrieren-einmal-je-gerät): Der Rand wird in cm (bzw. Zoll) eingegeben.
2. **Tisch → Rand …** Auf dem Tisch zeigt ein weißer Rahmen, wo das Bild endet.
3. Je Seite den Rand eintragen, bis der Rahmen genau an der sichtbaren Kante liegt. **Kein Rand** setzt alles auf 0.

Das Bild wird nur beschnitten, nicht gestaucht: Die Kalibrierung bleibt gültig, eine Miniatur passt weiter auf ein Feld. Was im Rand läge, siehst du mit Überblick (`U`) oder durch Verschieben. Änderst du die Ecken, gilt der Rand erst nach dem neuen Kalibrieren wieder.

**Jedes Gerät für sich:** MapCaster merkt sich Kalibrierung, Drehung, Helligkeit, Ecken und Rand für Beamer und Fernseher getrennt. Jedes Gerät kalibrierst du einmal. Änderst du Auflösung oder Windows-Skalierung, zählt es als neues Gerät.

## Fog of War (Nebel)

Eine neu geöffnete Karte ist für die Spieler **komplett verdeckt**. Du siehst sie am Laptop leicht abgedunkelt und weißt so immer, was die Spieler noch nicht sehen.

| Werkzeug | Taste | So geht's |
|---|---|---|
| Pinsel auf | `1` | Mit gedrückter linker Maustaste über die Karte fahren |
| Pinsel zu | `2` | Genauso, legt den Nebel wieder drüber |
| Rechteck auf | `3` | Ein Rechteck aufziehen, beim Loslassen wird es aufgedeckt |
| Rechteck zu | `4` | Genauso, verdeckt das Rechteck |
| Pinsel aus | `5` | Kein Nebel-Werkzeug: Die Maus zieht nur Figuren und ändert den Nebel nicht. Gut zusammen mit **Sicht der Figuren** |

- **Pinselgröße**: mit dem Regler oder `[` und `]`. Der gestrichelte Kreis unter der Maus zeigt, wie groß der Pinsel ist.
- **Alles auf / Alles zu**: fragt vorher nach, damit du die Karte nicht aus Versehen verrätst. Wollen die Spieler nur wissen, wo sie sind, nimm lieber **Überblick**.
- **Rückgängig**: `Strg+Z`. Ein ganzer Pinselstrich zählt als ein Schritt.

### Sicht der Figuren (zuschaltbar)

Mit **Sicht der Figuren** (`F`) lichten Figuren den Nebel selbst. Anfangs ist das aus.

1. Wände und Türen müssen auf der Karte sein (Beispielkarte und Baukasten-Karten bringen sie mit).
2. **Echte Miniaturen:** Vorlage **Gruppe** setzen. Sie ist auf dem Tisch unsichtbar.
3. **Sicht der Figuren** einschalten.
4. Figur dorthin ziehen, wo die Gruppe steht, und loslassen. Der Nebel lichtet sich, so weit ihre **Sicht** reicht.

Aufgedeckt wird beim Loslassen, und zwar der ganze Weg, den du gezogen hast. Ziehst du durch eine Wand oder geschlossene Tür, zählt nur das Ziel. Aufgedecktes bleibt offen, auch wenn die Figur weitergeht. Figuren mit **Sicht** 0 (Monster, NSC) decken nichts auf; mit `F2` änderst du das. Wände und geschlossene Türen halten die Sicht auf. Öffnest du eine Tür, sehen die Figuren hindurch. `Strg+Z` nimmt erst das Aufdecken zurück, nochmal auch den Zug der Figur. Eine Figur genau auf einer Wand oder geschlossenen Tür sieht nichts.

## Figuren, Monster, Fallen und Rätsel

In der Fläche **Figuren & Objekte** legst du alles an, was auf der Karte steht oder liegt:

| Art | Form | Gedacht für |
|---|---|---|
| Figur | rund | Helden, NSCs, die Gruppe |
| Monster | achteckig | Gegner |
| Falle | Dreieck mit Bild (Grube, Pfeile, Netz, Feuer, Steine) oder "!" | Fallgruben, Druckplatten, Runen |
| Rätsel | Raute mit Bild (Hebel, Gesicht, Schloss, Zahnrad) oder "?" | Hebel, sprechende Statuen, verschlossene Türen |

**Fallen belegen ihre Felder:** Eine Falle der Größe "groß" ist eine schraffierte Fläche über 2 × 2 Felder, mit dem Warnzeichen in der Mitte. Sobald du sie aufdeckst (`H`), sehen die Spieler genau, welche Felder gefährlich sind. Die Größe stellst du beim Setzen oder unter **Ändern** (`F2`) ein: winzig = halbes Feld bis gigantisch = 4 × 4. Für Gänge gibt es unter **Ändern** (`F2`) eine eigene **Länge**: z. B. Größe 2 Felder (breit) und Länge 4 Felder. Greifen und anklicken geht am Warnzeichen in der Mitte; auf der übrigen Fläche malt der Pinsel weiter, und Figuren in der Falle bleiben greifbar (Fallen liegen immer unten).

Die eingebauten Vorlagen bringen ihr Bild mit. Ändern kannst du es über **Ändern** (`F2`) → **Bild**; "Kein Bild" zeigt wieder "!" bzw. "?".

1. **Art** wählen. MapCaster übernimmt gleich die erste passende **Vorlage**.
2. **Vorlage** wählen, z. B. "Oger 1" oder "Fallgrube". Alle Werte werden ausgefüllt. Mit **(frei)** füllst du alles selbst aus.
3. Bei Bedarf anpassen. **Sicht** und **Licht** sind Weiten in Feldern. **Notizen** sind nur für dich, die Spieler sehen sie nie.
4. **Setzen** (oder Enter im Namensfeld). Das Objekt erscheint in der Mitte dessen, was der Tisch zeigt, oder auf dem nächsten freien Feld daneben. Der Name zählt weiter: nach "Goblin 1" steht "Goblin 2" bereit.
5. **Verschieben:** am Laptop mit der linken Maustaste ziehen. Ist das Raster eingeblendet, rastet es beim Loslassen ein.
6. **Auswählen:** Objekt anklicken. Darunter stehen Zustände und Notizen, und du kannst:
   - **Vor Spielern verstecken** (`H`): Die Spieler sehen es nicht, du siehst es blass und gestrichelt. Fallen und Rätsel sind von Anfang an versteckt. Versteckte Monster, Fallen und Rätsel leuchten nicht und decken keinen Nebel auf; versteckte Figuren (wie die Vorlagen Fackel und Gruppe) schon.
   - **Ändern …** (`F2`): Name, Größe, Farbe, Sicht und Licht.
   - **Zustände …** (`C`): liegend, vergiftet, betäubt, gepackt, verängstigt, konzentriert, bewusstlos, tot. Die Spieler sehen sie als Abzeichen, tote Figuren sind durchgestrichen.
   - **Notizen …**: Notizen ändern.
   - **Entfernen** (`Entf`): von der Karte nehmen. `Strg+Z` holt es zurück.

**Eigene Vorlagen:** Werte einstellen und **Als Vorlage** klicken. Sie steht danach mit ★ in der Liste, auch nach einem Neustart. Eine mit gleichem Namen und gleicher Art wird ersetzt. **Vorlage löschen** entfernt die gewählte eigene Vorlage, die eingebauten bleiben.

Gut zu wissen:

- Auf dem Tisch steht in Figuren und Monstern der Anfangsbuchstabe und die Nummer ("G3" für "Goblin 3").
- Objekte im Nebel sehen die Spieler nicht. Du siehst sie immer.
- Ein mittelgroßes Objekt ist genau ein Feld groß.
- Objekte werden mit der Szene gesichert. Eine neue Karte fängt ohne Objekte an.
- Die Werte in den eingebauten Vorlagen (SG 15 usw.) sind Vorschläge. Pass sie an deine Gruppe an.

### Fallen entdecken: Suchen und passive Wahrnehmung

Fallen und Rätsel haben einen **SG zum Entdecken** (Vorlagen bringen ihn mit, z. B. Fallgrube 15, Fallendes Netz 10). Figuren haben eine **passive Wahrnehmung** (Vorlagen **Held** und **Gruppe**: 10). Beides änderst du unter **Ändern** (`F2`).

**Suchen** (`I`):

1. Figur anklicken, `I`.
2. Den Wurf eintragen, z. B. `15`. Der **Radius** (Standard 3 Felder) gilt auch für die passive Wahrnehmung und bleibt gespeichert.
3. MapCaster zeigt, was die Figur finden kann: versteckte Fallen und Rätsel im Radius, deren SG nicht höher ist. Wände und geschlossene Türen halten die Suche auf.
4. Was abgehakt ist, wird mit **Aufdecken** den Spielern gezeigt. `Strg+Z` nimmt das zurück.

**Passive Wahrnehmung:** Kommt eine Figur einer versteckten Falle nahe, deren SG nicht über ihrer passiven Wahrnehmung liegt, erscheint oben in der Seitenleiste die Fläche **Bemerkt**. Mit **Aufdecken** sehen die Spieler sie, mit **Ignorieren** bleibt sie versteckt. Jede Falle meldet sich je Karte nur einmal, auch nach einem Neustart: Was du ignoriert hast, bleibt still.

MapCaster deckt **nie von selbst** auf. Auf dem Tisch erscheint erst etwas, wenn du es willst. Objekte ohne SG kann MapCaster nicht beurteilen; beim Suchen nennt es sie dir.

## Kampf-Werkzeuge (zuschaltbar)

**Ansicht → Kampf-Werkzeuge** (oder einfach `A` bzw. `K`) blendet die Fläche **Kampf** ein:

- **Messen** (`A`): von Feld zu Feld ziehen. Die Entfernung steht in Feldern und in deinen [Maßeinheiten](#aussehen-und-maßeinheiten) da, auch auf dem Tisch. Schräg zählt wie gerade (übliche D&D-5e-Regel).
- **Kreis** (`K`), **Kegel**, **Linie**, **Würfel**: vom Ursprung aus ziehen. Die Fläche bleibt liegen, bis du sie wegnimmst (**Letzte löschen**, **Alle löschen** oder `Strg+Z`). **Alle löschen** lässt sich nicht zurücknehmen.

Flächen liegen auf dem Tisch unter dem Nebel und verraten nichts. Sie werden nicht mit der Szene gesichert. Blendest du die Werkzeuge aus, sind auch die Flächen weg.

## Trefferpunkte

Monster aus den Vorlagen bringen ihre Trefferpunkte mit (Durchschnitt aus dem D&D-5e-Grundregelwerk, z. B. Goblin 7, Ork 15, Troll 84). Eigene Werte trägst du beim Setzen unter **TP** ein oder später unter **Ändern** (`F2`). Ohne Eintrag (–) hat ein Objekt keine TP.

- **Schaden** (`P`): Objekt anklicken, `P`, Schaden eintragen, z. B. `7`. **Heilen** mit Minus, z. B. `-5`.
- Bei **0 TP** ist ein Monster **tot**, eine Figur **bewusstlos** (der Zustand kommt von selbst). Heilung darüber nimmt ihn wieder weg.
- Am Laptop zeigt ein Balken unter dem Objekt den Stand: grün, ab der Hälfte gelb, ab einem Viertel rot. Den Stand siehst du auch in der Auswahl und in der Initiative-Liste.
- **Am Tisch** ist davon nichts zu sehen, nur der Zustand (z. B. tot), wenn er eintritt.
- `Strg+Z` nimmt Schaden zurück.

## Initiative

Erscheint mit den Kampf-Werkzeugen (**Ansicht → Kampf-Werkzeuge**) als Fläche **Initiative**.

1. Figur oder Monster auf der Karte anklicken, dann **Aufnehmen …** und den Wurf eintragen. So für alle Beteiligten.
2. Der höchste Wurf ist zuerst dran. Bei Gleichstand bleibt vorne, wer zuerst eingetragen wurde.
3. **Weiter** (`N`): Der Nächste ist dran. Nach dem Letzten beginnt die nächste Runde. **Zurück** (`Umschalt`+`N`) bei einem Versehen.
4. **Entfernen** (oder `Entf` in der Liste) nimmt den markierten Eintrag aus der Reihenfolge; die Figur bleibt auf der Karte. Wer von der Karte genommen wird, fliegt auch aus der Reihenfolge.
5. **Kampf vorbei** leert alles. Eine andere Karte beendet den Kampf ebenso.

**Am Tisch** steht oben eine Leiste: Runde, dann wer dran ist (gold), dann die Übrigen. Um die Figur, die dran ist, liegt ein goldener Ring.

**Keine Spoiler:** Versteckte Monster stehen nur am Laptop in der Liste (mit „versteckt“). Am Tisch fehlen sie ganz, ebenso alle, die noch im Nebel stehen. Ist es fast ganz dunkel (Dunkelheit ab 90 %), stehen am Tisch nur die, die im Licht stehen. Blendest du die Kampf-Werkzeuge aus, verschwindet auch die Leiste am Tisch. Ist ein verstecktes Monster dran, ist am Tisch niemand hervorgehoben. Deckst du es auf (`H`), erscheint es an seiner Stelle.

**Rundenzähler:** Figur anklicken, **Effekt …**, z. B. „Gift“ und 3 Runden (1 Minute = 10 Runden). In der Liste steht dann „[Gift 3]“; mit jeder neuen Runde zählt es herunter. Läuft ein Effekt ab, steht unter der Liste „Abgelaufen: Gift (Ork 1)“. Effekte sehen nur du, nicht die Spieler. Fällt eine Figur aus dem Kampf, gehen ihre Effekte mit.

Die Reihenfolge samt Runde, wer dran ist, und die Effekte werden mit der Szene gespeichert, auch automatisch. Nach einem Absturz oder Neustart geht der Kampf genau dort weiter. Holst du eine versehentlich entfernte Figur mit `Strg+Z` zurück, bekommt sie ihren alten Platz wieder.

## Wände und Türen

Wandlinien siehst nur du (pink). Sie halten die Sicht der Figuren auf.

**Türen sehen auch die Spieler** (außer im Nebel): geschlossen als Holztür, offen mit aufgeschwenktem Türblatt, verschlossen mit goldenem Schloss. Am Laptop sind geschlossene Türen orange, offene grün, Geheimtüren lila gestrichelt.

- **Beispielkarte und Baukasten-Karten** bringen Wände und Türen mit.
- **Bildkarten** zeichnest du selbst nach:
  1. **Wand ziehen** (`W`): mit gedrückter linker Maustaste eine Linie ziehen. Ist das Raster eingeblendet, rasten die Enden ein.
  2. **Tür ziehen** (`D`): entlang der Wand ziehen. Die Tür rastet ein, die Wand bekommt dort eine Lücke. Eine Tür auf einer Tür ersetzt die alte.
  3. **Wand löschen** (`E`): anklicken entfernt sie.
  4. **Wand zurück** (Knopf): nimmt die letzte Änderung an Wänden und Türen zurück, auch wenn du danach etwas anderes gemacht hast.
- **Tür auf/zu** (`T`): anklicken öffnet, nochmal klicken schließt. Eine verschlossene Tür wird dabei aufgeschlossen.
- **Schloss** (`L`): anklicken verschließt, nochmal klicken schließt auf.
- **Geheimtür** (`S`): anklicken macht sie geheim, nochmal klicken wieder normal. Die Spieler sehen sie erst, wenn du sie mit **Tür auf/zu** öffnest. Am besten auf Bildkarten mit gemalter Wand: Auf Baukasten-Karten ist der Durchgang im Bild zu sehen.
- Solange ein Wand-Werkzeug aktiv ist, malst du keinen Nebel und verschiebst keine Figuren. Nochmal klicken schaltet es ab.
- **Wände anzeigen** blendet sie am Laptop aus, ohne sie zu löschen.

## Raster und echter Maßstab

Damit eine Miniatur genau auf ein Feld passt, muss ein Feld auf dem Tisch 1 Zoll (2,54 cm) groß sein.

### 1. Tisch kalibrieren (einmal je Gerät)

1. Beamer so hinstellen, wie er beim Spielen steht, und scharf stellen. Beim Fernseher entfällt das.
2. **Tisch → Tisch kalibrieren …** wählen (oder in der Fläche **Raster** auf den gleichnamigen Knopf klicken). Der Tisch zeigt eine weiße Linie mit zwei Endstrichen.
3. Die Linie mit einem Lineal oder Maßband **von Endstrich zu Endstrich** messen.
4. Die Länge eintragen, je nach [Maßeinheiten](#aussehen-und-maßeinheiten) in Zentimetern oder Zoll, und mit OK bestätigen.

Neu kalibrieren musst du nur, wenn sich etwas ändert: Beamer verschoben oder gezoomt, anderer Tisch, andere Auflösung oder Windows-Skalierung.

### 2. Raster der Karte einstellen

1. **Raster anzeigen** (`G`).
2. Bei **Feldgröße** eintragen, wie viele Pixel ein Feld auf dem Kartenbild hat. Das steht oft beim Download dabei (z. B. 70 px oder 140 px). Sonst so lange ändern, bis die Linien auf den Feldern liegen.
3. Bei **Versatz x** und **y** das Raster verschieben, bis es genau sitzt.

Mit Enter bestätigen. Danach wirken die Tasten `1` bis `5` wieder für den Nebel. Bei Beispielkarte und Baukasten-Karten stimmt das Raster schon.

### 3. Echter Maßstab

1. **Echter Maßstab** (`M`). Das geht erst nach der Kalibrierung. Drückst du `M` vorher, bietet MapCaster an, gleich zu kalibrieren.
2. Ein Feld ist jetzt 1 Zoll groß. Die Karte ist dafür meist zu groß, der Tisch zeigt einen **Ausschnitt**.
3. Am Laptop zeigt ein **Rahmen**, was gerade auf dem Tisch zu sehen ist.
4. Mit **gedrückter rechter Maustaste** ziehst du den Ausschnitt dorthin, wo die Gruppe ist.

Zum Prüfen: eine Miniatur auf ein Feld stellen. Passt sie nicht, nachmessen und neu kalibrieren. Steht der Beamer schräg, zuerst die [Ecken anpassen](#drehen-und-geräte).

## Szenen speichern und weitermachen

Eine **Szene** ist der Stand am Tisch: Karte, Nebel, Figuren, Wände, Raster und Ausschnitt.

- **Automatisch gesichert:** ein paar Sekunden nach jeder Änderung und beim Beenden.
- **Weitermachen:** Beim Start fragt MapCaster: *Mit der letzten Sitzung weitermachen?* Bei **Nein** hebt MapCaster sie auf: **Datei → Wiederherstellen → Abgelehnte Sitzung öffnen**. Aufgehoben wird immer nur die zuletzt abgelehnte. **Datei → Wiederherstellen → Letzte Sitzung fortsetzen** geht jederzeit.
- **Frühere Stände:** Öffnest du eine andere Karte oder Szene, ohne zu speichern, legt MapCaster den bisherigen Stand beiseite. **Datei → Wiederherstellen → Frühere Stände** holt ihn zurück (die letzten acht). Auch eine beim Start abgelehnte Sitzung steht dort.
- **Eigene Szenen:** **Datei → Szene speichern** (`Strg+S`) legt beim ersten Mal eine `.mcscene`-Datei an, z. B. eine pro Begegnung. Danach speichert `Strg+S` ohne Rückfrage in dieselbe Datei; ihr Name steht im Fenstertitel. **Datei → Szene speichern unter …** (`Strg+Umschalt+S`) legt eine neue Datei an. Nach einer neuen Karte oder einem wiederhergestellten Stand fragt `Strg+S` wieder nach dem Namen. **Datei → Szene öffnen …** (`Strg+Umschalt+O`) lädt sie. Die letzten acht stehen unter **Datei → Zuletzt benutzte Szenen**.

Gut zu wissen:

- Die Szene merkt sich, wo die Karte liegt. Lege Szene und Karte am besten in denselben Ordner.
- Karten aus dem Baukasten werden beim Speichern als `<Szenenname>-karte.png` neben die Szene kopiert.
- Hat das Kartenbild inzwischen eine andere Größe, kommen Raster und Ausschnitt zurück, der Nebel ist aber wieder ganz zu. MapCaster sagt dir das.
- Kalibrierung, Drehung und Helligkeit gehören zum Gerät, nicht zur Szene.
- Szenen mit Geheimtüren öffnen nur ab Version 0.11.0.

## Aussehen und Maßeinheiten

**Ansicht → Theme:**

- **Drachenhort**: dunkel mit Gold und Rot, der Standard
- **Drachenblut**: tiefschwarz mit Blutrot
- **Mitternacht**: dunkel mit Türkis
- **Pergament**: hell, wie altes Papier

Das Bild auf dem Tisch bleibt bei jedem Theme schwarz.

**Ansicht → Maßeinheiten:**

| | Metrisch (m, cm) | Imperial (Fuß, Zoll) |
|---|---|---|
| Entfernungen im Spiel | 1 Feld = 1,5 m | 1 Feld = 5 Fuß |
| Kalibrieren | in Zentimetern | in Zoll |
| Feld auf dem Tisch | 2,54 cm | 1 Zoll |

Beides gilt sofort und bleibt gespeichert. Es ändert nur die Anzeige, deine Kalibrierung bleibt gültig.

## Updates

MapCaster schaut beim Start nach, ob es eine neue Version gibt. Wenn ja, fragt es dich:

- **Ja**: Das Update wird geladen und geprüft, MapCaster schließt sich kurz und startet neu. Eigene Dateien im MapCaster-Ordner bleiben liegen. Ist im Baukasten etwas nicht gespeichert, fragt MapCaster vorher.
- **Nein**: Du wirst beim nächsten Start wieder gefragt.

Selbst nachsehen: **Hilfe → Nach Updates suchen**. Abschalten: **Hilfe → Beim Start nach Updates suchen** (Haken weg). Ohne Internet passiert einfach nichts.

Klappt ein Update nicht, startet die alte Version wieder und sagt dir, wo das Protokoll liegt. Meist hält ein anderes Programm Dateien fest, z. B. der Virenscanner oder OneDrive. Die Update-Ordner im Temp-Verzeichnis räumt MapCaster nach einem Tag selbst weg.

### Update ohne Internet

Lade die ZIP woanders herunter (z. B. auf einen USB-Stick) und schließe MapCaster. Dann im MapCaster-Ordner eine Eingabeaufforderung öffnen (in die Adresszeile des Explorers `cmd` tippen) und eingeben:

```
MapCaster.exe --install-update "D:\MapCaster-0.15.0-windows.zip"
```

Läuft MapCaster noch, bricht der Befehl mit Exit-Code 3 ab.

## Wenn etwas nicht klappt

| Problem | Lösung |
|---|---|
| Kein Bild auf dem Tisch | `F9`, oder unter **Tisch → Bildschirm** den richtigen wählen. Ist **Schwarz** (`B`) an? |
| Tisch bleibt schwarz, Karte ist offen | Der Nebel ist noch zu: mit dem Pinsel (`1`) aufdecken |
| "Echter Maßstab" ist grau | Dieses Gerät ist noch nicht kalibriert |
| Miniatur passt nicht aufs Feld | Feldgröße der Karte prüfen, dann neu kalibrieren |
| Pinsel malt nicht | Ist ein Wand- oder Kampf-Werkzeug gewählt? Nochmal darauf klicken |
| Bild steht auf dem Kopf | **Tisch → Bild drehen** |
| Bild ist ein Trapez | **Tisch → Ecken anpassen …**, danach neu kalibrieren |
| "MapCaster läuft schon, antwortet aber nicht" | Altes MapCaster im Task-Manager beenden |

**Kaputte Dateien:** Sind `settings.json` oder `vorlagen.json` unlesbar, startet MapCaster trotzdem und hebt die alte Datei als `.kaputt` im selben Ordner auf (Windows: `%LOCALAPPDATA%\MapCaster`). Unerwartete Fehler stehen in `Logs\mapcaster.log` im selben Ordner.

### Leistungstest

Flackerndes Licht und Animationen sind geplant. Ob dein Rechner das flüssig schafft, misst MapCaster selbst:

1. Beamer oder Fernseher anschließen, dann wird auch dessen Auflösung gemessen.
2. Im MapCaster-Ordner in die Adresszeile des Explorers `cmd` tippen, Enter.
3. `MapCaster.exe --leistungstest` eingeben, Enter. Es öffnet sich nur ein Fortschrittsbalken, etwa eine halbe Minute lang.
4. Das Ergebnis steht unter **Details einblenden** und in `leistungstest.txt` im Log-Ordner. Für jede Auflösung steht dort "ok" oder "ZU LANGSAM".

## Geplant

Flackerndes Licht und Animationen. Ganz am Ende: eine Kamera, die erkennt, auf welchem Feld eine Miniatur steht.
