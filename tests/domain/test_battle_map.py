"""Unit-Tests für Karte, Dateitypen und das Einpassen in eine Fläche."""

from pathlib import Path

import pytest

from mapcaster.domain.battle_map import BattleMap, Rect, fit_into, is_supported_map_file


@pytest.mark.parametrize(
    "name", ["karte.png", "karte.jpg", "karte.jpeg", "karte.webp", "KARTE.PNG", "a.b.Jpg"]
)
def test_supported_map_files(name: str) -> None:
    assert is_supported_map_file(Path(name))


@pytest.mark.parametrize("name", ["karte.gif", "karte.svg", "karte", "png", "karte.png.txt"])
def test_unsupported_map_files(name: str) -> None:
    assert not is_supported_map_file(Path(name))


def test_battle_map_accepts_valid_values() -> None:
    battle_map = BattleMap(source=Path("dungeon.png"), width=2000, height=1500)

    assert (battle_map.width, battle_map.height) == (2000, 1500)


@pytest.mark.parametrize(("width", "height"), [(0, 10), (10, 0), (-5, 10)])
def test_battle_map_rejects_invalid_size(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="Ungültige Kartengröße"):
        BattleMap(source=Path("dungeon.png"), width=width, height=height)


def test_battle_map_rejects_unsupported_file_type() -> None:
    with pytest.raises(ValueError, match="nicht unterstützt"):
        BattleMap(source=Path("dungeon.gif"), width=10, height=10)


def test_wide_content_fills_width_and_is_centered_vertically() -> None:
    # 200x100 in 400x400: Faktor 2 -> 400x200, oben und unten je 100 frei.
    assert fit_into(200, 100, Rect(0, 0, 400, 400)) == Rect(0, 100, 400, 200)


def test_tall_content_fills_height_and_is_centered_horizontally() -> None:
    # 100x200 in 400x200: Faktor 1 -> 100x200, links und rechts je 150 frei.
    assert fit_into(100, 200, Rect(0, 0, 400, 200)) == Rect(150, 0, 100, 200)


def test_same_aspect_fills_area_exactly() -> None:
    assert fit_into(1600, 900, Rect(0, 0, 1920, 1080)) == Rect(0, 0, 1920, 1080)


def test_large_content_is_shrunk() -> None:
    result = fit_into(4000, 2000, Rect(0, 0, 1000, 1000))

    assert result == Rect(0, 250, 1000, 500)


def test_area_offset_is_respected() -> None:
    assert fit_into(10, 10, Rect(50, 20, 100, 200)) == Rect(50, 70, 100, 100)


def test_aspect_ratio_is_kept() -> None:
    result = fit_into(1234, 567, Rect(0, 0, 800, 600))

    assert result.width / result.height == pytest.approx(1234 / 567)
    assert result.width <= 800
    assert result.height <= 600


@pytest.mark.parametrize(
    ("width", "height", "area"),
    [
        (0, 10, Rect(0, 0, 10, 10)),
        (10, -1, Rect(0, 0, 10, 10)),
        (10, 10, Rect(0, 0, 0, 10)),
        (10, 10, Rect(0, 0, 10, -3)),
    ],
)
def test_fit_into_rejects_non_positive_sizes(width: float, height: float, area: Rect) -> None:
    with pytest.raises(ValueError, match="positiv"):
        fit_into(width, height, area)
