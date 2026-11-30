"""Anwendungsfall: eine Karte laden und alle Ansichten darüber informieren."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from mapcaster.domain.battle_map import BattleMap, is_supported_map_file

logger = logging.getLogger(__name__)

MapListener = Callable[[BattleMap], None]


class MapLoadError(Exception):
    """Die Karte konnte nicht geladen werden. Die Meldung ist für den Nutzer gedacht."""


class ImageSizeReader(Protocol):
    """Liest die Pixelgröße einer Bilddatei.

    Die Anwendungsschicht kennt kein Qt; die UI-Schicht liefert die
    Umsetzung (:class:`mapcaster.ui.qt_images.QtImageSizeReader`).
    """

    def read_size(self, path: Path) -> tuple[int, int]:
        """Gibt (Breite, Höhe) zurück.

        Raises:
            MapLoadError: Wenn die Datei kein lesbares Bild ist.
        """
        ...


class MapSession:
    """Hält die aktuelle Karte und meldet Wechsel an alle Zuhörer."""

    def __init__(self, reader: ImageSizeReader) -> None:
        """Startet ohne Karte.

        Args:
            reader: Liest die Bildgröße beim Laden.
        """
        self._reader = reader
        self._map: BattleMap | None = None
        self._listeners: list[MapListener] = []

    @property
    def current_map(self) -> BattleMap | None:
        """Die geladene Karte oder ``None``."""
        return self._map

    def add_listener(self, listener: MapListener) -> None:
        """Registriert eine Funktion, die nach jedem Kartenwechsel aufgerufen wird.

        Args:
            listener: Bekommt die neue Karte übergeben.
        """
        self._listeners.append(listener)

    def load_map(self, path: Path) -> BattleMap:
        """Lädt eine Karte und informiert alle Zuhörer.

        Schlägt das Laden fehl - auch wenn erst ein Zuhörer beim Anzeigen
        scheitert -, bleibt die bisherige Karte erhalten.

        Args:
            path: Pfad der Bilddatei.

        Returns:
            Die neue Karte.

        Raises:
            MapLoadError: Datei fehlt, falscher Typ oder kein lesbares Bild.
        """
        if not path.is_file():
            msg = f"Die Datei '{path}' gibt es nicht."
            raise MapLoadError(msg)
        if not is_supported_map_file(path):
            msg = f"'{path.name}' ist kein unterstütztes Kartenbild (PNG, JPG, WEBP)."
            raise MapLoadError(msg)

        width, height = self._reader.read_size(path)
        battle_map = BattleMap(source=path, width=width, height=height)

        previous = self._map
        self._map = battle_map
        try:
            for listener in self._listeners:
                listener(battle_map)
        except MapLoadError:
            self._map = previous
            raise
        logger.info("Karte geladen: %s (%dx%d)", path, width, height)
        return battle_map
