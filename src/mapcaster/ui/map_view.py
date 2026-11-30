"""Zeichenfläche für die Karte, genutzt im DM-Fenster und im Beamer-Fenster.

Zeigt das Kartenbild seitenverhältnistreu und mittig, darüber den Nebel:

* Beamer: Nebel deckt komplett (schwarz), Spieler sehen nur Aufgedecktes.
* DM: Nebel halbdurchsichtig, damit der DM die ganze Karte sieht. Hier kann
  außerdem mit der Maus gemalt (Pinsel) oder ein Rechteck aufgezogen werden.
"""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPaintEvent, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from mapcaster.domain.battle_map import Rect, fit_into, view_to_map

BEAMER_FOG_OPACITY = 1.0
DM_FOG_OPACITY = 0.6
PREVIEW_COLOR = QColor("#d4a24c")


class MapView(QWidget):
    """Kartenbild mit Nebel.

    Signals:
        brush_point: Pinsel an Kartenpunkt (x, y) anwenden.
        rect_finished: Rechteck mit den Kartenecken (x0, y0, x1, y1) anwenden.
    """

    brush_point = Signal(float, float)
    rect_finished = Signal(float, float, float, float)

    def __init__(self, parent: QWidget | None = None, *, interactive: bool = False) -> None:
        """Startet ohne Bild.

        Args:
            parent: Übergeordnetes Widget.
            interactive: ``True`` im DM-Fenster: Maus bearbeitet den Nebel,
                Nebel wird halbdurchsichtig gezeigt.
        """
        super().__init__(parent)
        self._pixmap: QPixmap | None = None
        self._fog: QImage | None = None
        self._fog_cell_size = 1
        self._map_size: tuple[int, int] = (0, 0)
        self._interactive = interactive
        self._fog_opacity = DM_FOG_OPACITY if interactive else BEAMER_FOG_OPACITY
        self._brush_mode = True
        self._brush_radius = 0.0
        self._mouse: QPointF | None = None
        self._drag_start: QPointF | None = None
        self.setMouseTracking(interactive)

    @property
    def has_map(self) -> bool:
        """Ob gerade ein Bild angezeigt wird."""
        return self._pixmap is not None

    @property
    def has_fog(self) -> bool:
        """Ob gerade Nebel angezeigt wird."""
        return self._fog is not None

    def set_pixmap(self, pixmap: QPixmap) -> None:
        """Setzt das Kartenbild; vorheriger Nebel gehört zur alten Karte und fällt weg.

        Args:
            pixmap: Das Kartenbild.
        """
        self._pixmap = pixmap
        self._map_size = (pixmap.width(), pixmap.height())
        self._fog = None
        self.update()

    def set_fog(self, image: QImage, cell_size: int) -> None:
        """Setzt das Nebelbild (siehe :func:`mapcaster.ui.fog_image.fog_to_image`).

        Args:
            image: Alpha-Bild, eine Zelle pro Pixel.
            cell_size: Kartenpixel pro Zelle.
        """
        self._fog = image
        self._fog_cell_size = cell_size
        self.update()

    def set_brush_mode(self, *, brush: bool) -> None:
        """Pinsel (``True``) oder Rechteck (``False``) für die Maus."""
        self._brush_mode = brush
        self._drag_start = None
        self.update()

    def set_brush_radius(self, radius: float) -> None:
        """Pinselradius in Kartenpixeln (für die Vorschau unter der Maus)."""
        self._brush_radius = radius
        self.update()

    def map_rect(self) -> Rect | None:
        """Wo die Karte gerade im Widget liegt (in Widget-Pixeln).

        Returns:
            Das Zielrechteck oder ``None`` ohne Bild bzw. ohne Fläche.
        """
        if self._pixmap is None or self.width() <= 0 or self.height() <= 0:
            return None
        return fit_into(
            self._pixmap.width(),
            self._pixmap.height(),
            Rect(0, 0, self.width(), self.height()),
        )

    # --- Maus (nur DM) -----------------------------------------------------

    def _to_map(self, point: QPointF) -> tuple[float, float] | None:
        target = self.map_rect()
        if target is None:
            return None
        return view_to_map(point.x(), point.y(), target, *self._map_size)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Startet einen Pinselstrich oder ein Rechteck."""
        if not self._interactive or event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        position = event.position()
        if self._brush_mode:
            self._emit_brush(position)
        else:
            self._drag_start = position
        self._mouse = position
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Malt weiter (Pinsel) bzw. zieht das Rechteck auf; zeigt die Vorschau."""
        if not self._interactive:
            super().mouseMoveEvent(event)
            return
        self._mouse = event.position()
        if self._brush_mode and event.buttons() & Qt.MouseButton.LeftButton:
            self._emit_brush(self._mouse)
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Name von Qt
        """Schließt ein aufgezogenes Rechteck ab."""
        if (
            not self._interactive
            or event.button() != Qt.MouseButton.LeftButton
            or self._drag_start is None
        ):
            super().mouseReleaseEvent(event)
            return
        start = self._to_map(self._drag_start)
        end = self._to_map(event.position())
        self._drag_start = None
        if start is not None and end is not None:
            self.rect_finished.emit(start[0], start[1], end[0], end[1])
        self.update()

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Name von Qt
        """Blendet die Pinselvorschau aus, wenn die Maus das Fenster verlässt."""
        self._mouse = None
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def _emit_brush(self, point: QPointF) -> None:
        mapped = self._to_map(point)
        if mapped is not None:
            self.brush_point.emit(mapped[0], mapped[1])

    # --- Zeichnen ------------------------------------------------------------

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Name von Qt
        """Zeichnet Karte, Nebel und (im DM-Fenster) die Werkzeug-Vorschau."""
        target = self.map_rect()
        if target is None or self._pixmap is None:
            return
        painter = QPainter(self)
        # Glatte Skalierung: Karte wird nicht pixelig, Nebelkanten werden weich.
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, on=True)
        target_rect = QRectF(target.x, target.y, target.width, target.height)
        painter.drawPixmap(target_rect, self._pixmap, QRectF(self._pixmap.rect()))

        if self._fog is not None:
            painter.setOpacity(self._fog_opacity)
            # Die letzte Zellreihe/-spalte kann über die Karte hinausragen
            # (aufgerundet). Deshalb genau den Teil nehmen, der die Karte abdeckt.
            source = QRectF(
                0,
                0,
                self._map_size[0] / self._fog_cell_size,
                self._map_size[1] / self._fog_cell_size,
            )
            painter.drawImage(target_rect, self._fog, source)
            painter.setOpacity(1.0)

        if self._interactive:
            self._paint_preview(painter, target)
        painter.end()

    def _paint_preview(self, painter: QPainter, target: Rect) -> None:
        pen = QPen(PREVIEW_COLOR, 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self._drag_start is not None and self._mouse is not None:
            painter.drawRect(QRectF(self._drag_start, self._mouse).normalized())
        elif self._brush_mode and self._mouse is not None and self._map_size[0] > 0:
            radius = self._brush_radius * target.width / self._map_size[0]
            painter.drawEllipse(self._mouse, radius, radius)
