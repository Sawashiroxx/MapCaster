"""Zeichnet eine Baukasten-Karte (:class:`TileMap`) als Bild.

Gezeichnet wird Feld für Feld, das bleibt auch bei 100 x 100 Feldern schnell:

1. Fels mit Körnung
2. Untergrund je Feld (Steinplatten, Holzdielen, Gras, Wasser)
3. Wände: an jeder Kante, wo ein offenes Feld an Fels grenzt
4. Objekte (Tür, Säule, Truhe, Fackel, Treppe, Geröll)
5. Fackellicht

Jedes Feld hat seinen eigenen, festen Zufall (aus Startwert und Position).
Malt man ein Feld neu, bleiben alle anderen Felder genau gleich.
"""

import functools
import math
import random
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
    QRegion,
)

from mapcaster.domain.tile_map import Prop, Terrain, TileMap

DEFAULT_SEED = 7
ROCK = QColor("#1b1714")
WALL = QColor("#3a322b")
WALL_EDGE = QColor(90, 80, 70)
JOINT = QColor(60, 52, 44)
WOOD = QColor("#6b4423")
GOLD = QColor(230, 185, 70)
TORCH = QColor(255, 170, 70)
TERRAIN_COLORS = {
    Terrain.STONE: QColor("#7d7162"),
    Terrain.WOOD: QColor("#7a5434"),
    Terrain.GRASS: QColor("#4f6b35"),
    Terrain.WATER: QColor("#22536b"),
}
CRACK_CHANCE = 0.18
TORCH_RADIUS = 2.5  # in Feldern
# Kantenlänge des Fels-Musters in Feldern (danach wiederholt es sich).
ROCK_TILE = 6
_NEIGHBOURS = ((-1, 0), (1, 0), (0, -1), (0, 1))
# So weit (in Feldern) reicht ein geändertes Feld: Wände und Schatten ragen
# hinüber, eine Fackel leuchtet weiter.
CHANGE_REACH = 2
TORCH_CHANGE_REACH = math.ceil(TORCH_RADIUS) + 1


def render_tile_map(
    tile_map: TileMap, cell_px: int, seed: int = DEFAULT_SEED, *, doors: bool = True
) -> QImage:
    """Malt die ganze Karte.

    Args:
        tile_map: Die Karte.
        cell_px: Pixel pro Feld (100 für die fertige Karte, kleiner als Vorschau).
        seed: Startwert für die Zufallsdetails.
        doors: Türen ins Bild malen. Auf dem Tisch zeichnet MapCaster Türen
            selbst darüber (offen, zu, verschlossen); dort ``False``, sonst
            sähen Spieler unter einer offenen Tür noch die gemalte geschlossene.

    Returns:
        Bild mit ``columns * cell_px`` x ``rows * cell_px`` Pixeln.
    """
    image = QImage(tile_map.columns * cell_px, tile_map.rows * cell_px, QImage.Format.Format_RGB32)
    image.fill(ROCK)
    painter = QPainter(image)
    area = QRect(0, 0, tile_map.columns, tile_map.rows)
    _paint(painter, tile_map, cell_px, seed, area, doors=doors)
    painter.end()
    return image


