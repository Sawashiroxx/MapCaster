"""Gitter für die 4-Ecken-Entzerrung."""

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from mapcaster.domain.keystone import Keystone
from mapcaster.ui.warp import paint_warped

LINE_COLOR = QColor("white")
BORDER_WIDTH = 6
LINE_WIDTH = 2
COLUMNS = 8
ROWS = 6


class KeystonePattern(QWidget):
    """Weißes Gitter mit dickem Rand auf Schwarz, entzerrt gezeichnet."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Startet ohne Entzerrung."""
        super().__init__(parent)
        self._keystone = Keystone()

    def set_keystone(self, keystone: Keystone) -> None:
        """Lage der Ecken."""
        self._keystone = keystone
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeichnet Gitter und Rand."""
        paint_warped(self, self._keystone, self._paint)

    def _paint(self, painter: QPainter) -> None:
        painter.fillRect(self.rect(), QColor("black"))
        width, height = self.width(), self.height()
        painter.setPen(QPen(LINE_COLOR, LINE_WIDTH))
        for column in range(1, COLUMNS):
            x = width * column / COLUMNS
            painter.drawLine(QPointF(x, 0), QPointF(x, height))
        for row in range(1, ROWS):
            y = height * row / ROWS
            painter.drawLine(QPointF(0, y), QPointF(width, y))
        painter.setPen(QPen(LINE_COLOR, BORDER_WIDTH))
        half = BORDER_WIDTH / 2
        painter.drawRect(QRectF(half, half, width - BORDER_WIDTH, height - BORDER_WIDTH))
