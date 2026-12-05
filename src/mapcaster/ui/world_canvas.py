"""Malfläche des Welt-Baukastens: Waben unter der Maus malen, radieren, füllen, benennen.

Zeigt das Bild der Weltkarte eingepasst ins Fenster und hebt die Wabe unter
der Maus hervor. Links malt, rechts radiert. Die Fläche rechnet nur
Mauspositionen in Waben um und meldet sie per Signal.
"""

import math
from enum import Enum, auto

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPaintEvent, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from mapcaster.domain.battle_map import Rect
from mapcaster.domain.hex_map import Cell, hex_at, hex_center, hex_corners
from mapcaster.domain.view_transform import ViewTransform

HOVER_COLOR = QColor("#d4a24c")
# Markierung "hat eine Szene" (nur in der Vorschau des Baukastens).
LINK_COLOR = QColor("#e0a526")


class WorldMode(Enum):
    """Was die linke Maustaste tut."""

    BRUSH = auto()
    FILL = auto()
    NAME = auto()
    LINK = auto()


class WorldCanvas(QWidget):
    """Vorschau der Weltkarte mit Maus-Malen.

    Signals:
        stroke_started: Maustaste gedrückt (ein neuer Strich beginnt).
        cell_painted: Wabe (Spalte, Zeile) mit dem Werkzeug malen.
        cell_erased: Wabe (Spalte, Zeile) radieren.
        stroke_finished: Maustaste losgelassen.
        cell_filled: Fläche ab (Spalte, Zeile) füllen, ``True`` = radieren (Meer).
        cell_named: Wabe (Spalte, Zeile) benennen.
        cell_linked: Wabe mit Szene verknüpfen, ``True`` = Verknüpfung lösen.
    """

    stroke_started = Signal()
    cell_painted = Signal(int, int)
    cell_erased = Signal(int, int)
    stroke_finished = Signal()
    cell_filled = Signal(int, int, bool)
    cell_named = Signal(int, int)
    cell_linked = Signal(int, int, bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Startet ohne Bild."""
        super().__init__(parent)
        self._image: QImage | None = None
        self._size = 1.0
        self._columns = 1
        self._rows = 1
        self._mode = WorldMode.BRUSH
        self._hover: Cell | None = None
        self._marks: tuple[Cell, ...] = ()
        self._last: QPointF | None = None
        self._last_cell: Cell | None = None
        self._button = Qt.MouseButton.NoButton
        self.setMouseTracking(True)
        self.setMinimumSize(400, 300)

    def set_image(self, image: QImage, size: float, columns: int, rows: int) -> None:
        """Zeigt ein neues Bild; ``size`` ist die Wabengröße im Bild (Pixel)."""
        self._image = image
        self._size = size
        self._columns = columns
        self._rows = rows
        self.update()

    def set_marks(self, cells: tuple[Cell, ...]) -> None:
        """Waben mit verknüpfter Szene: nur in der Vorschau markiert, nie im Bild."""
        self._marks = cells
        self.update()

    def set_mode(self, mode: WorldMode) -> None:
        """Was die Maus ab jetzt tut."""
        self._mode = mode

    def _transform(self) -> ViewTransform | None:
        if self._image is None or self.width() <= 0 or self.height() <= 0:
            return None
        area = Rect(0, 0, self.width(), self.height())
        return ViewTransform.fit(self._image.width(), self._image.height(), area)

    def cell_at(self, point: QPointF) -> Cell | None:
        """Wabe unter einem Fensterpunkt oder ``None`` außerhalb der Karte."""
        transform = self._transform()
        if transform is None:
            return None
        column, row = hex_at(*transform.to_map(point.x(), point.y()), self._size)
        if 0 <= column < self._columns and 0 <= row < self._rows:
            return column, row
        return None

    # --- Maus -------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Malen oder radieren beginnen, füllen oder benennen."""
        button = event.button()
        if button not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            super().mousePressEvent(event)
            return
        cell = self.cell_at(event.position())
        erase = button == Qt.MouseButton.RightButton
        if self._mode is WorldMode.FILL:
            if cell is not None:
                self.cell_filled.emit(*cell, erase)
            return
        if self._mode is WorldMode.LINK:
            if cell is not None:
                self.cell_linked.emit(*cell, erase)
            return
        if self._mode is WorldMode.NAME and not erase:
            if cell is not None:
                self.cell_named.emit(*cell)
            return
        self._button = button
        self._last = event.position()
        self._last_cell = None
        self.stroke_started.emit()
        self._stroke_through([event.position()])

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Hebt die Wabe unter der Maus hervor; mit Taste wird weitergemalt."""
        cell = self.cell_at(event.position())
        if cell != self._hover:
            self._hover = cell
            self.update()
        if self._button == Qt.MouseButton.NoButton:
            return
        if not event.buttons() & self._button:
            # Das Loslassen kam nicht an (z. B. Dialog dazwischen).
            self._finish()
            return
        self._stroke_through(self._points_to(event.position()))
        self._last = event.position()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Beendet den Strich."""
        if event.button() != self._button:
            super().mouseReleaseEvent(event)
            return
        self._finish()

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Name von Qt
        """Blendet die Markierung aus."""
        self._hover = None
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def _finish(self) -> None:
        self._button = Qt.MouseButton.NoButton
        self._last = None
        self._last_cell = None
        self.stroke_finished.emit()

    def _points_to(self, point: QPointF) -> list[QPointF]:
        """Zwischenpunkte vom letzten bis zu diesem Punkt: Schnelle Striche haben keine Lücken."""
        start = self._last or point
        transform = self._transform()
        step = max(2.0, self._size * (transform.scale if transform else 1.0) / 2)
        count = max(1, math.ceil(math.dist((start.x(), start.y()), (point.x(), point.y())) / step))
        return [
            QPointF(
                start.x() + (point.x() - start.x()) * i / count,
                start.y() + (point.y() - start.y()) * i / count,
            )
            for i in range(1, count + 1)
        ]

    def _stroke_through(self, points: list[QPointF]) -> None:
        signal = (
            self.cell_painted if self._button == Qt.MouseButton.LeftButton else self.cell_erased
        )
        for point in points:
            cell = self.cell_at(point)
            if cell is not None and cell != self._last_cell:
                self._last_cell = cell
                signal.emit(*cell)

    # --- Zeichnen ---------------------------------------------------------------

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeichnet das Bild und die Wabe unter der Maus."""
        transform = self._transform()
        if transform is None or self._image is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        target = transform.map_rect_to_view(Rect(0, 0, self._image.width(), self._image.height()))
        painter.drawImage(QRectF(target.x, target.y, target.width, target.height), self._image)
        for cell in self._marks:
            x, y = transform.to_view(*hex_center(*cell, self._size))
            radius = max(4.0, self._size * transform.scale * 0.22)
            painter.setPen(QPen(QColor("#2f2a24"), 1.5))
            painter.setBrush(LINK_COLOR)
            painter.drawEllipse(QPointF(x + radius * 1.6, y - radius * 1.6), radius, radius)
        if self._hover is not None:
            corners = hex_corners(*self._hover, self._size)
            polygon = QPolygonF([QPointF(*transform.to_view(x, y)) for x, y in corners])
            painter.setPen(QPen(HOVER_COLOR, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolygon(polygon)
        painter.end()
