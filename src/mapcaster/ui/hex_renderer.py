"""Zeichnet Weltkarten aus Hexfeldern als Bild.

Jedes Gelände hat eine Grundfarbe und ein einfaches Muster (Bäume, Gipfel,
Wellen ...). Wo Land an Meer grenzt, zieht sich eine dunkle Küstenlinie.
Orte sind kleine Symbole auf hellem Grund, Namen stehen darunter mit
hellem Rand, damit sie auf jedem Gelände lesbar sind.

Alle Muster liegen fest an jeder Wabe (kein Zufall): Dasselbe Bild sieht
bei jedem Zeichnen gleich aus.
"""

import itertools
from collections.abc import Iterable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF

from mapcaster.domain.hex_map import (
    HexMap,
    HexTerrain,
    Site,
    Way,
    hex_center,
    hex_corners,
    image_size,
)

COLORS = {
    HexTerrain.SEA: QColor("#4a7aa6"),
    HexTerrain.PLAINS: QColor("#b9c97c"),
    HexTerrain.FOREST: QColor("#6b9450"),
    HexTerrain.HILLS: QColor("#b3a463"),
    HexTerrain.MOUNTAINS: QColor("#958a7a"),
    HexTerrain.SWAMP: QColor("#76865a"),
    HexTerrain.DESERT: QColor("#e2c98b"),
    HexTerrain.SNOW: QColor("#eef2f5"),
}
INK = QColor("#2f2a24")
COAST = QColor("#24384d")
GRID = QColor(40, 35, 30, 45)
SITE_BACKGROUND = QColor("#f6efdd")
RIVER = QColor("#3c6f9f")
ROAD = QColor("#7a5a32")
# So weit (Anteil der Wabengröße) schlängelt sich ein Fluss zur Seite.
MEANDER_SHARE = 0.22
LABEL_HALO = QColor(246, 239, 221, 230)
# Ab dieser Wabengröße (Pixel) lohnen sich Muster und Namen.
MIN_DETAIL_SIZE = 9.0
# So weit (in Wabengrößen) reicht eine Änderung ins Bild: Nachbarn, Küsten, Namen.
LABEL_REACH = 3.0


def render_hex_map(hex_map: HexMap, size: float, *, grid: bool = True) -> QImage:
    """Die ganze Weltkarte als Bild; ``size`` = Abstand Mitte bis Spitze in Pixeln."""
    width, height = image_size(hex_map.columns, hex_map.rows, size)
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(COLORS[HexTerrain.SEA])
    _paint_area(image, hex_map, size, None, grid=grid)
    return image


def update_hex_image(
    image: QImage,
    hex_map: HexMap,
    size: float,
    changed: Iterable[tuple[int, int]],
    *,
    grid: bool = True,
) -> None:
    """Zeichnet nur die Umgebung geänderter Waben neu (schnell beim Malen großer Karten)."""
    cells = list(changed)
    if not cells:
        return
    xs, ys = zip(*(hex_center(c, r, size) for c, r in cells), strict=True)
    # Nachbarn, Küsten und Namen reichen über die Wabe hinaus.
    margin = size * LABEL_REACH
    area = QRectF(
        min(xs) - margin,
        min(ys) - margin,
        max(xs) - min(xs) + 2 * margin,
        max(ys) - min(ys) + 2 * margin,
    )
    _paint_area(image, hex_map, size, area, grid=grid)


def _paint_area(
    image: QImage, hex_map: HexMap, size: float, area: QRectF | None, *, grid: bool
) -> None:
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, on=True)
    if area is not None:
        painter.setClipRect(area)
        painter.fillRect(area, COLORS[HexTerrain.SEA])
    detail = size >= MIN_DETAIL_SIZE
    reach = None if area is None else area.adjusted(-2 * size, -2 * size, 2 * size, 2 * size)
    font_px = _label_font(size).pixelSize()

    def inside(column: int, row: int, rect: QRectF | None) -> bool:
        return rect is None or rect.contains(QPointF(*hex_center(column, row, size)))

    cells = [
        (column, row)
        for row in range(hex_map.rows)
        for column in range(hex_map.columns)
        if inside(column, row, reach)
    ]
    for column, row in cells:
        _paint_cell(painter, hex_map, column, row, size, detail=detail, grid=grid)
    _paint_coasts(painter, hex_map, size, cells)
    # Immer ganze Linienzüge: Die Kurven hängen von den Nachbarn ab, Teilstücke gäben Knicke.
    for way in (Way.RIVER, Way.ROAD):
        _paint_ways(painter, way, sorted(hex_map.ways(way)), size)
    for (column, row), site in hex_map.sites().items():
        if inside(column, row, reach):
            _paint_site(painter, site, *hex_center(column, row, size), size)
    if detail:
        for (column, row), text in hex_map.labels().items():
            if area is None or _label_rect(text, column, row, size, font_px).intersects(area):
                _paint_label(painter, text, *hex_center(column, row, size), size)
    painter.end()


