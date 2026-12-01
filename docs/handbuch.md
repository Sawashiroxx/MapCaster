# MapCaster – Benutzerhandbuch

> Stand: Version 0.5.2. Dieses Handbuch wächst mit jeder neuen Funktion.

## Wofür ist MapCaster?

Du stellst einen Beamer so auf, dass er von oben auf euren Spieltisch leuchtet. MapCaster zeigt dort die Battlemap. Du als Spielleiter steuerst alles am Laptop, die Spieler sehen auf dem Tisch nur das, was du freigibst.

## Installieren (Windows)

1. Den Ordner `MapCaster` irgendwohin kopieren, z. B. auf den Desktop.
2. Darin `MapCaster.exe` doppelklicken. Python brauchst du nicht.
3. Warnt Windows beim ersten Start: "Weitere Informationen" → "Trotzdem ausführen".
   Das passiert, weil MapCaster nicht signiert ist. Damit Windows gar nicht erst fragt: Vor dem Entpacken Rechtsklick auf die ZIP → *Eigenschaften* → unten **"Zulassen"** anhaken → OK.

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
2. Ein Kartenbild auswählen: PNG, JPG oder WEBP, bis etwa 16000 × 16000 Pixel. Fotos vom Handy werden richtig herum angezeigt.
3. Die Karte erscheint auf dem Laptop und auf dem Tisch. Sie wird so groß wie möglich angezeigt, ohne verzogen zu werden. Der Rest des Tisches bleibt dunkel.

**Zum Ausprobieren** gibt es eine fertige Karte: **Datei → Beispielkarte öffnen**. "Die versunkene Gruft" hat 25 × 18 Felder zu je 100 Pixel: Eingangshalle, Gruft mit Sarkophag, unterirdischer See und Schatzkammer. Die Feldgröße 100 px ist im Raster schon voreingestellt, du musst also nur **Raster anzeigen** anklicken.

Lässt sich eine Datei nicht öffnen, zeigt MapCaster eine Meldung. Die bisherige Karte bleibt dann stehen.

## Eigene Karten bauen (Baukasten)

Über **Datei → Karten-Baukasten** (Strg+B) baust du eigene Dungeons Feld für Feld. Ein Feld ist später auf dem Tisch ein 1-Zoll-Feld.

1. Links ein Werkzeug wählen:
   - **Untergrund:** Steinboden, Holzboden, Gras, Wasser, Fels
   - **Objekte:** Tür, Säule, Truhe, Fackel, Treppe, Geröll
2. Mit **gedrückter linker Maustaste** über die Felder malen.
3. **Rechte Maustaste** radiert: erst das Objekt, dann wird das Feld zu Fels.
4. **Strg+Z** macht den letzten Strich rückgängig.

Wände musst du nicht malen: Sie entstehen automatisch dort, wo Boden an Fels grenzt. Fackeln werfen Licht auf den Boden. Eine Tür stellt sich quer zum Gang.

Unter **Karte**:

| Knopf | Was passiert |
|---|---|
| Neu (leer) | Neue Karte in der eingestellten Größe (4 bis 100 Felder je Richtung) |
| Beispiel | Öffnet "Die versunkene Gruft" zum Weiterbauen |
| Öffnen / Speichern | Baukasten-Datei (`.mcmap`), um später weiterzubauen |
| Als Bild | Speichert die Karte als PNG (100 Pixel pro Feld) |
| **Auf den Tisch** | Öffnet die Karte sofort in MapCaster: DM-Fenster und Beamer, Nebel komplett zu (Strg+Enter) |

Hast du nicht gespeichert, fragt der Baukasten vor dem Schließen nach.

Tipp: Die fertige Karte hat 100 Pixel pro Feld, genau wie die voreingestellte Feldgröße beim Raster. Du musst also nichts einstellen.

## Fog of War (Nebel)

Eine neu geöffnete Karte ist für die Spieler **komplett verdeckt**, der Tisch bleibt dunkel. Du siehst die Karte am Laptop leicht abgedunkelt und weißt so immer, was die Spieler noch nicht sehen.

Links im MapCaster-Fenster ist die Seitenleiste. Ganz oben liegt die Fläche **Nebel**:

| Werkzeug | Taste | So geht's |
|---|---|---|
| Pinsel auf | `1` | Mit gedrückter linker Maustaste über die Karte fahren |
| Pinsel zu | `2` | Genauso, legt den Nebel wieder drüber |
| Rechteck auf | `3` | Ein Rechteck aufziehen, beim Loslassen wird es aufgedeckt |
| Rechteck zu | `4` | Genauso, verdeckt das Rechteck |

