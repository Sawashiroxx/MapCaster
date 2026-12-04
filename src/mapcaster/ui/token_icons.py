"""Kleine Bilder in Fallen und Rätseln: Grube, Pfeile, Schloss ...

Gezeichnet statt geladen: Sie bleiben bei jeder Größe scharf, und es gibt
keine Bilddateien, die fehlen könnten. Alle passen in den Innenkreis des
Dreiecks (halber Radius), damit sie auch in der kleinsten Form nicht überstehen.
"""

import math
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen

from mapcaster.domain.token import Token, TokenIcon, TokenKind

# Halbe Bildgröße relativ zum Radius des Objekts.
ICON_SCALE = 0.4
# Strichstärke relativ zur halben Bildgröße.
STROKE = 0.2
GEAR_TEETH = 8
# Im Dreieck ist unten mehr Platz als oben: Bild etwas tiefer setzen.
TRIANGLE_DROP = 0.12


def icon_center(token: Token, radius: float) -> QPointF:
    """Mitte des Bilds: bei Fallen (Dreieck) etwas unter der Mitte des Objekts."""
    drop = radius * TRIANGLE_DROP if token.kind is TokenKind.TRAP else 0.0
    return QPointF(token.x, token.y + drop)


def paint_icon(
    painter: QPainter, icon: TokenIcon, center: QPointF, radius: float, color: QColor
) -> None:
    """Zeichnet ein Bild mittig in ein Objekt mit diesem Radius."""
    draw = _PAINTERS.get(icon)
    if draw is None:
        return
    h = radius * ICON_SCALE
    painter.save()
    pen = QPen(color, max(1.0, h * STROKE))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.translate(center)
    draw(painter, h, QBrush(color))
    painter.restore()


def _pit(p: QPainter, h: float, fill: QBrush) -> None:
    p.drawEllipse(QPointF(0, 0), h, h * 0.55)
    p.setBrush(fill)
    p.drawEllipse(QPointF(0, h * 0.1), h * 0.5, h * 0.25)


def _arrows(p: QPainter, h: float, _fill: QBrush) -> None:
    for y in (-h * 0.45, h * 0.45):
        p.drawLine(QPointF(-h, y), QPointF(h, y))
        p.drawLine(QPointF(h, y), QPointF(h * 0.55, y - h * 0.35))
        p.drawLine(QPointF(h, y), QPointF(h * 0.55, y + h * 0.35))


def _net(p: QPainter, h: float, _fill: QBrush) -> None:
    side = h * 0.85
    for step in (-1.0, 0.0, 1.0):
        offset = side * step * 0.8
        p.drawLine(QPointF(offset, -side), QPointF(offset, side))
        p.drawLine(QPointF(-side, offset), QPointF(side, offset))


def _fire(p: QPainter, h: float, fill: QBrush) -> None:
    # Hauptflamme mit Spitze oben, links eine zweite Zunge: sonst sieht es aus wie ein Tropfen.
    flame = QPainterPath(QPointF(h * 0.1, -h))
    flame.cubicTo(
        QPointF(h * 0.25, -h * 0.4), QPointF(h * 0.9, -h * 0.2), QPointF(h * 0.75, h * 0.4)
    )
    flame.cubicTo(QPointF(h * 0.6, h), QPointF(-h * 0.6, h), QPointF(-h * 0.75, h * 0.4))
    flame.cubicTo(
        QPointF(-h * 0.85, -h * 0.05), QPointF(-h * 0.6, -h * 0.35), QPointF(-h * 0.5, -h * 0.6)
    )
    flame.cubicTo(QPointF(-h * 0.35, -h * 0.25), QPointF(-h * 0.1, -h * 0.35), QPointF(h * 0.1, -h))
    p.setBrush(fill)
    p.drawPath(flame)


def _rocks(p: QPainter, h: float, fill: QBrush) -> None:
    p.drawLine(QPointF(-h * 0.55, -h * 0.9), QPointF(h * 0.55, -h * 0.9))  # Decke
    p.setBrush(fill)
    for x, y, size in (
        (-h * 0.45, -h * 0.2, 0.4),
        (h * 0.35, -h * 0.05, 0.45),
        (-h * 0.05, h * 0.6, 0.45),
    ):
        side = h * size
        p.drawRect(QRectF(x - side / 2, y - side / 2, side, side))


def _lever(p: QPainter, h: float, fill: QBrush) -> None:
    p.drawLine(QPointF(-h * 0.8, h * 0.7), QPointF(h * 0.8, h * 0.7))
    top = QPointF(h * 0.55, -h * 0.7)
    p.drawLine(QPointF(0, h * 0.7), top)
    p.setBrush(fill)
    p.drawEllipse(top, h * 0.25, h * 0.25)


def _face(p: QPainter, h: float, fill: QBrush) -> None:
    p.drawEllipse(QPointF(0, 0), h * 0.9, h * 0.9)
    p.setBrush(fill)
    for x in (-h * 0.35, h * 0.35):
        p.drawEllipse(QPointF(x, -h * 0.2), h * 0.1, h * 0.1)
    p.drawLine(QPointF(-h * 0.35, h * 0.4), QPointF(h * 0.35, h * 0.4))


def _lock(p: QPainter, h: float, fill: QBrush) -> None:
    p.drawArc(QRectF(-h * 0.45, -h, h * 0.9, h * 1.1), 0, 180 * 16)
    p.drawLine(QPointF(-h * 0.45, -h * 0.45), QPointF(-h * 0.45, -h * 0.1))
    p.drawLine(QPointF(h * 0.45, -h * 0.45), QPointF(h * 0.45, -h * 0.1))
    p.setBrush(fill)
    p.drawRect(QRectF(-h * 0.75, -h * 0.1, h * 1.5, h * 1.05))


def _gear(p: QPainter, h: float, fill: QBrush) -> None:
    p.drawEllipse(QPointF(0, 0), h * 0.6, h * 0.6)
    for i in range(GEAR_TEETH):
        angle = 2 * math.pi * i / GEAR_TEETH
        dx, dy = math.cos(angle), math.sin(angle)
        p.drawLine(QPointF(dx * h * 0.6, dy * h * 0.6), QPointF(dx * h, dy * h))
    p.setBrush(fill)
    p.drawEllipse(QPointF(0, 0), h * 0.2, h * 0.2)


_PAINTERS: dict[TokenIcon, Callable[[QPainter, float, QBrush], None]] = {
    TokenIcon.PIT: _pit,
    TokenIcon.ARROWS: _arrows,
    TokenIcon.NET: _net,
    TokenIcon.FIRE: _fire,
    TokenIcon.ROCKS: _rocks,
    TokenIcon.LEVER: _lever,
    TokenIcon.FACE: _face,
    TokenIcon.LOCK: _lock,
    TokenIcon.GEAR: _gear,
}
