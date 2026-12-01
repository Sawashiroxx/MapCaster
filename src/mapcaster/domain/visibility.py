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
from collections.abc import Iterable, Sequence

from mapcaster.domain.wall import Wall

# Strahlen für den Kreisrand, wo keine Wand ist (64 = Kanten kaum sichtbar).
CIRCLE_RAYS = 64
# Winkelversatz knapp an Wandecken vorbei, damit der Strahl dahinter weiterläuft.
CORNER_OFFSET = 1e-4
_PARALLEL = 1e-12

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
    angles = [2 * math.pi * i / CIRCLE_RAYS for i in range(CIRCLE_RAYS)]
    for wall in near:
        for px, py in ((wall.x0, wall.y0), (wall.x1, wall.y1)):
            if math.hypot(px - x, py - y) > radius:
                continue
            angle = math.atan2(py - y, px - x)
            angles += [angle - CORNER_OFFSET, angle, angle + CORNER_OFFSET]
    angles.sort()
    return tuple(_cast(x, y, angle, near, radius) for angle in angles)


def _cast(x: float, y: float, angle: float, walls: Sequence[Wall], radius: float) -> Point:
    dx, dy = math.cos(angle), math.sin(angle)
    nearest = radius
    for wall in walls:
        sx, sy = wall.x1 - wall.x0, wall.y1 - wall.y0
        denominator = dx * sy - dy * sx
        if abs(denominator) < _PARALLEL:
            continue
        along_ray = ((wall.x0 - x) * sy - (wall.y0 - y) * sx) / denominator
        along_wall = ((wall.x0 - x) * dy - (wall.y0 - y) * dx) / denominator
        if 0 < along_ray < nearest and 0 <= along_wall <= 1:
            nearest = along_ray
    return x + dx * nearest, y + dy * nearest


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