- **Pinselgröße**: mit dem Regler oder den Tasten `[` (kleiner) und `]` (größer). Der gestrichelte Kreis unter der Maus zeigt, wie groß der Pinsel gerade ist.
- **Alles auf / Alles zu**: Fragt vorher nach, damit du die Karte nicht aus Versehen verrätst.
- **Rückgängig: Strg+Z** (oder *Bearbeiten → Rückgängig*). Nimmt den letzten Schritt zurück: einen ganzen Pinselstrich, ein Rechteck oder "Alles auf/zu". Bis zu 30 Schritte. Ist gerade ein Wand-Werkzeug gewählt, nimmt Strg+Z stattdessen die letzte Änderung an Wänden oder Türen zurück.
- Öffnest du eine neue Karte, ist sie wieder komplett verdeckt.

### Sicht der Figuren (zuschaltbar)

Mit **Sicht der Figuren** (Taste `F`) lichten Figuren den Nebel selbst. Anfangs ist das aus.

1. Wände und Türen müssen auf der Karte sein (Baukasten-Karten bringen sie mit).
2. **Echte Miniaturen:** Vorlage **Gruppe** setzen. Sie ist auf dem Tisch unsichtbar.
3. **Sicht der Figuren** einschalten.
4. Figur dorthin ziehen, wo die Gruppe steht, und loslassen. Der Nebel lichtet sich, so weit ihre **Sicht** reicht.

Beim Ziehen wird nichts aufgedeckt, erst beim Loslassen. Zieh in kleinen Schritten, sonst bleibt der Weg dazwischen verdeckt. Öffnest du eine Tür, sehen die Figuren hindurch. `Strg+Z` nimmt das letzte Aufdecken zurück. Eine Figur genau auf einer Wand oder geschlossenen Tür sieht nichts.

## Figuren, Monster, Fallen und Rätsel

In der Fläche **Figuren & Objekte** legst du alles an, was auf der Karte steht oder liegt:

| Art | Form | Gedacht für |
|---|---|---|
| Figur | rund | Helden, NSCs |
| Monster | achteckig | Gegner |
| Falle | Dreieck mit "!" | Fallgruben, Druckplatten, Runen |
| Rätsel | Raute mit "?" | Hebel, sprechende Statuen, Geheimtüren |

1. **Art** wählen. MapCaster übernimmt gleich die erste passende **Vorlage**.
2. **Vorlage** wählen, z. B. "Oger 1" oder "Fallgrube". Name, Größe, Farbe, Notizen und "Versteckt setzen" werden ausgefüllt. Mit **(frei)** füllst du alles selbst aus.
3. Bei Bedarf anpassen. **Notizen** sind nur für dich (Schwierigkeit, Lösung, wer den Schlüssel hat). Die Spieler sehen sie nie.
4. **Setzen** (oder Enter im Namensfeld). Das Objekt erscheint in der Mitte dessen, was der Beamer zeigt, oder auf dem nächsten freien Feld daneben, falls dort schon etwas steht. Der Name zählt gleich weiter: nach "Goblin 1" steht "Goblin 2" bereit.
5. **Verschieben:** im DM-Fenster mit der linken Maustaste ziehen. Ist das Raster eingeblendet, rastet es beim Loslassen im Feld ein (große Objekte auf den Linien).
6. **Auswählen:** Objekt anklicken. Darunter stehen dann seine Notizen, und du kannst:
   - **Vor Spielern verstecken** (Taste H): Die Spieler sehen es nicht, du siehst es blass und gestrichelt. Fallen und Rätsel werden von Anfang an versteckt gesetzt. Haben die Spieler eine Falle entdeckt, schaltest du sie hier sichtbar.
   - **Ändern …** (Taste F2): Name, Größe und Farbe ändern.
   - **Zustände …** (Taste C): vergiftet, liegend, tot … Die Spieler sehen sie als Abzeichen an der Figur, tote Figuren sind durchgestrichen.
   - **Notizen …**: Notizen des Objekts ändern.
   - **Entfernen** (Entf): von der Karte nehmen.

**Eigene Vorlagen:** Werte einstellen und **Als Vorlage** klicken. Die Vorlage steht danach mit ★ in der Liste, auch nach einem Neustart. Gibt es schon eine eigene Vorlage mit gleichem Namen und gleicher Art, wird sie ersetzt. **Vorlage löschen** entfernt die gewählte eigene Vorlage. Die eingebauten bleiben.

Gut zu wissen:

