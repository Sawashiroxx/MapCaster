"""Erzeugt die Beispielkarte "Die versunkene Gruft".

Die Karte ist eine normale Baukasten-Karte: Sie wird hier Feld für Feld
festgelegt und mit demselben Zeichner gemalt wie alles aus dem Baukasten
(ohne fremde Grafiken, also frei von Rechten Dritter).

Aufruf aus dem Projektordner:

    uv run python packaging/make_sample_map.py

Ergebnis in ``src/mapcaster/ui/assets``:

- ``beispielkarte.png``: die Karte (25 x 18 Felder zu je 100 px)
- ``beispielkarte.mcmap``: dieselbe Karte zum Weiterbauen im Baukasten
"""

import json
import sys
from pathlib import Path

from PySide6.QtGui import QGuiApplication

from mapcaster.domain.tile_map import Prop, Terrain, TileMap
from mapcaster.ui.tile_renderer import render_tile_map

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "mapcaster" / "ui" / "assets"
OUTPUT = ASSETS / "beispielkarte.png"
OUTPUT_PROJECT = ASSETS / "beispielkarte.mcmap"
COLUMNS = 25
ROWS = 18
CELL_PX = 100

# Räume und Gänge: (Untergrund, erste Spalte, erste Zeile, Breite, Höhe).
AREAS = (
    (Terrain.STONE, 2, 2, 8, 7),  # Eingangshalle
    (Terrain.STONE, 10, 4, 5, 2),  # Gang zur Gruft
    (Terrain.STONE, 15, 1, 8, 8),  # Gruft
    (Terrain.STONE, 18, 9, 2, 3),  # Gang zum See
    (Terrain.STONE, 11, 12, 12, 5),  # Höhle mit See
    (Terrain.WOOD, 2, 11, 6, 6),  # Schatzkammer
    (Terrain.STONE, 8, 13, 3, 2),  # Gang zur Schatzkammer
)
# Der See: je Zeile die Spalten mit Wasser.
LAKE = {
    13: range(14, 18),
    14: range(13, 20),
    15: range(13, 20),
    16: range(14, 19),
}
GRASS = ((20, 14), (21, 14), (21, 15), (20, 16), (21, 16), (22, 16))
PROPS = (
    (Prop.DOOR, 10, 4),
    (Prop.DOOR, 10, 5),
    (Prop.DOOR, 18, 9),
    (Prop.DOOR, 19, 9),
    (Prop.DOOR, 8, 13),
    (Prop.DOOR, 8, 14),
    (Prop.PILLAR, 16, 2),
    (Prop.PILLAR, 21, 2),
    (Prop.PILLAR, 16, 7),
    (Prop.PILLAR, 21, 7),
    (Prop.TORCH, 2, 2),
    (Prop.TORCH, 9, 2),
    (Prop.TORCH, 15, 1),
    (Prop.TORCH, 22, 1),
    (Prop.TORCH, 2, 11),
    (Prop.TORCH, 22, 12),
    (Prop.CHEST, 3, 12),
    (Prop.CHEST, 6, 15),
    (Prop.STAIRS, 8, 7),
    (Prop.RUBBLE, 2, 7),
    (Prop.RUBBLE, 3, 8),
    (Prop.RUBBLE, 2, 8),
    (Prop.RUBBLE, 12, 16),
)


def build() -> TileMap:
    """Legt die Beispielkarte Feld für Feld an."""
    tile_map = TileMap(COLUMNS, ROWS)
    for terrain, left, top, width, height in AREAS:
        for row in range(top, top + height):
            for column in range(left, left + width):
                tile_map.set_terrain(column, row, terrain)
    for row, columns in LAKE.items():
        for column in columns:
            tile_map.set_terrain(column, row, Terrain.WATER)
    for column, row in GRASS:
        tile_map.set_terrain(column, row, Terrain.GRASS)
    for prop, column, row in PROPS:
        if not tile_map.set_prop(column, row, prop):
            msg = f"{prop.value} bei ({column}, {row}) liegt auf Fels."
            raise ValueError(msg)
    return tile_map


def main() -> int:
    """Erzeugt Bild und Baukasten-Datei.

    PNG statt WEBP/JPG: Das kann Qt ohne Zusatz-Plugin, die Karte öffnet sich
    also auch dann, wenn im Windows-Programm ein Bild-Plugin fehlt.
    """
    _app = QGuiApplication(sys.argv[:1])
    tile_map = build()
    # Ohne gemalte Türen: MapCaster legt die Türen der Beispielkarte als Overlay darüber.
    if not render_tile_map(tile_map, CELL_PX, doors=False).save(str(OUTPUT)):
        sys.stderr.write(f"Konnte {OUTPUT} nicht speichern.\n")
        return 1
    OUTPUT_PROJECT.write_text(
        json.dumps(tile_map.to_dict(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    sys.stdout.write(f"Gespeichert: {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
