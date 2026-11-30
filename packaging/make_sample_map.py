"""Erzeugt die Beispielkarte "Die versunkene Gruft".

Die Karte wird komplett per Code gemalt (Qt, ohne fremde Grafiken), damit
sie frei von Rechten Dritter ist. Gleicher Startwert = gleiche Karte.

Aufruf aus dem Projektordner:

    uv run python packaging/make_sample_map.py

Ergebnis: ``src/mapcaster/ui/assets/beispielkarte.png``
(25 x 18 Felder zu je 100 px = 2500 x 1800 px).
"""

import math
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "src" / "mapcaster" / "ui" / "assets" / "beispielkarte.png"
COLUMNS = 25
ROWS = 18
CELL_PX = 100
SEED = 20261130
# Anteil der Bodenplatten mit Rissen.
CRACK_CHANCE = 0.18

ROCK = QColor("#1b1714")
FLOOR = QColor("#7d7162")
WALL = QColor("#3a322b")
WATER_DEEP = QColor("#1d4a63")
WATER_EDGE = QColor("#3d7f94")
WOOD = QColor("#6b4423")
GOLD = QColor("#d4a24c")
TORCH = QColor(255, 170, 70)


@dataclass(frozen=True)
class Room:
    """Rechteck in Feldern (Spalte, Zeile, Breite, Höhe)."""

    x: int
    y: int
    w: int
    h: int


# Räume und Gänge in Feldern. Gänge sind schmale Räume.
ROOMS = (
    Room(2, 2, 8, 7),  # Eingangshalle
    Room(10, 4, 5, 2),  # Gang zur Gruft
    Room(15, 1, 8, 8),  # Gruft
    Room(18, 9, 2, 3),  # Gang zum See
    Room(11, 12, 12, 5),  # Höhle mit See
    Room(2, 11, 6, 6),  # Schatzkammer
    Room(8, 13, 3, 2),  # Gang zur Schatzkammer
)


def render(cell_px: int = CELL_PX, seed: int = SEED) -> QImage:
    """Malt die Karte.

    Args:
        cell_px: Pixel pro Feld (100 für die echte Karte, kleiner für Tests).
        seed: Startwert für die Zufallsdetails.

    Returns:
        Das fertige Bild, ``COLUMNS * cell_px`` x ``ROWS * cell_px`` groß.
    """
    rng = random.Random(seed)
    image = QImage(COLUMNS * cell_px, ROWS * cell_px, QImage.Format.Format_RGB32)
    image.fill(ROCK)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _rock_texture(painter, image.width(), image.height(), cell_px, rng)
    _floors(painter, cell_px, rng)
    _water(painter, cell_px, rng)
    _walls(painter, cell_px)
    _props(painter, cell_px, rng)
    _torch_light(painter, cell_px)
    painter.end()
    return image


def _rect(room: Room, cell: int) -> QRectF:
    return QRectF(room.x * cell, room.y * cell, room.w * cell, room.h * cell)


def _floor_path(cell: int) -> QPainterPath:
    path = QPainterPath()
    for room in ROOMS:
        path.addRect(_rect(room, cell))
    return path.simplified()


def _rock_texture(
    painter: QPainter, width: int, height: int, cell: int, rng: random.Random
) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    # Große, sehr blasse Flecken für unruhigen Fels, darüber feines Korn.
    for _ in range(COLUMNS * ROWS):
        shade = rng.randint(30, 55)
        painter.setBrush(QColor(shade + 6, shade + 2, shade, 40))
        center = QPointF(rng.uniform(0, width), rng.uniform(0, height))
        painter.drawEllipse(center, rng.uniform(0.5, 1.4) * cell, rng.uniform(0.4, 1.0) * cell)
    for _ in range(COLUMNS * ROWS * 12):
        shade = rng.randint(12, 60)
        painter.setBrush(QColor(shade + 4, shade + 2, shade, 160))
        radius = rng.uniform(0.01, 0.05) * cell
        painter.drawEllipse(QPointF(rng.uniform(0, width), rng.uniform(0, height)), radius, radius)