- Auf dem Tisch steht in Figuren und Monstern der Anfangsbuchstabe und die Nummer ("G3" für "Goblin 3"). So unterscheiden die Spieler gleiche Gegner.
- Objekte im Nebel sehen die Spieler nicht. Du siehst sie immer.
- Die Größe folgt dem Raster: Ein mittelgroßes Objekt ist genau ein Feld groß, im echten Maßstab also 1 Zoll, wie eine Miniatur.
- Objekte werden mit der Szene gesichert, samt Notizen. Eine neue Karte fängt ohne Objekte an.
- Die Werte in den eingebauten Vorlagen (SG 15 usw.) sind Vorschläge in der üblichen D&D-Größenordnung. Pass sie an deine Gruppe an.

## Kampf-Werkzeuge (zuschaltbar)

**Ansicht → Kampf-Werkzeuge** blendet die Fläche **Kampf** ein:

- **Messen** (Taste `A`): von Feld zu Feld ziehen. Die Entfernung steht in Feldern, Fuß und Metern da, auch auf dem Tisch. Schräg zählt wie gerade (übliche D&D-5e-Regel).
- **Kreis** (Taste `K`), **Kegel**, **Linie**, **Würfel**: vom Ursprung aus ziehen. Die Fläche bleibt liegen, bis du sie wegnimmst (**Letzte weg**, **Alle weg** oder `Strg+Z`).

Flächen liegen auf dem Tisch unter dem Nebel und verraten nichts. Sie werden nicht mit der Szene gesichert.

## Wände

Wandlinien sieht nur der DM (pink). Sie sind die Grundlage für Sicht und Licht, die in einer der nächsten Versionen kommen.

**Türen sehen auch die Spieler** (außer im Nebel): geschlossen als Holztür, offen mit aufgeschwenktem Türblatt, verschlossen mit goldenem Schloss. So wissen sie, dass sie einen Schlüssel oder eine Lösung brauchen. Im DM-Fenster sind geschlossene Türen orange, offene grün mit Türblatt und Bogen.

- **Beispielkarte und Baukasten-Karten** ("Auf den Tisch") bringen ihre Wände und Türen automatisch mit. Eine Tür über einen zwei Felder breiten Gang ist dabei eine Tür. Im Kartenbild selbst sind keine Türen gemalt, die zeichnet MapCaster darüber. Beim Export als PNG aus dem Baukasten sind sie im Bild.
- **Bildkarten** zeichnest du selbst nach:
  1. **Wand ziehen** (Taste W) wählen.
  2. Mit gedrückter linker Maustaste eine Linie ziehen. Ist das Raster eingeblendet, rasten die Enden an den Linienkreuzungen ein.
  3. **Rückgängig** (oder Strg+Z, solange ein Wand-Werkzeug gewählt ist) nimmt die letzte Änderung zurück (Zeichnen, Löschen, Tür, Schloss, bis zu 30 Schritte), **Wand löschen** (Taste E) entfernt die Wand, die du anklickst.
  4. **Tür ziehen** (Taste D): mit gedrückter linker Maustaste entlang der Wand ziehen. Die Tür rastet in die Wand ein, die Wand bekommt dort eine Lücke. Beides zusammen ist ein Schritt für **Rückgängig**.
- **Tür auf/zu** (Taste T): Tür anklicken öffnet sie, nochmal klicken schließt sie. Eine verschlossene Tür wird beim Öffnen aufgeschlossen.
- **Schloss** (Taste L): Tür anklicken verschließt sie (eine offene Tür geht dabei zu), nochmal klicken schließt sie auf.
- Später lassen offene Türen Licht und Sicht durch, geschlossene nicht.
- **Geheimtür** (Taste S): Tür anklicken macht sie geheim, nochmal klicken wieder normal. Die Spieler sehen sie nicht, du siehst sie lila gestrichelt. Öffnest du sie mit **Tür auf/zu**, erscheint sie auf dem Tisch. Auf Baukasten-Karten ist an der Stelle der Durchgang im Bild zu sehen, dort verrät sich eine Geheimtür also selbst. Am besten passen sie auf Bildkarten, auf denen eine durchgehende Wand gemalt ist.
- Solange ein Wand-Werkzeug aktiv ist, malst du keinen Nebel und verschiebst keine Figuren. Nochmal auf das Werkzeug klicken (oder ein Nebel-Werkzeug wählen) schaltet es ab.
- **Wände anzeigen** blendet sie im DM-Fenster aus, ohne sie zu löschen.
- Wände werden mit der Szene gesichert.

## Raster und echte 1-Zoll-Felder

