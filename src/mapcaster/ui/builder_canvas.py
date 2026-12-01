"""Malfläche des Karten-Baukastens.

Zeigt die Vorschau der Karte eingepasst ins Fenster, darüber ein dezentes
Raster und das Feld unter der Maus. Links malt, rechts radiert. Die Fläche
rechnet nur Mauspositionen in Felder um und meldet sie per Signal.
"""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from mapcaster.domain.battle_map import Rect
from mapcaster.domain.tile_map import cells_between
from mapcaster.domain.view_transform import ViewTransform

GRID_COLOR = QColor(255, 255, 255, 40)
HOVER_COLOR = QColor("#d4a24c")


class BuilderCanvas(QWidget):
    """Vorschau mit Maus-Malen.

    Signals:
        stroke_started: Maustaste gedrückt (ein neuer Strich beginnt).
        cell_painted: Feld (Spalte, Zeile) mit dem Werkzeug malen.
        cell_erased: Feld (Spalte, Zeile) radieren.
        stroke_finished: Maustaste losgelassen.
    """

    stroke_started = Signal()
    cell_painted = Signal(int, int)
    cell_erased = Signal(int, int)
    stroke_finished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Startet ohne Bild."""
        super().__init__(parent)
        self._image: QImage | None = None
        self._columns = 1
        self._rows = 1
        self._hover: tuple[int, int] | None = None
        self._last_cell: tuple[int, int] | None = None
        self._button = Qt.MouseButton.NoButton
        self.setMouseTracking(True)
        self.setMinimumSize(400, 300)

    def set_image(self, image: QImage, columns: int, rows: int) -> None:
        """Zeigt eine neue Vorschau.

        Args:
            image: Gerenderte Karte.
            columns: Spalten der Karte.
            rows: Zeilen der Karte.
        """
        self._image = image
        self._columns = columns
        self._rows = rows
        self.update()

    def _transform(self) -> ViewTransform | None:
        if self._image is None or self.width() <= 0 or self.height() <= 0:
            return None
        return ViewTransform.fit(self._columns, self._rows, Rect(0, 0, self.width(), self.height()))

    def cell_at(self, point: QPointF) -> tuple[int, int] | None:
        """Feld unter einem Fensterpunkt oder ``None`` außerhalb der Karte."""
        transform = self._transform()
        if transform is None:
            return None
        x, y = transform.to_map(point.x(), point.y())
        column, row = int(x // 1), int(y // 1)
        if 0 <= column < self._columns and 0 <= row < self._rows:
            return column, row
        return None

    # --- Maus -------------------------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Beginnt einen Strich (links malen, rechts radieren)."""
        if event.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            super().mousePressEvent(event)
            return
        self._button = event.button()
        self._last_cell = None
        self.stroke_started.emit()
        self._stroke_to(self.cell_at(event.position()))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeigt das Feld unter der Maus; mit gedrückter Taste wird weitergemalt."""
        cell = self.cell_at(event.position())
        if cell != self._hover:
            self._hover = cell
            self.update()
        if self._button != Qt.MouseButton.NoButton and not event.buttons() & self._button:
            # Das Loslassen kam nicht an (z. B. Dialog dazwischen).
            self._button = Qt.MouseButton.NoButton
            self._last_cell = None
            self.stroke_finished.emit()
        if self._button != Qt.MouseButton.NoButton:
            self._stroke_to(cell)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Beendet den Strich."""
        if event.button() != self._button:
            super().mouseReleaseEvent(event)
            return
        self._button = Qt.MouseButton.NoButton
        self._last_cell = None
        self.stroke_finished.emit()

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Name von Qt
        """Blendet die Feldmarkierung aus."""
        self._hover = None
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def _stroke_to(self, cell: tuple[int, int] | None) -> None:
        if cell is None:
            # Außerhalb der Karte: Strich unterbrechen, nicht quer durchs Bild ziehen.
            self._last_cell = None
            return
        cells = [cell] if self._last_cell is None else cells_between(self._last_cell, cell)[1:]
        self._last_cell = cell
        signal = (
            self.cell_painted if self._button == Qt.MouseButton.LeftButton else self.cell_erased
        )
        for column, row in cells:
            signal.emit(column, row)

    # --- Zeichnen ---------------------------------------------------------------

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeichnet Vorschau, Raster und Feldmarkierung."""
        transform = self._transform()
        if transform is None or self._image is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        target = transform.map_rect_to_view(Rect(0, 0, self._columns, self._rows))
        painter.drawImage(QRectF(target.x, target.y, target.width, target.height), self._image)
        painter.setPen(QPen(GRID_COLOR, 1))
        for column in range(self._columns + 1):
            x, _ = transform.to_view(column, 0)
            painter.drawLine(QPointF(x, target.y), QPointF(x, target.y + target.height))
        for row in range(self._rows + 1):
            _, y = transform.to_view(0, row)
            painter.drawLine(QPointF(target.x, y), QPointF(target.x + target.width, y))
        if self._hover is not None:
            cell = transform.map_rect_to_view(Rect(*self._hover, 1, 1))
            painter.setPen(QPen(HOVER_COLOR, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(cell.x, cell.y, cell.width, cell.height))
        painter.end()
