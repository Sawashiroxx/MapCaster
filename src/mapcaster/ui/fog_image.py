"""Nebel als Qt-Bild für die Anzeige."""

from PySide6.QtGui import QImage

from mapcaster.domain.fog import FogLayer


def fog_to_image(fog: FogLayer) -> QImage:
    """Wandelt den Nebel in ein Alpha-Bild (eine Zelle = ein Pixel).

    ``Format_Alpha8`` zeichnet Qt als Schwarz mit der Deckkraft des Werts:
    255 = verdeckt (schwarz), 0 = aufgedeckt (durchsichtig). Das passt genau
    zum Speicherformat von :class:`~mapcaster.domain.fog.FogLayer`.

    Args:
        fog: Der Nebel.

    Returns:
        Ein eigenständiges Bild (die Daten werden kopiert).
    """
    image = QImage(fog.cells, fog.columns, fog.rows, fog.columns, QImage.Format.Format_Alpha8)
    # copy(): Das Bild soll nicht auf den Python-Puffer verweisen, der wieder verschwindet.
    return image.copy()
