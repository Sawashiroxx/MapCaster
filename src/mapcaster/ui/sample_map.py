"""Die mitgelieferte Beispielkarte "Die versunkene Gruft".

Erzeugt mit ``packaging/make_sample_map.py``: 25 x 18 Felder zu je 100 px,
passt also zur Standard-Feldgröße des Rasters. Liegt als Paketdaten unter
``mapcaster/ui/assets``.
"""

from importlib.resources import files
from pathlib import Path

SAMPLE_MAP_FILE = "beispielkarte.png"
# Dieselbe Karte als Baukasten-Datei, zum Weiterbauen.
SAMPLE_PROJECT_FILE = "beispielkarte.mcmap"
SAMPLE_MAP_CELL_PX = 100


def sample_map_path() -> Path:
    """Pfad der Beispielkarte.

    MapCaster wird als normaler Ordner installiert (uv bzw. PyInstaller
    ``--onedir``), die Datei liegt also wirklich auf der Festplatte.
    """
    return Path(str(files("mapcaster.ui").joinpath("assets", SAMPLE_MAP_FILE)))


def sample_project_path() -> Path:
    """Pfad der Beispielkarte als Baukasten-Datei (``.mcmap``)."""
    return Path(str(files("mapcaster.ui").joinpath("assets", SAMPLE_PROJECT_FILE)))
