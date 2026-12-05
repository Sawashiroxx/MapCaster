"""Gemeinsame Einstellungen für alle Tests."""

import os

# Bildtests rechnen mit einem Bildpunkt je Fensterpixel. Bei Windows-Skalierung
# (z. B. 125 %) hätte das Bild mehr Pixel als das Fenster, und Farbproben
# lägen daneben. Muss vor der ersten QApplication gesetzt sein.
os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")
