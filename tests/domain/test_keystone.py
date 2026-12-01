"""Tests für die 4-Ecken-Entzerrung."""

import math

import pytest

from mapcaster.domain.keystone import FULL_SCREEN, MAX_INSET, Corner, Keystone


def test_default_is_inactive() -> None:
    assert not Keystone().is_active
    assert Keystone().corners == FULL_SCREEN


def test_moving_a_corner_inwards_and_stopping_at_the_border() -> None:
    moved = Keystone().moved(Corner.TOP_RIGHT, -0.1, 0.05)
    assert moved.corners[Corner.TOP_RIGHT] == pytest.approx((0.9, 0.05))
    assert moved.is_active

    # Nach außen geht es nur bis zum Bildschirmrand.
    back = moved.moved(Corner.TOP_RIGHT, 0.5, -0.5)
    assert back.corners[Corner.TOP_RIGHT] == (1.0, 0.0)
    far = Keystone().moved(Corner.BOTTOM_LEFT, 5, -5)
    assert far.corners[Corner.BOTTOM_LEFT] == pytest.approx((MAX_INSET, 1 - MAX_INSET))


def test_impossible_shape_is_refused() -> None:
    bent = Keystone(((0, 0), (0.56, 0.0), (1, 1), (0, 0.56)))

    assert bent.moved(Corner.TOP_LEFT, 0.45, 0.45) == bent


@pytest.mark.parametrize(
    "corners",
    [
        FULL_SCREEN[:3],
        ((0, 0), (1, 0), (1, 1), (0, 1.1)),
        ((0.5, 0), (1, 0), (1, 1), (0, 1)),
        ((math.nan, 0), (1, 0), (1, 1), (0, 1)),
        ((0.45, 0.45), (0.56, 0), (1, 1), (0, 0.56)),
    ],
)
def test_invalid_corners_are_rejected(corners: tuple[tuple[float, float], ...]) -> None:
    with pytest.raises(ValueError, match=r"Ecke|Viereck"):
        Keystone(corners)


def test_labels() -> None:
    assert [corner.label for corner in Corner] == [
        "Oben links",
        "Oben rechts",
        "Unten rechts",
        "Unten links",
    ]
