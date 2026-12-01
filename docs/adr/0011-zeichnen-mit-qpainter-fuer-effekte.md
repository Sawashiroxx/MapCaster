# ADR 0011: Licht, Schatten und Animationen vorerst mit QPainter

- **Status:** angenommen (vorläufig, wird mit Messungen auf dem Spieltisch-Rechner überprüft)
- **Datum:** 01.12.2026

## Kontext

Als Nächstes kommen Effekte, die sich bewegen: Lichtschein von Fackeln und Figuren mit Schatten an Wänden, flackerndes Licht, animiertes Wasser. Bisher zeichnet MapCaster mit `QPainter` auf dem Prozessor. Für stehende Bilder reicht das. Offen war, ob es auch für 30 Bilder pro Sekunde mit Effekten reicht oder ob vorher auf Grafikkarten-Zeichnen umgebaut werden muss (Qt Quick mit Shadern).

Ein Umbau betrifft nur die Darstellung, nicht Domäne und Anwendung, ist aber aufwendig. Ihn zu spät zu machen, hieße Effekte doppelt zu bauen.

## Messung

Messung: `MapCaster.exe --leistungstest` (Code: `src/mapcaster/benchmark.py`, anfangs als Skript unter `packaging/`). Sie zeichnet die Beispielkarte (2500 x 1800 px) mit Nebel und prototypischen Effekten: 10 Lichter als weiche Verläufe auf einer Dunkelheitsebene, Schatten über Sichtpolygone aus den 34 Wänden der Beispielkarte, 30 animierte Wasser-Lichtflecken. Je 30 Bilder nach einem Aufwärmlauf.

Gemessen auf einem Cloud-Server mit 2 Kernen (Intel Xeon), **ohne Grafikkarte**, zwei Durchläufe:

| Beamer-Auflösung | Karte + Nebel | + 10 Lichter mit Schatten | + Wasser-Animation |
|---|---|---|---|
| 1920 x 1080 | 5–8 ms | 10–12 ms (90 %: bis 17 ms) | 9–13 ms (90 %: bis 21 ms) |
| 3840 x 2160 | 11–12 ms | 37–48 ms | 43–50 ms (90 %: bis 61 ms) |

Sichtpolygone für 10 Lichter in reinem Python: im ersten Prototyp 19 ms, mit der echten Sichtberechnung (`domain/visibility.py`, nur Wände in Reichweite) 3 ms. Sie ändern sich nur, wenn sich eine Lichtquelle bewegt, nicht in jedem Bild.

Ein Grafikkarten-Prototyp ließ sich hier nicht sinnvoll messen: Der Server hat keine Grafikkarte, OpenGL liefe nur per Software-Emulation.

## Entscheidung

- Effekte werden **vorerst mit QPainter** gebaut, kein Umbau auf Qt Quick.
- Ziel sind **30 Bilder pro Sekunde** (33 ms pro Bild) für Animationen, nicht 60. Für Wasser und Flackern reicht das.
- Sichtpolygone werden **nur bei Änderungen** berechnet (Figur oder Licht bewegt, Tür geöffnet) und zwischengespeichert.
- Die Effekte bekommen eine **Ein/Aus-Einstellung**, damit schwache Rechner ohne sie laufen.

## Begründung

- Bei Full-HD, der üblichen Auflösung von Heimkino-Beamern, liegt selbst der langsamste Fall (90 %: 21 ms) im Budget von 33 ms. Und das auf einem schwachen Server mit 2 Kernen.
- Ein Umbau auf Qt Quick hätte die ganze Darstellung (Karte, Raster, Nebel, Figuren, Wände, Kalibrierung) betroffen, ohne dass es für Full-HD nötig ist.
- Domäne und Anwendung (Sichtberechnung, Lichtquellen) sind von der Zeichentechnik unabhängig. Ein späterer Umbau ersetzt nur `ui/`.

## Folgen

- **Nachtrag 0.11.1:** Der Nebel wird auf dem Tisch zweimal gezeichnet (Spoiler-Schutz). Gemessen bei Full-HD 16 bis 24 ms statt 11 bis 13 ms je Bild. Das schmälert das Budget und gehört in die Messung auf dem echten Rechner.
- **Nachtrag 0.16.0:** Licht und Schatten sind stehend umgesetzt und werden nur bei Änderungen gemalt, das 33-ms-Ziel gilt dafür nicht. Leistungstest ohne Anzeige auf einem Windows-11-Laptop mit 8 Kernen: Full-HD mit 10 Lichtern und Schatten im Median 21,8 ms (90 %: 22,6 ms), 4K 68,7 ms (90 %: 75,3 ms). Karte und Nebel allein lagen bei Full-HD im 90-%-Wert mit 36 ms einmal über dem Ziel, die Messung streut also. Vor den Animationen auf dem Spieltisch-Rechner wiederholen.
- **4K-Beamer reichen so nicht** (37–50 ms, also 20–27 Bilder pro Sekunde). Bei 4K: Effekte in halber Auflösung berechnen und hochskalieren, oder doch Umbau auf Qt Quick.
- **Überprüfen auf dem echten Rechner:** Die Zahlen stammen nicht vom Spieltisch-Laptop. Bevor Effekte gebaut werden, läuft `MapCaster.exe --leistungstest` dort. Liegt Full-HD mit Schatten und Wasser im 90-%-Wert über 33 ms, wird diese Entscheidung neu getroffen.
- Wenn Effekte zu viel Prozessorzeit kosten, leiden andere Dinge (Pinsel, Ziehen der Figuren). Die Animation läuft deshalb mit einem Takt (`QTimer`), nicht so schnell wie möglich.
