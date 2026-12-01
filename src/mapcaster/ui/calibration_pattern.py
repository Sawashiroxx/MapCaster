"""Kalibrierbild für den Beamer: eine waagrechte Linie bekannter Länge.

Der DM misst die Linie auf dem Tisch mit dem Lineal. Aus Pixeln und
Zentimetern ergibt sich, wie viele Beamerpixel 1 Zoll sind.
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from mapcaster.domain.keystone import Keystone
from mapcaster.ui.warp import paint_warped

LINE_COLOR = QColor("white")
LINE_WIDTH = 4
TICK_HEIGHT = 40
# Linie über 80 % der Breite: lang genug für eine genaue Messung,
# mit Rand, damit die Enden sicher auf dem Tisch landen.
LINE_FRACTION = 0.8
HINT_TEXT = "Diese Linie von Ende zu Ende messen"


class CalibrationPattern(QWidget):
    """Schwarzer Hintergrund mit weißer Messlinie und Endstrichen."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Startet ohne Linie."""
        super().__init__(parent)
        self._line_px = 0
        self._keystone = Keystone()

    def set_keystone(self, keystone: Keystone) -> None:
        """Entzerrt die Linie wie die Karte, sonst stimmte die Messung nicht."""
        self._keystone = keystone
        self.update()

    @property
    def line_px(self) -> int:
        """Länge der gezeichneten Linie in Pixeln (0 = keine)."""
        return self._line_px

    def start(self) -> int:
        """Legt die Linienlänge passend zur aktuellen Breite fest.

        Die Länge bleibt danach fest, auch wenn sich das Fenster ändert,
        damit die Messung zur Zahl passt.

        Returns:
            Die Linienlänge in Pixeln.
        """
        self._line_px = round(self.width() * LINE_FRACTION)
        self.update()
        return self._line_px

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeichnet Linie, Endstriche und Hinweis mittig."""
        paint_warped(self, self._keystone, self._paint)

    def _paint(self, painter: QPainter) -> None:
        painter.fillRect(self.rect(), QColor("black"))
        if self._line_px > 0:
            left = (self.width() - self._line_px) / 2
            right = left + self._line_px
            middle = self.height() / 2
            # Flache Enden, damit die Linie genau ``line_px`` lang ist.
            pen = QPen(LINE_COLOR, LINE_WIDTH, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(left, middle), QPointF(right, middle))
            half_tick = TICK_HEIGHT / 2
            painter.drawLine(QPointF(left, middle - half_tick), QPointF(left, middle + half_tick))
            painter.drawLine(QPointF(right, middle - half_tick), QPointF(right, middle + half_tick))
            font = QFont()
            font.setPointSize(20)
            painter.setFont(font)
            text_area = QRectF(0, middle - 3 * TICK_HEIGHT, self.width(), TICK_HEIGHT * 1.5)
            painter.drawText(text_area, Qt.AlignmentFlag.AlignCenter, HINT_TEXT)
