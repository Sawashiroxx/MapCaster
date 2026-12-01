"""Dunkelheit mit Lichtschein als Qt-Bild."""

from collections.abc import Iterable

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPolygonF, QRadialGradient

from mapcaster.application.lighting import Light

# Längere Seite des Bilds. Licht ist weich, mehr sähe man nicht.
MAX_SIDE = 1024
OPAQUE = 255
FULL_PERCENT = 100
# Bis zu diesem Anteil des Radius ist es ganz hell, danach wird es dunkler.
BRIGHT_SHARE = 0.5


def darkness_image(map_size: tuple[int, int], darkness: int, lights: Iterable[Light]) -> QImage:
    """Bild, das die Karte abdunkelt und um Lichter herum frei lässt.

    Args:
        map_size: Breite und Höhe der Karte in Pixeln.
        darkness: Dunkelheit in Prozent (100 = schwarz).
        lights: Lichtquellen in Kartenpixeln.

    Returns:
        Schwarz mit Deckkraft, kleiner als die Karte (wird beim Zeichnen gestreckt).
    """
    scale = min(1.0, MAX_SIDE / max(map_size))
    size = [max(1, round(side * scale)) for side in map_size]
    image = QImage(size[0], size[1], QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor(0, 0, 0, round(darkness * OPAQUE / FULL_PERCENT)))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, on=True)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.scale(size[0] / map_size[0], size[1] / map_size[1])
    for light in lights:
        gradient = QRadialGradient(QPointF(light.x, light.y), light.radius)
        gradient.setColorAt(0, QColor(0, 0, 0, OPAQUE))
        gradient.setColorAt(BRIGHT_SHARE, QColor(0, 0, 0, OPAQUE))
        gradient.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(gradient))
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in light.outline]))
    painter.end()
    return image
