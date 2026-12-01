"""Tests für das Szenen-Objekt."""

from pathlib import Path

import pytest

from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.scene import Scene


def test_scene_rejects_empty_map_size() -> None:
    with pytest.raises(ValueError, match="Kartengröße"):
        Scene(
            map_path=Path("karte.png"),
            map_size=(0, 10),
            grid=GridSpec(100),
            show_grid=False,
            true_scale=False,
            center=(0, 0),
            fog=FogLayer(10, 10).snapshot(),
        )