def _floors(painter: QPainter, cell: int, rng: random.Random) -> None:
    painter.save()
    painter.setClipPath(_floor_path(cell))
    for row in range(ROWS):
        for column in range(COLUMNS):
            variation = rng.randint(-12, 12)
            tile = QColor(
                FLOOR.red() + variation, FLOOR.green() + variation, FLOOR.blue() + variation
            )
            area = QRectF(column * cell, row * cell, cell, cell)
            painter.fillRect(area, tile)
            # Fugen der Steinplatten liegen genau auf dem 1-Zoll-Raster.
            painter.setPen(QPen(QColor(60, 52, 44), max(1, cell // 40)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(area)
            if rng.random() < CRACK_CHANCE:
                _crack(painter, area, rng)
    painter.restore()


def _crack(painter: QPainter, area: QRectF, rng: random.Random) -> None:
    painter.setPen(QPen(QColor(70, 62, 54), max(1, int(area.width() // 60))))
    point = QPointF(
        area.left() + rng.uniform(0.2, 0.8) * area.width(),
        area.top() + rng.uniform(0.2, 0.8) * area.height(),
    )
    for _ in range(3):
        angle = rng.uniform(0, 2 * math.pi)
        length = rng.uniform(0.1, 0.3) * area.width()
        end = QPointF(point.x() + math.cos(angle) * length, point.y() + math.sin(angle) * length)
        painter.drawLine(point, end)
        point = end


def _water(painter: QPainter, cell: int, rng: random.Random) -> None:
    # Unregelmäßiger See in der Höhle, aus vielen überlappenden Kreisen.
    lake = QPainterPath()
    # Winding: überlappende Kreise verschmelzen, statt sich aufzuheben.
    lake.setFillRule(Qt.FillRule.WindingFill)
    for _ in range(14):
        # Oben bleibt Platz: Der Gang von der Gruft endet bei Spalte 18-19 auf trockenem Boden.
        center = QPointF(rng.uniform(13.5, 19.5) * cell, rng.uniform(14.4, 15.6) * cell)
        radius = rng.uniform(0.9, 1.4) * cell
        lake.addEllipse(center, radius, radius)
    lake = lake.simplified().intersected(_floor_path(cell))
    gradient = QRadialGradient(QPointF(16.5 * cell, 15.0 * cell), 4 * cell)
    gradient.setColorAt(0.0, WATER_DEEP)
    gradient.setColorAt(1.0, WATER_EDGE)
    painter.setPen(QPen(QColor(150, 200, 210, 160), max(1, cell // 20)))
    painter.setBrush(QBrush(gradient))
    painter.drawPath(lake)
    painter.save()
    painter.setClipPath(lake)
    painter.setPen(QPen(QColor(190, 230, 240, 70), max(1, cell // 50)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for _ in range(25):
        center = QPointF(rng.uniform(13, 23) * cell, rng.uniform(12.5, 16.5) * cell)
        painter.drawEllipse(center, rng.uniform(0.2, 0.6) * cell, rng.uniform(0.05, 0.15) * cell)
    painter.restore()


def _walls(painter: QPainter, cell: int) -> None:
    floor = _floor_path(cell)
    # Schatten nach innen, dann die Mauerkante.
    for width, alpha in ((cell * 0.5, 60), (cell * 0.3, 90)):
        painter.setPen(QPen(QColor(0, 0, 0, alpha), width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.save()
        painter.setClipPath(floor)
        painter.drawPath(floor)
        painter.restore()
    painter.setPen(QPen(WALL, cell * 0.22))
    painter.drawPath(floor)
    painter.setPen(QPen(QColor(90, 80, 70), max(1, cell // 30)))
    painter.drawPath(floor)


def _door(painter: QPainter, area: QRectF, cell: int) -> None:
    """Tür; ``area`` in Feldern."""
    painter.setPen(QPen(QColor(40, 26, 14), max(1, cell // 25)))
    painter.setBrush(WOOD)
    painter.drawRect(
        QRectF(area.x() * cell, area.y() * cell, area.width() * cell, area.height() * cell)
    )


def _pillar(painter: QPainter, x: float, y: float, cell: int) -> None:
    center = QPointF(x * cell, y * cell)
    gradient = QRadialGradient(
        QPointF(center.x() - cell * 0.1, center.y() - cell * 0.1), cell * 0.4
    )
    gradient.setColorAt(0.0, QColor("#a89c8a"))
    gradient.setColorAt(1.0, QColor("#4a4238"))
    painter.setPen(QPen(QColor(30, 26, 22), max(1, cell // 25)))
    painter.setBrush(QBrush(gradient))
    painter.drawEllipse(center, cell * 0.35, cell * 0.35)


def _props(painter: QPainter, cell: int, rng: random.Random) -> None:
    # Türen in den Durchgängen.
    _door(painter, QRectF(9.85, 4.1, 0.3, 1.8), cell)
    _door(painter, QRectF(18.1, 8.85, 1.8, 0.3), cell)
    _door(painter, QRectF(7.85, 13.1, 0.3, 1.8), cell)
    # Säulen in der Gruft.
    for x, y in ((16.5, 2.5), (21.5, 2.5), (16.5, 7.5), (21.5, 7.5)):
        _pillar(painter, x, y, cell)
    # Sarkophag in der Mitte der Gruft.
    painter.setPen(QPen(QColor(30, 26, 22), max(1, cell // 20)))
    painter.setBrush(QColor("#9a8f7c"))
    painter.drawRoundedRect(
        QRectF(18 * cell, 4 * cell, 2 * cell, 2 * cell), cell * 0.15, cell * 0.15
    )
    painter.setBrush(QColor("#b5aa95"))
    painter.drawRoundedRect(
        QRectF(18.3 * cell, 4.3 * cell, 1.4 * cell, 1.4 * cell), cell * 0.1, cell * 0.1
    )
    # Truhe und Münzen in der Schatzkammer.
    painter.setBrush(WOOD)
    painter.drawRect(QRectF(3.2 * cell, 12.3 * cell, 1.6 * cell, 1.0 * cell))
    painter.setBrush(GOLD)
    painter.drawRect(QRectF(3.2 * cell, 12.7 * cell, 1.6 * cell, 0.15 * cell))
    painter.setPen(Qt.PenStyle.NoPen)
    for _ in range(40):
        painter.setBrush(QColor(230, 190 - rng.randint(0, 30), 70))
        center = QPointF(rng.uniform(3.0, 6.5) * cell, rng.uniform(13.6, 16.3) * cell)
        painter.drawEllipse(center, cell * 0.07, cell * 0.07)
    # Geröll in der Eingangshalle.
    for _ in range(30):
        shade = rng.randint(80, 120)
        painter.setBrush(QColor(shade, shade - 8, shade - 16))
        center = QPointF(rng.uniform(2.3, 4.5) * cell, rng.uniform(6.5, 8.7) * cell)
        painter.drawEllipse(center, rng.uniform(0.05, 0.18) * cell, rng.uniform(0.05, 0.15) * cell)


def _torch_light(painter: QPainter, cell: int) -> None:
    painter.save()
    painter.setClipPath(_floor_path(cell))
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
    for x, y in ((2.3, 2.3), (9.7, 2.3), (15.3, 1.3), (22.7, 1.3), (2.3, 11.3)):
        center = QPointF(x * cell, y * cell)
        gradient = QRadialGradient(center, cell * 2.5)
        gradient.setColorAt(0.0, QColor(TORCH.red(), TORCH.green(), TORCH.blue(), 110))
        gradient.setColorAt(1.0, QColor(TORCH.red(), TORCH.green(), TORCH.blue(), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(center, cell * 2.5, cell * 2.5)
    painter.restore()
    # Fackel selbst.
    painter.setPen(Qt.PenStyle.NoPen)
    for x, y in ((2.3, 2.3), (9.7, 2.3), (15.3, 1.3), (22.7, 1.3), (2.3, 11.3)):
        painter.setBrush(QColor(255, 210, 120))
        painter.drawEllipse(QPointF(x * cell, y * cell), cell * 0.12, cell * 0.12)


def main() -> int:
    """Erzeugt die Karte und speichert sie als PNG.

    PNG statt WEBP/JPG: Das kann Qt ohne Zusatz-Plugin, die Karte öffnet
    sich also auch dann, wenn im Windows-Programm ein Bild-Plugin fehlt.
    """
    _app = QGuiApplication(sys.argv[:1])
    image = render()
    if not image.save(str(OUTPUT)):
        sys.stderr.write(f"Konnte {OUTPUT} nicht speichern.\n")
        return 1
    sys.stdout.write(f"Gespeichert: {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
