"""MapCaster - projiziert D&D-Battlemaps per Beamer auf den Spieltisch.

Paketaufbau (Abhängigkeiten zeigen nur nach innen):

* ``domain``      - reine Spiellogik ohne UI und ohne Dateizugriff
* ``application`` - Anwendungsfälle, die die Domäne nutzen
* ``persistence`` - Lesen und Schreiben von Dateien
* ``ui``          - Qt-Oberfläche (DM-Fenster und Beamer-Fenster)
"""

from importlib.metadata import version

# Die Version steht nur an einer Stelle (pyproject.toml) und wird hier ausgelesen.
__version__ = version("mapcaster")