def _polygon(points: list[tuple[float, float]]) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in points])


def _paint_cell(  # noqa: PLR0913 - eine Wabe braucht ihre Lage und Art
    painter: QPainter,
    hex_map: HexMap,
    column: int,
    row: int,
    size: float,
    *,
    detail: bool,
    grid: bool,
) -> None:
    terrain = hex_map.terrain(column, row)
    corners = hex_corners(column, row, size)
    painter.setPen(QPen(GRID, max(0.6, size * 0.04)) if grid else Qt.PenStyle.NoPen)
    painter.setBrush(COLORS[terrain])
    painter.drawPolygon(_polygon(corners))
    if detail:
        cx, cy = hex_center(column, row, size)
        PATTERNS[terrain](painter, cx, cy, size)


# --- Muster je Gelände -----------------------------------------------------


def _pen(color: QColor, size: float, share: float = 0.06) -> QPen:
    pen = QPen(color, max(1.0, size * share))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _sea(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(_pen(QColor(255, 255, 255, 70), size, 0.05))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for dx, dy in ((-0.3, -0.15), (0.25, 0.3)):
        x, y, r = cx + dx * size, cy + dy * size, size * 0.18
        painter.drawArc(QRectF(x - r, y - r / 2, r, r), 0, 180 * 16)
        painter.drawArc(QRectF(x, y - r / 2, r, r), 0, 180 * 16)


def _plains(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(_pen(QColor("#8d9d55"), size, 0.05))
    for dx, dy in ((-0.35, 0.2), (0.3, -0.25), (0.1, 0.35)):
        x, y = cx + dx * size, cy + dy * size
        painter.drawLine(QPointF(x, y), QPointF(x - size * 0.06, y - size * 0.14))
        painter.drawLine(QPointF(x, y), QPointF(x + size * 0.06, y - size * 0.14))


def _forest(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(_pen(QColor("#3c5a2c"), size, 0.04))
    for dx, dy in ((-0.32, 0.12), (0.0, -0.2), (0.32, 0.12), (0.0, 0.38)):
        x, y = cx + dx * size, cy + dy * size
        painter.setBrush(QColor("#4c7536"))
        painter.drawEllipse(QPointF(x, y - size * 0.08), size * 0.16, size * 0.18)
        painter.drawLine(QPointF(x, y + size * 0.06), QPointF(x, y + size * 0.16))


def _hills(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(_pen(QColor("#7c6f3c"), size))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for dx, dy in ((-0.25, 0.1), (0.22, -0.12)):
        x, y, w = cx + dx * size, cy + dy * size, size * 0.45
        painter.drawArc(QRectF(x - w / 2, y - w / 3, w, w * 0.7), 0, 180 * 16)


def _mountains(painter: QPainter, cx: float, cy: float, size: float) -> None:
    for dx, scale in ((-0.22, 0.8), (0.18, 1.0)):
        x, base, h = cx + dx * size, cy + 0.3 * size, size * 0.62 * scale
        peak = (x, base - h)
        body = [(x - h * 0.6, base), peak, (x + h * 0.6, base)]
        painter.setPen(_pen(QColor("#4f463c"), size, 0.05))
        painter.setBrush(QColor("#7d7365"))
        painter.drawPolygon(_polygon(body))
        cap = [
            (x - h * 0.2, base - h * 0.66),
            peak,
            (x + h * 0.2, base - h * 0.66),
            (x, base - h * 0.58),
        ]
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#f4f4f0"))
        painter.drawPolygon(_polygon(cap))


def _swamp(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(_pen(QColor("#4f5f3a"), size, 0.05))
    for dx, dy in ((-0.3, 0.15), (0.25, -0.1), (0.0, 0.38)):
        x, y = cx + dx * size, cy + dy * size
        painter.drawLine(QPointF(x - size * 0.14, y), QPointF(x + size * 0.14, y))
        painter.drawLine(QPointF(x, y), QPointF(x, y - size * 0.18))
        painter.drawLine(QPointF(x, y), QPointF(x - size * 0.07, y - size * 0.14))


def _desert(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(_pen(QColor("#b8995a"), size, 0.05))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for dx, dy in ((-0.2, -0.15), (0.2, 0.25)):
        x, y, w = cx + dx * size, cy + dy * size, size * 0.5
        path = QPainterPath(QPointF(x - w / 2, y))
        path.quadTo(QPointF(x, y - w * 0.35), QPointF(x + w / 2, y))
        painter.drawPath(path)


def _snow(painter: QPainter, cx: float, cy: float, size: float) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#b9c6d1"))
    for dx, dy in ((-0.3, -0.1), (0.25, 0.2), (0.05, -0.35), (-0.05, 0.35)):
        painter.drawEllipse(QPointF(cx + dx * size, cy + dy * size), size * 0.05, size * 0.05)


PATTERNS = {
    HexTerrain.SEA: _sea,
    HexTerrain.PLAINS: _plains,
    HexTerrain.FOREST: _forest,
    HexTerrain.HILLS: _hills,
    HexTerrain.MOUNTAINS: _mountains,
    HexTerrain.SWAMP: _swamp,
    HexTerrain.DESERT: _desert,
    HexTerrain.SNOW: _snow,
}


def _paint_coasts(
    painter: QPainter, hex_map: HexMap, size: float, cells: list[tuple[int, int]]
) -> None:
    """Dunkle Linie überall, wo Land an Meer stößt (am Kartenrand nicht)."""
    painter.setPen(_pen(COAST, size, 0.09))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for column, row in cells:
        if hex_map.terrain(column, row) is not HexTerrain.SEA:
            corners = hex_corners(column, row, size)
            for index, neighbor in enumerate(_edge_neighbors(column, row)):
                if hex_map.contains(*neighbor) and hex_map.terrain(*neighbor) is HexTerrain.SEA:
                    first, second = corners[index], corners[(index + 1) % 6]
                    painter.drawLine(QPointF(*first), QPointF(*second))


def _edge_neighbors(column: int, row: int) -> list[tuple[int, int]]:
    """Nachbar hinter jeder Kante, in der Reihenfolge der Ecken (oben rechts zuerst)."""
    shift = row % 2
    return [
        (column + shift, row - 1),  # oben rechts
        (column + 1, row),  # rechts
        (column + shift, row + 1),  # unten rechts
        (column - 1 + shift, row + 1),  # unten links
        (column - 1, row),  # links
        (column - 1 + shift, row - 1),  # oben links
    ]


def _paint_ways(
    painter: QPainter, way: Way, edges: list[tuple[tuple[int, int], tuple[int, int]]], size: float
) -> None:
    """Flüsse breit, blau und geschwungen, Straßen gestrichelt braun; beide als weiche Kurven."""
    if way is Way.RIVER:
        pen = _pen(RIVER, size, 0.17)
    else:
        pen = _pen(ROAD, size, 0.09)
        pen.setStyle(Qt.PenStyle.DashLine)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for chain in _chains(edges):
        points = [QPointF(*hex_center(*cell, size)) for cell in chain]
        if way is Way.RIVER:
            points = _meander(chain, points, size)
        painter.drawPath(_smooth(points))


def _chains(edges: list[tuple[tuple[int, int], tuple[int, int]]]) -> list[list[tuple[int, int]]]:
    """Zerlegt die Verbindungen in Linienzüge: Abzweigungen und Enden sind Grenzen."""
    links: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for first, second in edges:
        links.setdefault(first, []).append(second)
        links.setdefault(second, []).append(first)
    unused = {tuple(sorted(e)) for e in edges}
    chains: list[list[tuple[int, int]]] = []
    # Erst an Enden und Abzweigungen beginnen, dann bleiben nur Ringe übrig.
    starts = [c for c, n in links.items() if len(n) != 2] + sorted(links)  # noqa: PLR2004
    for start in starts:
        for neighbor in sorted(links[start]):
            if tuple(sorted((start, neighbor))) not in unused:
                continue
            chain = [start, neighbor]
            unused.discard(tuple(sorted((start, neighbor))))
            while len(links[chain[-1]]) == 2:  # noqa: PLR2004 - mitten im Linienzug
                following = [c for c in links[chain[-1]] if tuple(sorted((chain[-1], c))) in unused]
                if not following:
                    break
                unused.discard(tuple(sorted((chain[-1], following[0]))))
                chain.append(following[0])
            chains.append(chain)
    return chains


def _meander(cells: list[tuple[int, int]], points: list[QPointF], size: float) -> list[QPointF]:
    """Flüsse: zwischen zwei Waben ein fester, leichter Schlenker (kein Zufall)."""
    result = [points[0]]
    for (a, b), (pa, pb) in zip(itertools.pairwise(cells), itertools.pairwise(points), strict=True):
        # Richtung und Seite aus der festen Reihenfolge der beiden Waben: So biegt
        # der Fluss gleich, egal von welchem Ende aus er gezeichnet wird.
        low, high = (pa, pb) if a <= b else (pb, pa)
        first, second = min(a, b), max(a, b)
        dx, dy = high.x() - low.x(), high.y() - low.y()
        length = max(1e-6, (dx * dx + dy * dy) ** 0.5)
        side = 1 if (first[0] * 7 + first[1] * 13 + second[0] * 3 + second[1] * 5) % 2 else -1
        shift = side * size * MEANDER_SHARE
        middle = QPointF(
            (pa.x() + pb.x()) / 2 - dy / length * shift, (pa.y() + pb.y()) / 2 + dx / length * shift
        )
        result.extend((middle, pb))
    return result


def _smooth(points: list[QPointF]) -> QPainterPath:
    """Weiche Kurve durch die Punkte; vorwärts und rückwärts gezeichnet gleich.

    Gerade bis zur ersten Mitte, dann Bögen von Mitte zu Mitte mit dem Punkt
    dazwischen als Zug, zuletzt gerade zum Ende.
    """
    path = QPainterPath(points[0])
    if len(points) == 2:  # noqa: PLR2004 - eine Strecke
        path.lineTo(points[1])
        return path

    def middle(a: QPointF, b: QPointF) -> QPointF:
        return QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)

    path.lineTo(middle(points[0], points[1]))
    for current, following in itertools.pairwise(points[1:]):
        path.quadTo(current, middle(current, following))
    path.lineTo(points[-1])
    return path


# --- Orte und Namen ---------------------------------------------------------


def _paint_site(painter: QPainter, site: Site, cx: float, cy: float, size: float) -> None:
    radius = size * 0.42
    painter.setPen(_pen(INK, size, 0.05))
    painter.setBrush(SITE_BACKGROUND)
    painter.drawEllipse(QPointF(cx, cy), radius, radius)
    painter.setPen(_pen(INK, size, 0.06))
    painter.setBrush(INK)
    SITE_ICONS[site](painter, cx, cy, radius)


def _city(painter: QPainter, cx: float, cy: float, r: float) -> None:
    for dx, h in ((-0.42, 0.5), (0.0, 0.85), (0.42, 0.6)):
        x = cx + dx * r
        painter.drawRect(QRectF(x - r * 0.17, cy + r * 0.45 - h * r, r * 0.34, h * r))


def _village(painter: QPainter, cx: float, cy: float, r: float) -> None:
    painter.drawRect(QRectF(cx - r * 0.38, cy - r * 0.05, r * 0.76, r * 0.5))
    painter.drawPolygon(
        _polygon([(cx - r * 0.5, cy - r * 0.05), (cx, cy - r * 0.5), (cx + r * 0.5, cy - r * 0.05)])
    )


def _castle(painter: QPainter, cx: float, cy: float, r: float) -> None:
    painter.drawRect(QRectF(cx - r * 0.5, cy - r * 0.2, r, r * 0.65))
    for dx in (-0.5, -0.1, 0.3):
        painter.drawRect(QRectF(cx + dx * r, cy - r * 0.45, r * 0.2, r * 0.25))


def _tower(painter: QPainter, cx: float, cy: float, r: float) -> None:
    painter.drawRect(QRectF(cx - r * 0.2, cy - r * 0.35, r * 0.4, r * 0.8))
    painter.drawPolygon(
        _polygon([(cx - r * 0.3, cy - r * 0.35), (cx, cy - r * 0.7), (cx + r * 0.3, cy - r * 0.35)])
    )


def _temple(painter: QPainter, cx: float, cy: float, r: float) -> None:
    painter.drawPolygon(
        _polygon(
            [(cx - r * 0.55, cy - r * 0.25), (cx, cy - r * 0.6), (cx + r * 0.55, cy - r * 0.25)]
        )
    )
    for dx in (-0.4, 0.0, 0.4):
        painter.drawRect(QRectF(cx + dx * r - r * 0.07, cy - r * 0.2, r * 0.14, r * 0.55))
    painter.drawRect(QRectF(cx - r * 0.55, cy + r * 0.35, r * 1.1, r * 0.12))


def _ruin(painter: QPainter, cx: float, cy: float, r: float) -> None:
    painter.drawRect(QRectF(cx - r * 0.45, cy - r * 0.1, r * 0.18, r * 0.55))
    painter.drawRect(QRectF(cx + r * 0.25, cy - r * 0.35, r * 0.18, r * 0.8))
    painter.drawLine(QPointF(cx - r * 0.5, cy + r * 0.45), QPointF(cx + r * 0.5, cy + r * 0.45))


def _cave(painter: QPainter, cx: float, cy: float, r: float) -> None:
    path = QPainterPath(QPointF(cx - r * 0.5, cy + r * 0.4))
    path.cubicTo(
        QPointF(cx - r * 0.5, cy - r * 0.55),
        QPointF(cx + r * 0.5, cy - r * 0.55),
        QPointF(cx + r * 0.5, cy + r * 0.4),
    )
    path.closeSubpath()
    painter.drawPath(path)


def _port(painter: QPainter, cx: float, cy: float, r: float) -> None:
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawLine(QPointF(cx, cy - r * 0.45), QPointF(cx, cy + r * 0.45))
    painter.drawLine(QPointF(cx - r * 0.25, cy - r * 0.25), QPointF(cx + r * 0.25, cy - r * 0.25))
    painter.drawArc(QRectF(cx - r * 0.45, cy - r * 0.1, r * 0.9, r * 0.6), 180 * 16, 180 * 16)
    painter.drawEllipse(QPointF(cx, cy - r * 0.55), r * 0.1, r * 0.1)


SITE_ICONS = {
    Site.CITY: _city,
    Site.VILLAGE: _village,
    Site.CASTLE: _castle,
    Site.TOWER: _tower,
    Site.TEMPLE: _temple,
    Site.RUIN: _ruin,
    Site.CAVE: _cave,
    Site.PORT: _port,
}


def _label_font(size: float) -> QFont:
    font = QFont()
    font.setFamilies(["Georgia", "Times New Roman", "DejaVu Serif", "serif"])
    font.setBold(True)
    font.setPixelSize(max(9, round(size * 0.42)))
    return font


def _label_rect(text: str, column: int, row: int, size: float, font_px: int) -> QRectF:
    """Großzügige Fläche, die der Name belegt (breite Schriften eingerechnet)."""
    cx, cy = hex_center(column, row, size)
    width = len(text) * font_px * 0.8 + 2 * size
    return QRectF(cx - width / 2, cy - size, width, size * 2.5 + font_px)


def _paint_label(painter: QPainter, text: str, cx: float, cy: float, size: float) -> None:
    font = _label_font(size)
    path = QPainterPath()
    width = len(text) * font.pixelSize() * 0.55
    path.addText(QPointF(cx - width / 2, cy + size * 0.95), font, text)
    # Text mittig unter die Wabe schieben (die Schätzung oben ist nur grob).
    bounds = path.boundingRect()
    path.translate(cx - bounds.center().x(), 0)
    halo = QPen(LABEL_HALO, max(2.0, size * 0.14))
    halo.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(halo)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(INK)
    painter.drawPath(path)
