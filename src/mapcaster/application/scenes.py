"""Anwendungsfall: Szenen festhalten und wiederherstellen.

Eine Szene fasst Karte, Nebel, Raster und Ausschnitt zusammen. Gespeichert
wird sie von der Persistenzschicht; hier geht es nur darum, den Stand aus den
laufenden Werkzeugen zu holen und wieder hineinzuspielen.
"""

import logging

from mapcaster.application.fog_tools import FogEditor
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.table_view import TableView
from mapcaster.application.token_board import TokenBoard, TokenError
from mapcaster.domain.scene import Scene

logger = logging.getLogger(__name__)


class SceneError(Exception):
    """Szene ließ sich nicht wiederherstellen. Die Meldung ist für den Nutzer."""


class SceneKeeper:
    """Verbindet Kartensitzung, Nebel und Tischansicht zu einer Szene."""

    def __init__(
        self, session: MapSession, fog: FogEditor, table: TableView, tokens: TokenBoard
    ) -> None:
        """Merkt sich die Werkzeuge der laufenden Sitzung."""
        self._session = session
        self._fog = fog
        self._table = table
        self._tokens = tokens

    def capture(self) -> Scene | None:
        """Hält den aktuellen Stand fest; ohne Karte ``None``."""
        battle_map = self._session.current_map
        layer = self._fog.fog
        if battle_map is None or layer is None:
            return None
        state = self._table.state
        return Scene(
            map_path=battle_map.source,
            map_size=(battle_map.width, battle_map.height),
            grid=state.grid,
            show_grid=state.show_grid,
            true_scale=state.true_scale,
            center=state.center,
            fog=layer.snapshot(),
            tokens=self._tokens.tokens,
        )

    def apply(self, scene: Scene) -> bool:
        """Lädt die Karte der Szene und stellt Raster, Ausschnitt, Token und Nebel wieder her.

        Returns:
            ``True``, wenn auch der Nebel wiederhergestellt wurde. ``False``,
            wenn sich die Größe der Karte geändert hat: Dann passt der alte
            Nebel nicht und die Karte ist komplett verdeckt.

        Raises:
            SceneError: Die Karte der Szene lässt sich nicht laden (die bisher
                geladene Karte bleibt dann erhalten) oder die Figuren sind ungültig.
        """
        try:
            battle_map = self._session.load_map(scene.map_path)
        except MapLoadError as error:
            msg = f"Die Karte der Szene lässt sich nicht öffnen: {error}"
            raise SceneError(msg) from error
        # Erst nach dem Laden: Das Laden setzt den Ausschnitt auf die Kartenmitte.
        self._table.restore(
            scene.grid, show_grid=scene.show_grid, true_scale=scene.true_scale, center=scene.center
        )
        try:
            self._tokens.restore(scene.tokens)
        except TokenError as error:
            msg = f"Die Figuren der Szene sind ungültig: {error}"
            raise SceneError(msg) from error
        if (battle_map.width, battle_map.height) != scene.map_size:
            logger.warning(
                "Karte %s hat jetzt %dx%d statt %dx%d, Nebel zurückgesetzt.",
                battle_map.source,
                battle_map.width,
                battle_map.height,
                *scene.map_size,
            )
            return False
        self._fog.restore(scene.fog)
        logger.info("Szene wiederhergestellt: %s", scene.map_path)
        return True