Damit eine Miniatur genau auf ein Feld passt, muss ein Feld auf dem Tisch 2,54 cm (1 Zoll) groß sein. Dafür gibt es darunter die Fläche **Raster**. Unter den Knöpfen steht, ob und wie der Beamer kalibriert ist.

### 1. Beamer kalibrieren (einmal pro Aufbau)

1. Beamer so hinstellen, wie er beim Spielen steht, und scharf stellen.
2. **Beamer kalibrieren** anklicken. Der Beamer zeigt eine weiße Linie mit zwei Endstrichen.
3. Die Linie mit einem Lineal oder Maßband **von Endstrich zu Endstrich** messen.
4. Die Länge in **Zentimetern** eintragen, z. B. `62,5`, und mit OK bestätigen.

MapCaster merkt sich das. Neu kalibrieren musst du nur, wenn sich etwas am Aufbau ändert: Beamer verschoben, gezoomt, höher oder tiefer gestellt, anderer Tisch, oder die Windows-Anzeigeskalierung geändert.

### 2. Raster der Karte einstellen

1. **Raster anzeigen** anklicken (Taste `G`). Über der Karte erscheinen Linien.
2. Bei **Feldgröße** eintragen, wie viele Pixel ein Feld auf dem Kartenbild hat. Das steht oft beim Download der Karte dabei (z. B. 70 px oder 140 px). Sonst so lange ändern, bis die Linien auf den Feldern der Karte liegen.
3. Bei **Versatz x** und **y** das Raster verschieben, bis es genau auf den Linien der Karte sitzt.

In die Felder tippen und mit Enter bestätigen. Danach wirken die Tasten `1` bis `4` wieder für den Nebel.

### 3. Echter Maßstab

1. **Echter Maßstab** anklicken (Taste `M`). Das geht erst nach der Kalibrierung.
2. Jetzt ist ein Feld auf dem Tisch 1 Zoll groß. Die Karte ist dafür meist zu groß, der Beamer zeigt nur einen **Ausschnitt**.
3. Im MapCaster-Fenster zeigt ein **blauer Rahmen**, was gerade auf dem Tisch zu sehen ist.
4. Mit **gedrückter rechter Maustaste** ziehst du den Ausschnitt dorthin, wo die Gruppe gerade ist.

Zum Prüfen: eine Miniatur auf ein Feld stellen, sie sollte genau hineinpassen. Wenn nicht, nachmessen und neu kalibrieren.

## Was der Tisch zeigt

Die Fläche **Tisch** steht ganz oben in der Seitenleiste:

- **Überblick** (Taste `U`): Der Tisch zeigt die ganze Karte, z. B. wenn die Gruppe wissen will, wo sie ist. Der Nebel bleibt, Unentdecktes also schwarz. Im echten Maßstab zeigt ein Rahmen den Ausschnitt, in dem ihr gerade spielt. Nochmal drücken: zurück.
- **Schwarz** (Taste `B`): Der Tisch ist sofort dunkel. Nochmal drücken: zurück.
- **Helligkeit**: dunkelt das Bild ab.

### Fernseher im Tisch

Ein Fernseher funktioniert wie ein Beamer. Sitzt die Gruppe auf der anderen Seite, dreht **Beamer → Bild drehen** das Bild um 90, 180 oder 270 Grad.

MapCaster merkt sich Kalibrierung, Drehung und Helligkeit **für jedes Gerät einzeln**. Jedes Gerät kalibrierst du einmal. Änderst du Auflösung oder Windows-Skalierung, zählt es als neues Gerät.

## Karte im DM-Fenster vergrößern

- **Mausrad** über der Karte: vergrößern und verkleinern, genau dort, wo die Maus steht. Auch mit `Strg` und `+` oder `-`.
- **Verschieben:** mit gedrückter **mittlerer** Maustaste ziehen. Am Touchpad: `Strg` halten und mit der rechten Taste ziehen.
- **Ganze Karte:** `Strg` + `0` oder **Ansicht → Ganze Karte**.

Das ändert nur deine Ansicht, nicht das Bild auf dem Tisch.

## Szenen speichern und weitermachen

Eine **Szene** ist der Stand einer Karte am Tisch: welche Karte, was aufgedeckt ist, Figuren, Wände, Raster und Ausschnitt.

