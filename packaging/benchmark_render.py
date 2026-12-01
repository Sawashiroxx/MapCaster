"""Messung: Reicht QPainter (Prozessor) für Licht, Schatten und Wasser-Animation?

Grundlage für ADR 0011. Zeichnet die Beispielkarte so, wie ein Beamer-Bild
mit Effekten später aussehen könnte, und misst die Zeit pro Bild:

- nur Karte und Nebel (heutiger Stand),
- plus 10 Lichter als weicher Kreis,
- plus 10 Lichter mit Schatten (Sichtpolygon aus den Wänden der Beispielkarte),
- plus animierte Wasser-Lichtflecken.

Aufruf (Projektordner)::

    uv run python packaging/benchmark_render.py

Die Effekte hier sind ein Prototyp für die Messung, nicht der spätere Code.
"""

import math
import os
import statistics
import time
from collections.abc import Callable, Sequence
from functools import partial

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QPainter,
    QPixmap,
    QPolygonF,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import QApplication

from mapcaster.domain.wall import Wall, walls_from_tile_map
from mapcaster.persistence.tile_map_file import load_tile_map
from mapcaster.ui.sample_map import sample_map_path, sample_project_path

MAP_SIZE = (2500, 1800)
RESOLUTIONS = ((1920, 1080), (3840, 2160))
LIGHTS = tuple((450 + 300 * (i % 5), 300 + 350 * (i // 5), 450) for i in range(10))
RUNS = 30
NEAR = 1e-12
FAR = 3000.0
Light = tuple[int, int, int]


def visibility(x: float, y: float, walls: Sequence[Wall]) -> QPolygonF:
    """Sichtpolygon: Strahlen zu allen Wandenden (knapp daneben), nächster Schnitt."""
    angles: list[float] = []
    for wall in walls:
        for px, py in ((wall.x0, wall.y0), (wall.x1, wall.y1)):
            angle = math.atan2(py - y, px - x)
            angles += [angle - 1e-4, angle, angle + 1e-4]
    points: list[QPointF] = []
    for angle in sorted(angles):
        dx, dy = math.cos(angle), math.sin(angle)
        nearest = FAR
        for wall in walls:
            sx, sy = wall.x1 - wall.x0, wall.y1 - wall.y0
            denominator = dx * sy - dy * sx
            if abs(denominator) < NEAR:
                continue
            along_ray = ((wall.x0 - x) * sy - (wall.y0 - y) * sx) / denominator
            along_wall = ((wall.x0 - x) * dy - (wall.y0 - y) * dx) / denominator
            if along_ray > 0 and 0 <= along_wall <= 1:
                nearest = min(nearest, along_ray)
        points.append(QPointF(x + dx * nearest, y + dy * nearest))
    return QPolygonF(points)


def _water(painter: QPainter, now: float) -> None:
    painter.save()
    painter.setOpacity(0.25)
    for index in range(30):
        cx, cy = 1300 + (index % 8) * 100, 1300 + (index // 8) * 100
        gradient = QRadialGradient(QPointF(cx + 30 * math.sin(now + index), cy), 70)
        gradient.setColorAt(0, QColor(160, 220, 255))
        gradient.setColorAt(1, QColor(0, 0, 0, 0))
        painter.fillRect(QRectF(cx - 50, cy - 50, 100, 100), QBrush(gradient))
    painter.restore()


def _darkness(
    size: tuple[int, int], scale: float, now: float, shadows: Sequence[QPolygonF] | None
) -> QImage:
    darkness = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    darkness.fill(QColor(0, 0, 0, 220))
    painter = QPainter(darkness)
    painter.setTransform(QTransform(scale, 0, 0, scale, 0, 0))
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
    painter.setPen(Qt.PenStyle.NoPen)
    for index, (lx, ly, radius) in enumerate(LIGHTS):
        flicker = radius * (1 + 0.03 * math.sin(now * 7 + index))
        gradient = QRadialGradient(QPointF(lx, ly), flicker)
        gradient.setColorAt(0, QColor(0, 0, 0, 255))
        gradient.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(gradient))
        if shadows is None:
            painter.drawEllipse(QPointF(lx, ly), radius, radius)
        else:
            painter.drawPolygon(shadows[index])
    painter.end()
    return darkness


def frame(
    resources: tuple[QPixmap, QImage],
    size: tuple[int, int],
    *,
    lights: bool,
    water: bool,
    shadows: Sequence[QPolygonF] | None = None,
) -> QImage:
    """Ein Beamer-Bild mit den gewählten Effekten."""
    pixmap, fog = resources
    now = time.perf_counter()
    image = QImage(*size, QImage.Format.Format_ARGB32_Premultiplied)
    scale = min(size[0] / MAP_SIZE[0], size[1] / MAP_SIZE[1])
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, on=True)
    painter.setTransform(QTransform(scale, 0, 0, scale, 0, 0))
    painter.drawPixmap(QPointF(0, 0), pixmap)
    if water:
        _water(painter, now)
    painter.drawImage(QRectF(0, 0, *MAP_SIZE), fog)
    if lights:
        painter.resetTransform()
        painter.drawImage(0, 0, _darkness(size, scale, now, shadows))
    painter.end()
    return image


def measure(name: str, draw: Callable[[], QImage]) -> None:
    """Misst ``RUNS`` Bilder nach einem Aufwärmlauf und gibt Median und 90 % aus."""
    draw()
    times: list[float] = []
    for _ in range(RUNS):
        start = time.perf_counter()
        draw()
        times.append((time.perf_counter() - start) * 1000)
    p90 = sorted(times)[int(RUNS * 0.9)]
    print(f"{name:52s} Median {statistics.median(times):6.1f} ms   90 % {p90:6.1f} ms")


def main() -> None:
    """Führt alle Messungen aus."""
    app = QApplication([])
    walls = walls_from_tile_map(load_tile_map(sample_project_path()), 100)
    fog = QImage(*MAP_SIZE, QImage.Format.Format_Alpha8)
    fog.fill(0)
    resources = (QPixmap(str(sample_map_path())), fog)

    start = time.perf_counter()
    shadows = [visibility(x, y, walls) for x, y, _ in LIGHTS]
    took = (time.perf_counter() - start) * 1000
    print(f"Sichtpolygone: {len(LIGHTS)} Lichter, {len(walls)} Wände: {took:.1f} ms")
    for size in RESOLUTIONS:
        label = f"{size[0]}x{size[1]}"
        cases: tuple[tuple[str, bool, bool, list[QPolygonF] | None], ...] = (
            ("Karte + Nebel", False, False, None),
            ("+ 10 Lichter (Kreis)", True, False, None),
            ("+ 10 Lichter mit Schatten", True, False, shadows),
            ("+ Schatten + Wasser", True, True, shadows),
        )
        for name, lights, water, polygons in cases:
            measure(
                f"{label} {name}",
                partial(frame, resources, size, lights=lights, water=water, shadows=polygons),
            )
    print(f"CPU-Kerne: {os.cpu_count()}")
    app.quit()


if __name__ == "__main__":
    main()
