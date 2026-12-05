"""Anwendungsfall: Szenen festhalten und wiederherstellen.

Eine Szene fasst Karte, Nebel, Raster und Ausschnitt zusammen. Gespeichert
wird sie von der Persistenzschicht; hier geht es nur darum, den Stand aus den
laufenden Werkzeugen zu holen und wieder hineinzuspielen.
"""

import logging

from mapcaster.application.effect_board import EffectBoard
from mapcaster.application.fog_tools import FogEditor
from mapcaster.application.initiative_board import InitiativeBoard
from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.application.notice_memory import NoticeMemory
from mapcaster.application.table_view import TableView
from mapcaster.application.token_board import TokenBoard, TokenError
from mapcaster.application.travel_board import TravelBoard
from mapcaster.application.wall_board import WallBoard, WallError
from mapcaster.domain.scene import Scene

logger = logging.getLogger(__name__)


class SceneError(Exception):
    """Szene ließ sich nicht wiederherstellen. Die Meldung ist für den Nutzer."""


class SceneKeeper:
    """Verbindet Kartensitzung, Nebel und Tischansicht zu einer Szene."""

    def __init__(  # noqa: PLR0913 - ein Werkzeug je Teil der Szene
        self,
        session: MapSession,
        fog: FogEditor,
        table: TableView,
        tokens: TokenBoard,
        walls: WallBoard,
        *,
        initiative: InitiativeBoard | None = None,
        notices: NoticeMemory | None = None,
        travel: TravelBoard | None = None,
        effects: EffectBoard | None = None,
    ) -> None:
        """Merkt sich die Werkzeuge der laufenden Sitzung."""
        self._session = session
        self._fog = fog
        self._table = table
        self._tokens = tokens
        self._walls = walls
        self._initiative = initiative or InitiativeBoard()
        self._notices = notices or NoticeMemory()
        self._travel = travel or TravelBoard()
        self._effects = effects or EffectBoard(self._initiative)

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
            walls=self._walls.walls,
            darkness=state.darkness,
            initiative=self._initiative.state,
            # Nur, was noch auf der Karte steht: Eine neue Figur kann die Nummer erben.
            noticed=tuple(
                sorted(self._notices.noticed & {t.token_id for t in self._tokens.tokens})
            ),
            world=self._travel.world,
            route=self._travel.route,
            effects=self._effects.effects,
        )

    def apply(self, scene: Scene) -> bool:
        """Lädt die Karte der Szene und stellt den gespeicherten Stand wieder her.

        Raster, Ausschnitt, Token, Wände und Nebel.

        Returns:
            ``True``, wenn auch der Nebel wiederhergestellt wurde. ``False``,
            wenn der alte Nebel nicht zur Karte passt (z. B. andere Größe):
            Dann ist die Karte komplett verdeckt.

        Raises:
            SceneError: Die Karte der Szene lässt sich nicht laden (die bisher
                geladene Karte bleibt dann erhalten) oder Figuren bzw. Wände sind ungültig.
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
        self._table.set_darkness(scene.darkness)
        try:
            # Wände zuerst: Wer auf neue Figuren hört (Sicht, Wahrnehmung), rechnet mit ihnen.
            self._walls.restore(scene.walls)
            # Vor den Figuren: Sonst meldet sich beim Laden jede Falle noch einmal.
            self._notices.restore(set(scene.noticed) & {t.token_id for t in scene.tokens})
            self._tokens.restore(scene.tokens)
            self._initiative.restore(scene.initiative, (t.token_id for t in scene.tokens))
            self._travel.restore(scene.world, scene.route)
            self._effects.restore(scene.effects)
        except (TokenError, WallError) as error:
            msg = f"Figuren oder Wände der Szene sind ungültig: {error}"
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
        try:
            self._fog.restore(scene.fog)
        except ValueError as error:
            logger.warning("Nebel der Szene passt nicht, bleibt zu: %s", error)
            return False
        logger.info("Szene wiederhergestellt: %s", scene.map_path)
        return True
