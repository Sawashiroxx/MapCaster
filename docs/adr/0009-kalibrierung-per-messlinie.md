# ADR 0009: 1-Zoll-Kalibrierung über eine gemessene Linie

- **Status:** angenommen, ergänzt durch [ADR 0012](0012-werte-je-tisch-geraet.md) (Werte je Gerät)
- **Datum:** 30.11.2026

## Kontext

Ein Rasterfeld soll auf dem Tisch genau 1 Zoll (2,54 cm) groß sein. Wie groß ein Beamerpixel auf dem Tisch ist, hängt von Abstand, Zoom und Beamer ab. Das kann die Software nicht wissen, es muss gemessen werden.

## Entscheidung

- Der Beamer zeigt eine waagrechte Linie über 80 % seiner Breite. Der DM misst sie mit dem Lineal und gibt die Länge in Zentimetern ein.
- Ergebnis: Beamerpixel pro Zoll = Linienlänge in Pixeln ÷ (cm ÷ 2,54). Gespeichert als `beamer_pixels_per_inch` in `settings.json`. Werte außerhalb von 5 bis 2000 werden als Messfehler abgelehnt.
- Echter Maßstab: Maßstab = Beamerpixel pro Zoll ÷ Kartenpixel pro Feld. Der Beamer zeigt dann einen Ausschnitt um einen Kartenpunkt, den der DM verschiebt.
- Gerechnet wird in Qts geräteunabhängigen Pixeln, also in denselben Einheiten, in denen auch die Karte gezeichnet wird.

## Begründung

- Eine lange Linie ist genauer als ein kleines Quadrat: 1 mm Messfehler auf 60 cm sind unter 0,2 %.
- Bildschirmangaben (Diagonale, DPI des Betriebssystems) helfen nicht: Beim Beamer hängt die Größe auf dem Tisch nur vom Aufbau ab.
- Nur eine Zahl einzugeben ist am Spieltisch schnell erledigt.

## Folgen

- Steht der Beamer schräg, ist der Maßstab nicht überall gleich. Das löst erst die geplante 4-Ecken-Entzerrung; bis dahin gilt die Messung entlang der Linie in der Bildmitte.
- Wird die Windows-Anzeigeskalierung geändert, stimmt die Kalibrierung nicht mehr und muss wiederholt werden.
- Es gibt vorerst nur eine Kalibrierung. Profile pro Tisch kommen mit der 4-Ecken-Kalibrierung.