- **Automatisch gesichert:** MapCaster sichert den Stand ein paar Sekunden nach jeder Änderung und beim Beenden. Stürzt etwas ab oder schließt du aus Versehen, geht höchstens das Letzte verloren.
- **Weitermachen:** Beim nächsten Start fragt MapCaster: *Mit der letzten Sitzung weitermachen?* Bei **Ja** ist alles wieder wie vorher. Später geht das auch über **Datei → Letzte Sitzung fortsetzen**. Bei **Nein** hebt MapCaster die Sitzung auf: **Datei → Abgelehnte Sitzung öffnen**.
- **Eigene Szenen:** **Datei → Szene speichern …** (Strg+S) legt eine `.mcscene`-Datei an, z. B. eine pro Begegnung. **Datei → Szene öffnen …** (Strg+Umschalt+O) lädt sie wieder.

Gut zu wissen:

- Die Szene merkt sich, wo die Karte liegt. Lege Szene und Karte am besten in denselben Ordner, dann kannst du den Ordner auch verschieben oder auf einen anderen Rechner kopieren.
- Karten aus dem Baukasten ("Auf den Tisch") werden beim Speichern als `<Szenenname>-karte.png` neben die Szene kopiert.
- Hast du das Kartenbild inzwischen verändert (andere Größe), kommen Raster und Ausschnitt zurück, der Nebel ist aber wieder ganz zu. MapCaster sagt dir das.
- Die Beamer-Kalibrierung gehört zum Beamer, nicht zur Szene. Sie bleibt, egal welche Szene du öffnest.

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

Klappt ein Update nicht, bleibt MapCaster offen und zeigt eine Fehlermeldung, oder die alte Version startet wieder. Es geht nichts verloren. Was passiert ist, steht in `update.log` im Ordner `%TEMP%\mapcaster-update-…` (in die Adresszeile des Explorers `%TEMP%` eingeben).

### Leistungstest

Später kommen Licht, Schatten und Animationen. Ob dein Rechner das flüssig schafft, misst MapCaster selbst:

1. Im MapCaster-Ordner in die Adresszeile des Explorers `cmd` tippen, Enter.
2. Eingeben: `MapCaster.exe --leistungstest`, Enter.
3. Etwa eine halbe Minute warten. Es öffnet sich kein Spielfenster, nur ein Fortschrittsbalken.
4. Am Ende zeigt MapCaster, wo das Ergebnis liegt (`leistungstest.txt` im Log-Ordner). Unter **Details einblenden** steht es auch direkt. Für jede Auflösung steht dort "ok" oder "ZU LANGSAM".

Am aussagekräftigsten ist der Test mit angeschlossenem Beamer, dann misst MapCaster auch dessen Auflösung.

### Update ohne Internet

Hat der Rechner am Spieltisch kein Internet, lade die ZIP woanders herunter (z. B. auf einen USB-Stick). Dann im MapCaster-Ordner eine Eingabeaufforderung öffnen (in die Adresszeile des Explorers `cmd` tippen) und eingeben:

```
MapCaster.exe --install-update "D:\MapCaster-0.6.0-windows.zip"
```

Den Pfad ersetzt du durch den Ort deiner ZIP. MapCaster spielt das Update ein und startet neu. Schließe MapCaster vorher: Läuft es noch, bricht der Befehl mit Exit-Code 3 ab.

## Wenn das Bild auf dem falschen Bildschirm landet

MapCaster nimmt automatisch den Bildschirm, der nicht dein Hauptbildschirm ist. Hast du mehrere Monitore, wähle den Beamer unter **Beamer → Bildschirm**. Die Wahl wird gespeichert, **Automatisch** hebt sie wieder auf.

Beamer vergessen oder Kabel gewackelt? Steck ihn einfach an: Das Beamer-Fenster zieht von selbst um. Ist das Beamer-Fenster weg (z. B. nach Alt+F4), holt **Beamer → Beamer-Fenster zeigen** (Taste `F9`) es zurück.

Jedes Gerät hat seine eigene Kalibrierung. Ein neues Gerät musst du einmal kalibrieren, vorher gibt es dort keinen echten Maßstab.

Ist die Datei `settings.json` kaputt (z. B. Tippfehler beim Bearbeiten), startet MapCaster mit den Standardwerten und hebt die kaputte Datei als `settings.json.kaputt` im selben Ordner auf. Dort kannst du deine Einträge nachschauen und den Fehler korrigieren.

Ist der eingetragene Beamer gerade nicht angeschlossen, nimmt MapCaster wieder automatisch einen Bildschirm.

## Kommt später

Beamer-Entzerrung über die vier Ecken (wenn der Beamer schräg steht) mit gespeicherten Profilen pro Tisch, Licht und Sicht (Fackeln, Figuren sehen nur, was nicht hinter Wänden liegt) und Animationen.
