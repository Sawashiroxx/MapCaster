"""Tests für das gemeinsame Rückgängig."""

from pathlib import Path

from mapcaster.application.area_board import AreaBoard
from mapcaster.application.fog_tools import FogEditor
from mapcaster.application.token_board import TokenBoard
from mapcaster.application.undo_log import MAX_ENTRIES, UndoLog
from mapcaster.application.wall_board import WallBoard
from mapcaster.domain.area import AreaShape
from mapcaster.domain.battle_map import BattleMap
from mapcaster.domain.grid import GridSpec

MAP = BattleMap(Path("a.png"), 1000, 800)


class Tools:
    def __init__(self) -> None:
        self.fog, self.tokens = FogEditor(), TokenBoard()
        self.walls, self.areas = WallBoard(), AreaBoard()
        self.log = UndoLog(self.fog, self.tokens, self.walls, self.areas)
        for tool in (self.fog, self.tokens, self.walls, self.areas):
            tool.start_new_map(MAP)

    def revealed(self) -> float:
        assert self.fog.fog is not None
        return self.fog.fog.revealed_fraction()


def test_last_action_first_across_all_tools() -> None:
    t = Tools()
    t.fog.reveal_all()
    t.tokens.add("Ork", size=1.0, color="#c0392b", x=100, y=100)
    t.walls.draw(0, 0, 100, 0, None)
    t.areas.shape = AreaShape.CIRCLE
    t.areas.finish((100, 100, 400, 100), GridSpec(100))

    assert t.log.undo()
    assert not t.areas.placed
    assert len(t.walls.walls) == 1
    assert t.log.undo()
    assert not t.walls.walls
    assert len(t.tokens.tokens) == 1
    assert t.log.undo()
    assert not t.tokens.tokens
    assert t.revealed() == 1.0
    assert t.log.undo()
    assert t.revealed() == 0.0
    assert not t.log.undo()


def test_steps_a_tool_has_forgotten_are_skipped() -> None:
    t = Tools()
    t.fog.reveal_all()
    t.walls.draw(0, 0, 100, 0, None)
    t.walls.start_new_map(MAP)  # Verlauf weg

    assert t.log.undo()
    assert t.revealed() == 0.0


def test_undo_in_one_tool_keeps_the_order_of_the_others() -> None:
    t = Tools()
    t.walls.draw(0, 0, 100, 0, None)
    t.walls.draw(0, 50, 100, 50, None)
    t.fog.reveal_all()

    assert t.log.undo_in(t.walls)
    assert len(t.walls.walls) == 1
    assert t.log.undo()  # Nebel war zuletzt
    assert t.revealed() == 0.0
    assert t.log.undo()
    assert not t.walls.walls
    assert not t.log.undo_in(t.walls)


def test_the_log_does_not_grow_without_limit() -> None:
    t = Tools()
    for n in range(MAX_ENTRIES + 10):
        t.walls.draw(0, n, 100, n, None)

    assert len(t.log._entries) == MAX_ENTRIES