def _paint(  # noqa: PLR0913 - ein Argument je Wert
    painter: QPainter, tile_map: TileMap, cell_px: int, seed: int, area: QRect, *, doors: bool
) -> None:
    """Zeichnet alles, was in ``area`` (in Feldern) zu sehen ist."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    # Fels als Muster über das ganze Bild (ein Aufruf), Böden decken ihn ab.
    painter.fillRect(
        QRect(0, 0, tile_map.columns * cell_px, tile_map.rows * cell_px),
        QBrush(_rock_texture(cell_px, seed)),
    )
    # Nachbarn ragen herein (Fugen, Wände, Schatten).
    cells = _cells_around(tile_map, area)
    open_region = _open_region(tile_map, cell_px, cells)
    for column, row in cells:
        terrain = tile_map.terrain(column, row)
        if terrain is not Terrain.ROCK:
            _floor(painter, _cell_area(column, row, cell_px), terrain, _cell_rng(seed, column, row))
    _water_edges(painter, tile_map, cell_px, cells)
    _walls(painter, tile_map, cell_px, open_region, cells)
    near = set(cells)
    for (column, row), prop in sorted(tile_map.props().items()):
        if (column, row) not in near:
            continue
        spot = _cell_area(column, row, cell_px)
        if prop is Prop.DOOR:
            if doors:
                way = tile_map.is_open(column - 1, row) and tile_map.is_open(column + 1, row)
                _door(painter, spot, horizontal_way=way)
        else:
            _PROP_PAINTERS[prop](painter, spot, _cell_rng(seed + 1, column, row))
    _torch_light(painter, tile_map, cell_px, open_region)


def update_tile_map_image(
    image: QImage, before: TileMap, after: TileMap, cell_px: int, seed: int = DEFAULT_SEED
) -> QImage:
    """Zeichnet nur die Gegend neu, in der sich etwas geändert hat.

    Für die Vorschau: Einzelne Pixel können durch Rundung um eine Farbstufe von
    :func:`render_tile_map` abweichen.

    Args:
        image: Bild von ``before`` mit ``cell_px`` und ``seed``.
        before: Karte, die ``image`` zeigt.
        after: Neue Karte; andere Größe wird ganz gezeichnet.
        cell_px: Pixel pro Feld.
        seed: Startwert für die Zufallsdetails.
    """
    if (before.columns, before.rows) != (after.columns, after.rows):
        return render_tile_map(after, cell_px, seed)
    changed = [
        (column, row)
        for row in range(after.rows)
        for column in range(after.columns)
        if before.terrain(column, row) is not after.terrain(column, row)
        or before.prop(column, row) is not after.prop(column, row)
    ]
    if not changed:
        return image
    torch = any(Prop.TORCH in {before.prop(*cell), after.prop(*cell)} for cell in changed)
    reach = TORCH_CHANGE_REACH if torch else CHANGE_REACH
    columns, rows = [c for c, _r in changed], [r for _c, r in changed]
    left, top = min(columns) - reach, min(rows) - reach
    area = QRect(
        left, top, max(columns) + reach + 1 - left, max(rows) + reach + 1 - top
    ).intersected(QRect(0, 0, after.columns, after.rows))
    result = image.copy()
    painter = QPainter(result)
    painter.setClipRect(
        area.x() * cell_px, area.y() * cell_px, area.width() * cell_px, area.height() * cell_px
    )
    _paint(painter, after, cell_px, seed, area, doors=True)
    painter.end()
    return result


def _cell_area(column: int, row: int, cell: int) -> QRectF:
    return QRectF(column * cell, row * cell, cell, cell)


def _cell_rng(seed: int, column: int, row: int) -> random.Random:
    return random.Random(seed * 1_000_003 + row * 10_007 + column)


def _cells_around(tile_map: TileMap, area: QRect) -> list[tuple[int, int]]:
    """Alle Felder in und ein Feld um ``area``, zeilenweise."""
    return [
        (column, row)
        for row in range(max(0, area.y() - 1), min(tile_map.rows, area.bottom() + 2))
        for column in range(max(0, area.x() - 1), min(tile_map.columns, area.right() + 2))
    ]


def _open_region(tile_map: TileMap, cell: int, cells: list[tuple[int, int]]) -> QRegion:
    region = QRegion()
    for column, row in cells:
        if tile_map.is_open(column, row):
            region = region.united(QRect(column * cell, row * cell, cell, cell))
    return region


def _pen(color: QColor, width: float) -> QPen:
    return QPen(color, max(1.0, width))


# --- Untergrund -----------------------------------------------------------------


@functools.lru_cache(maxsize=8)
def _rock_texture(cell: int, seed: int) -> QImage:
    """Nahtloses Fels-Muster über ROCK_TILE x ROCK_TILE Felder.

    Die Körnung hängt nicht von der Karte ab. Einmal erzeugt und als Muster
    gefüllt ist das bei großen Karten rund 20-mal schneller als jedes
    Fels-Feld einzeln zu malen (gemessen: 100 x 100 Felder, 0,69 s -> 0,03 s).
    """
    size = ROCK_TILE * cell
    texture = QImage(size, size, QImage.Format.Format_RGB32)
    texture.fill(ROCK)
    painter = QPainter(texture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    rng = random.Random(seed)
    # Was über den Rand ragt, wird gegenüber noch einmal gemalt: So passen die
    # Kacheln des Musters ohne sichtbare Kante aneinander.
    shifts = [(dx * size, dy * size) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    for _ in range(ROCK_TILE * ROCK_TILE):
        shade = rng.randint(30, 55)
        color = QColor(shade + 6, shade + 2, shade, 40)
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        rx, ry = rng.uniform(0.5, 1.2) * cell, rng.uniform(0.4, 0.9) * cell
        painter.setBrush(color)
        for dx, dy in shifts:
            painter.drawEllipse(QPointF(x + dx, y + dy), rx, ry)
    for _ in range(ROCK_TILE * ROCK_TILE * 12):
        shade = rng.randint(12, 60)
        painter.setBrush(QColor(shade + 4, shade + 2, shade, 160))
        radius = rng.uniform(0.01, 0.05) * cell
        x, y = rng.uniform(0, size), rng.uniform(0, size)
        for dx, dy in shifts:
            painter.drawEllipse(QPointF(x + dx, y + dy), radius, radius)
    painter.end()
    return texture


def _shifted(color: QColor, amount: int) -> QColor:
    return QColor(
        max(0, min(255, color.red() + amount)),
        max(0, min(255, color.green() + amount)),
        max(0, min(255, color.blue() + amount)),
    )


def _floor(painter: QPainter, area: QRectF, terrain: Terrain, rng: random.Random) -> None:
    base = TERRAIN_COLORS[terrain]
    painter.fillRect(area, _shifted(base, rng.randint(-12, 12)))
    size = area.width()
    if terrain is Terrain.STONE:
        # Fugen der Steinplatten liegen genau auf dem 1-Zoll-Raster.
        painter.setPen(_pen(JOINT, size / 40))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(area)
        if rng.random() < CRACK_CHANCE:
            _crack(painter, area, rng)
    elif terrain is Terrain.WOOD:
        painter.setPen(_pen(_shifted(base, -35), size / 50))
        for i in range(1, 4):
            y = area.top() + i * size / 4
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        x = area.left() + rng.uniform(0.2, 0.8) * size
        painter.drawLine(QPointF(x, area.top()), QPointF(x, area.top() + size / 4))
    elif terrain is Terrain.GRASS:
        painter.setPen(_pen(_shifted(base, 30), size / 60))
        for _ in range(10):
            x = area.left() + rng.uniform(0.05, 0.95) * size
            y = area.top() + rng.uniform(0.1, 0.95) * size
            painter.drawLine(
                QPointF(x, y), QPointF(x + rng.uniform(-0.04, 0.04) * size, y - 0.08 * size)
            )
    else:  # Wasser
        painter.setPen(_pen(QColor(190, 230, 240, 70), size / 50))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for _ in range(2):
            center = QPointF(
                area.left() + rng.uniform(0.2, 0.8) * size,
                area.top() + rng.uniform(0.2, 0.8) * size,
            )
            painter.drawEllipse(
                center, rng.uniform(0.15, 0.35) * size, rng.uniform(0.04, 0.1) * size
            )


def _crack(painter: QPainter, area: QRectF, rng: random.Random) -> None:
    painter.setPen(_pen(QColor(70, 62, 54), area.width() / 60))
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


def _water_edges(
    painter: QPainter, tile_map: TileMap, cell: int, cells: list[tuple[int, int]]
) -> None:
    """Heller Uferrand, wo Wasser an offenen Boden grenzt."""
    painter.setPen(_pen(QColor(150, 200, 210, 170), cell / 20))
    for column, row in cells:
        if tile_map.terrain(column, row) is not Terrain.WATER:
            continue
        for dx, dy in _NEIGHBOURS:
            neighbour = tile_map.terrain(column + dx, row + dy)
            if neighbour not in (Terrain.WATER, Terrain.ROCK):
                painter.drawLine(*_edge(column, row, dx, dy, cell))


def _edge(column: int, row: int, dx: int, dy: int, cell: int) -> tuple[QPointF, QPointF]:
    """Die Kante eines Feldes in Richtung (dx, dy)."""
    left, top = column * cell, row * cell
    right, bottom = left + cell, top + cell
    if dx == -1:
        return QPointF(left, top), QPointF(left, bottom)
    if dx == 1:
        return QPointF(right, top), QPointF(right, bottom)
    if dy == -1:
        return QPointF(left, top), QPointF(right, top)
    return QPointF(left, bottom), QPointF(right, bottom)


# --- Wände ----------------------------------------------------------------------


def _walls(
    painter: QPainter,
    tile_map: TileMap,
    cell: int,
    open_region: QRegion,
    cells: list[tuple[int, int]],
) -> None:
    edges = [
        _edge(column, row, dx, dy, cell)
        for column, row in cells
        if tile_map.is_open(column, row)
        for dx, dy in _NEIGHBOURS
        if not tile_map.is_open(column + dx, row + dy)
    ]
    # Schatten nach innen (nur auf offenen Feldern), dann die Mauer selbst.
    painter.save()
    painter.setClipRegion(open_region, Qt.ClipOperation.IntersectClip)
    for width, alpha in ((cell * 0.5, 60), (cell * 0.3, 90)):
        painter.setPen(
            # Flache Enden: Halbdurchsichtige Linien dürfen sich nicht überlappen,
            # sonst wird jede Feldgrenze doppelt dunkel.
            QPen(QColor(0, 0, 0, alpha), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        )
        for start, end in edges:
            painter.drawLine(start, end)
    painter.restore()
    painter.setPen(QPen(WALL, cell * 0.22, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap))
    for start, end in edges:
        painter.drawLine(start, end)
    painter.setPen(_pen(WALL_EDGE, cell / 30))
    for start, end in edges:
        painter.drawLine(start, end)


# --- Objekte --------------------------------------------------------------------


def _outline(size: float) -> QPen:
    return _pen(QColor(30, 24, 18), size / 25)


def _door(painter: QPainter, area: QRectF, *, horizontal_way: bool) -> None:
    """Tür quer zum Durchgang: Weg von links nach rechts = senkrechte Tür."""
    size = area.width()
    center = area.center()
    width, height = (0.18 * size, 0.9 * size) if horizontal_way else (0.9 * size, 0.18 * size)
    painter.setPen(_outline(size))
    painter.setBrush(WOOD)
    painter.drawRect(QRectF(center.x() - width / 2, center.y() - height / 2, width, height))


def _pillar(painter: QPainter, area: QRectF, _rng: random.Random) -> None:
    size = area.width()
    center = area.center()
    gradient = QRadialGradient(
        QPointF(center.x() - size * 0.1, center.y() - size * 0.1), size * 0.4
    )
    gradient.setColorAt(0.0, QColor("#a89c8a"))
    gradient.setColorAt(1.0, QColor("#4a4238"))
    painter.setPen(_outline(size))
    painter.setBrush(QBrush(gradient))
    painter.drawEllipse(center, size * 0.35, size * 0.35)


def _chest(painter: QPainter, area: QRectF, _rng: random.Random) -> None:
    size = area.width()
    center = area.center()
    painter.setPen(_outline(size))
    painter.setBrush(WOOD)
    body = QRectF(center.x() - 0.35 * size, center.y() - 0.25 * size, 0.7 * size, 0.5 * size)
    painter.drawRect(body)
    painter.setBrush(GOLD)
    painter.drawRect(QRectF(body.left(), center.y() - 0.05 * size, body.width(), 0.1 * size))


def _torch(painter: QPainter, area: QRectF, _rng: random.Random) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 210, 120))
    painter.drawEllipse(area.center(), area.width() * 0.12, area.width() * 0.12)


def _stairs(painter: QPainter, area: QRectF, _rng: random.Random) -> None:
    size = area.width()
    gradient = QLinearGradient(area.topLeft(), area.bottomLeft())
    gradient.setColorAt(0.0, QColor("#a39684"))
    gradient.setColorAt(1.0, QColor("#2f2923"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(gradient))
    inner = area.adjusted(size * 0.08, size * 0.08, -size * 0.08, -size * 0.08)
    painter.drawRect(inner)
    painter.setPen(_pen(QColor(30, 24, 18), size / 30))
    for i in range(1, 5):
        y = inner.top() + i * inner.height() / 5
        painter.drawLine(QPointF(inner.left(), y), QPointF(inner.right(), y))


def _rubble(painter: QPainter, area: QRectF, rng: random.Random) -> None:
    size = area.width()
    painter.setPen(Qt.PenStyle.NoPen)
    for _ in range(9):
        shade = rng.randint(80, 125)
        painter.setBrush(QColor(shade, shade - 8, shade - 16))
        point = QPointF(
            area.left() + rng.uniform(0.15, 0.85) * size,
            area.top() + rng.uniform(0.15, 0.85) * size,
        )
        painter.drawEllipse(point, rng.uniform(0.05, 0.16) * size, rng.uniform(0.05, 0.13) * size)


# Tür fehlt hier absichtlich: Sie braucht die Nachbarfelder (siehe _door).
_PROP_PAINTERS: dict[Prop, Callable[[QPainter, QRectF, random.Random], None]] = {
    Prop.PILLAR: _pillar,
    Prop.CHEST: _chest,
    Prop.TORCH: _torch,
    Prop.STAIRS: _stairs,
    Prop.RUBBLE: _rubble,
}


def _torch_light(painter: QPainter, tile_map: TileMap, cell: int, open_region: QRegion) -> None:
    torches = [position for position, prop in tile_map.props().items() if prop is Prop.TORCH]
    if not torches:
        return
    painter.save()
    painter.setClipRegion(open_region, Qt.ClipOperation.IntersectClip)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
    painter.setPen(Qt.PenStyle.NoPen)
    radius = TORCH_RADIUS * cell
    for column, row in torches:
        center = QPointF((column + 0.5) * cell, (row + 0.5) * cell)
        gradient = QRadialGradient(center, radius)
        gradient.setColorAt(0.0, QColor(TORCH.red(), TORCH.green(), TORCH.blue(), 110))
        gradient.setColorAt(1.0, QColor(TORCH.red(), TORCH.green(), TORCH.blue(), 0))
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(center, radius, radius)
    painter.restore()
