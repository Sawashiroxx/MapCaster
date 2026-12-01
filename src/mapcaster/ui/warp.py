"""Bild für den Tisch entzerrt zeichnen (4-Ecken-Entzerrung)."""

from collections.abc import Callable

from PySide6.QtCore import QPointF, QSize
from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF, QTransform
from PySide6.QtWidgets import QWidget

from mapcaster.domain.keystone import Keystone


def warp_transform(size: QSize, keystone: Keystone) -> QTransform:
    """Abbildung vom unverzerrten Bild auf die verschobenen Ecken."""
    width, height = size.width(), size.height()
    source = QPolygonF(
        [QPointF(0, 0), QPointF(width, 0), QPointF(width, height), QPointF(0, height)]
    )
    target = QPolygonF([QPointF(x * width, y * height) for x, y in keystone.corners])
    transform = QTransform()
    # Scheitert nie: Keystone lässt nur gewölbte Vierecke zu.
    QTransform.quadToQuad(source, target, transform)
    return transform


def paint_warped(widget: QWidget, keystone: Keystone, paint: Callable[[QPainter], None]) -> None:
    """Zeichnet den Inhalt eines Widgets, auf Wunsch entzerrt.

    Entzerrt wird das fertige Bild. So gelten Nebel und Kartenrand genau wie
    ohne Entzerrung, und nichts Verdecktes kann durchscheinen.

    Args:
        widget: Wohin gezeichnet wird.
        keystone: Lage der Ecken.
        paint: Zeichnet den Inhalt mit dem übergebenen Painter.
    """
    if not keystone.is_active:
        painter = QPainter(widget)
        paint(painter)
        painter.end()
        return
    ratio = widget.devicePixelRatioF()
    image = QImage(widget.size() * ratio, QImage.Format.Format_RGB32)
    image.setDevicePixelRatio(ratio)
    image.fill(QColor("black"))
    content = QPainter(image)
    paint(content)
    content.end()
    painter = QPainter(widget)
    painter.fillRect(widget.rect(), QColor("black"))
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, on=True)
    painter.setTransform(warp_transform(widget.size(), keystone))
    painter.drawImage(QPointF(0, 0), image)
    painter.end()
