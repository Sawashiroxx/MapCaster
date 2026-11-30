# ADR 0006: Themes per Qt-Stylesheet auf Fusion

- **Status:** angenommen
- **Datum:** 30.11.2026

## Kontext

Die Oberfläche soll modern und dunkel im D&D-Stil aussehen, mit mehreren auswählbaren Themes. Das Beamer-Bild muss davon unberührt schwarz bleiben.

## Entscheidung

- Grundstil **Fusion** (`QApplication.setStyle("Fusion")`), einmal beim Start.
- Farben **nur per Stylesheet** (`QApplication.setStyleSheet`), erzeugt aus den Theme-Daten.
- Themes sind reine Daten in der Anwendungsschicht, ohne Qt.
- Das Beamer-Fenster bekommt ein eigenes Stylesheet mit ID-Selektor und den `paintEvent` aus der Qt-Stylesheet-Referenz (Abschnitt QWidget).

## Begründung

- Die Qt-Doku zu `QApplication.setPalette` warnt davor, die Funktion zusammen mit Stylesheets zu benutzen. Also eins von beiden. Stylesheets können mehr (Ränder, Abstände, Rundungen).
- Laut Qt-Doku nutzen manche Stile die Palette nicht für alles, wenn sie das native Aussehen des Systems verwenden. Fusion zeichnet selbst und sieht auf Windows und Linux gleich aus.
- Kontrast: Jedes Theme muss im Test die WCAG-Werte einhalten (Text mindestens 4,5:1, gedämpfter Text und Akzent mindestens 3:1).

## Folgen

- Neue Widgets müssen ins Stylesheet in `ui/theming.py` aufgenommen werden, sonst sehen sie Fusion-Standard aus.
- Ein eigenes Theme hinzufügen heißt: ein `Theme`-Eintrag in `application/themes.py`. Der Kontrasttest prüft es automatisch.
- Eigene Schriftarten (z. B. eine Fantasy-Schrift für Überschriften) sind noch nicht drin. Dafür müsste eine Schriftdatei mit passender Lizenz mitgeliefert werden.
