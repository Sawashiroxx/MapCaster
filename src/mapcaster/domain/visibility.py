"""Sicht: Was sieht ein Punkt (Figur, Fackel), wenn Wände im Weg stehen?

Ergebnis ist ein **Sichtpolygon**: die Fläche, die vom Punkt aus ohne Wand
dazwischen erreichbar ist, begrenzt auf einen Radius. Grundlage für Licht
(Schatten an Wänden) und dafür, dass sich der Nebel um Figuren selbst lichtet.

Verfahren (üblich für 2D-Sicht): Strahlen zu allen Wandenden und knapp
links/rechts daran vorbei, dazu gleichmäßig verteilte Strahlen für den
Kreisrand. Jeder Strahl endet an der nächsten Wand oder am Radius.

Alle Koordinaten sind Kartenpixel.
"""

import math
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Sequence
from itertools import chain

from mapcaster.domain.wall import Wall

# Strahlen für den Kreisrand, wo keine Wand ist (64 = Kanten kaum sichtbar).
CIRCLE_RAYS = 64
# Winkelversatz knapp an Wandecken vorbei, damit der Strahl dahinter weiterläuft.
CORNER_OFFSET = 1e-4
_PARALLEL = 1e-12
# Wände reichen in der Rechnung minimal über ihre Enden hinaus (Kartenpixel). Sonst
# entwischen Strahlen durch Rundung genau dort, wo zwei Wände zusammenstoßen.
_END_OVERLAP = 1e-6
_FULL_TURN = 2 * math.pi
# Näher dran (Kartenpixel) zählt als Berührung: Dann werden alle Strahlen geprüft.
_TOUCHING = 1e-3
_ANGLE_MARGIN = 1e-9

Point = tuple[float, float]


def visibility_polygon(
    x: float, y: float, walls: Iterable[Wall], radius: float
) -> tuple[Point, ...]:
    """Sichtpolygon um (x, y), höchstens ``radius`` weit.

    Args:
        x: Standpunkt waagrecht.
        y: Standpunkt senkrecht.
        walls: Alle Wände; offene Türen werden übersprungen.
        radius: Sichtweite in Kartenpixeln.

    Returns:
        Eckpunkte gegen den Uhrzeigersinn (mathematisch, nach Winkel sortiert).

    Raises:
        ValueError: Radius nicht positiv oder keine endliche Zahl.
    """
    if not (math.isfinite(radius) and radius > 0):
        msg = "Sichtweite muss eine positive Zahl sein."
        raise ValueError(msg)
    # Nur Wände, die überhaupt in Reichweite liegen, und die Sicht aufhalten.
    near = [w for w in walls if w.blocks_sight and w.distance_to(x, y) <= radius]
    angles = [_FULL_TURN * i / CIRCLE_RAYS for i in range(CIRCLE_RAYS)]
    corners = {end for wall in near for end in ((wall.x0, wall.y0), (wall.x1, wall.y1))}
    for px, py in corners:
        if math.hypot(px - x, py - y) > radius:
            continue
        angle = math.atan2(py - y, px - x)
        angles += [(angle + turn) % _FULL_TURN for turn in (-CORNER_OFFSET, 0.0, CORNER_OFFSET)]
    angles.sort()
    directions = [(math.cos(angle), math.sin(angle)) for angle in angles]
    reach = [radius] * len(angles)
    for wall in near:
        _shorten(reach, angles, directions, wall, (x, y))
    return tuple(
        (x + dx * length, y + dy * length)
        for (dx, dy), length in zip(directions, reach, strict=True)
    )


def _shorten(
    reach: list[float],
    angles: Sequence[float],
    directions: Sequence[Point],
    wall: Wall,
    origin: Point,
) -> None:
    """Kürzt alle Strahlen, die auf die Wand treffen.

    Geprüft werden nur die Strahlen im Winkel, unter dem die Wand erscheint.
    Jeden Strahl gegen jede Wand zu rechnen, dauerte bei großen Karten mehrere
    Sekunden.
    """
    rx, ry = wall.x0 - origin[0], wall.y0 - origin[1]
    sx, sy = wall.x1 - wall.x0, wall.y1 - wall.y0
    overlap = _END_OVERLAP / wall.length
    for index in _rays_towards(angles, wall, origin):
        dx, dy = directions[index]
        denominator = dx * sy - dy * sx
        if abs(denominator) < _PARALLEL:
            continue
        along_ray = (rx * sy - ry * sx) / denominator
        along_wall = (rx * dy - ry * dx) / denominator
        if 0 < along_ray < reach[index] and -overlap <= along_wall <= 1 + overlap:
            reach[index] = along_ray


def _rays_towards(angles: Sequence[float], wall: Wall, origin: Point) -> Iterable[int]:
    """Nummern der Strahlen, die die Wand treffen können (eher ein paar zu viel)."""
    x, y = origin
    nearest = wall.distance_to(x, y)
    if nearest < _TOUCHING:
        return range(len(angles))
    start = math.atan2(wall.y0 - y, wall.x0 - x)
    # Kürzerer Weg zum anderen Ende: Eine Wand erscheint nie breiter als 180 Grad.
    width = (math.atan2(wall.y1 - y, wall.x1 - x) - start + math.pi) % _FULL_TURN - math.pi
    margin = _END_OVERLAP / nearest + _ANGLE_MARGIN
    low = (start + min(0.0, width) - margin) % _FULL_TURN
    high = low + abs(width) + 2 * margin
    first = bisect_left(angles, low)
    if high < _FULL_TURN:
        return range(first, bisect_right(angles, high))
    # Der Winkel geht über die Nullrichtung hinweg.
    return chain(range(first, len(angles)), range(bisect_right(angles, high - _FULL_TURN)))


def polygon_contains(polygon: Sequence[Point], x: float, y: float) -> bool:
    """Ob der Punkt im Polygon liegt (Strahl-Kreuzungs-Regel)."""
    inside = False
    count = len(polygon)
    for index in range(count):
        x0, y0 = polygon[index]
        x1, y1 = polygon[(index + 1) % count]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside
