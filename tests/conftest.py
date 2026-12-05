"""Gemeinsame Einstellungen für alle Tests."""

import os

# Bildtests rechnen mit einem Bildpunkt je Fensterpixel. Bei Windows-Skalierung
# (z. B. 125 %) hätte das Bild mehr Pixel als das Fenster, und Farbproben
# lägen daneben. Muss vor der ersten QApplication gesetzt sein.
# Fest, nicht nur als Vorgabe: Auch eine gesetzte Umgebung soll die Proben nicht verschieben.
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
os.environ.pop("QT_SCALE_FACTOR", None)
