"""Unit-Tests für die Abbildung Karte <-> Fenster."""

import math

import pytest

from mapcaster.domain.battle_map import Rect, fit_into
from mapcaster.domain.view_transform import ViewTransform


def test_fit_matches_fit_into() -> None:
    area = Rect(0, 0, 800, 800)
    transform = ViewTransform.fit(2000, 1000, area)

    assert transform.map_rect_to_view(Rect(0, 0, 2000, 1000)) == fit_into(2000, 1000, area)


def test_fit_inverse_with_vertical_letterbox() -> None:
    transform = ViewTransform.fit(2000, 1000, Rect(0, 0, 800, 800))  # Karte bei y 200..600

    assert transform.to_map(400, 400) == (1000, 500)
    assert transform.to_map(0, 200) == (0, 0)
    assert transform.to_map(800, 600) == (2000, 1000)
    # Außerhalb der Karte wird nicht abgeschnitten.
    assert transform.to_map(400, 100)[1] < 0


def test_fit_inverse_with_horizontal_letterbox() -> None:
    transform = ViewTransform.fit(1000, 2000, Rect(0, 0, 800, 800))  # Karte bei x 200..600

    assert transform.offset_x == 200
    assert transform.to_map(200, 0) == (0, 0)
    assert transform.to_map(400, 400) == (500, 1000)


def test_fit_respects_area_position() -> None:
    transform = ViewTransform.fit(10, 10, Rect(50, 20, 100, 200))

    assert transform.to_view(0, 0) == (50, 70)
    assert transform.to_view(10, 10) == (150, 170)


def test_centered_puts_center_point_in_the_middle() -> None:
    transform = ViewTransform.centered(2.0, 300, 100, Rect(0, 0, 1920, 1080))

    assert transform.to_view(300, 100) == (960, 540)
    assert transform.to_view(310, 100) == (980, 540)  # 10 Kartenpixel = 20 Fensterpixel


def test_centered_respects_area_position() -> None:
    transform = ViewTransform.centered(1.0, 0, 0, Rect(100, 50, 200, 100))

    assert transform.to_view(0, 0) == (200, 100)


@pytest.mark.parametrize(("x", "y"), [(0, 0), (123.5, -40), (5000, 3000)])
def test_to_map_is_inverse_of_to_view(x: float, y: float) -> None:
    transform = ViewTransform(1.7, -33, 12.5)

    back = transform.to_map(*transform.to_view(x, y))

    assert back == pytest.approx((x, y))


def test_visible_map_area() -> None:
    # Maßstab 2, Kartenpunkt (500, 400) in der Mitte eines 1000x600-Fensters.
    transform = ViewTransform.centered(2.0, 500, 400, Rect(0, 0, 1000, 600))

    assert transform.visible_map_area(Rect(0, 0, 1000, 600)) == Rect(250, 250, 500, 300)


def test_map_rect_to_view() -> None:
    transform = ViewTransform(0.5, 10, 20)

    assert transform.map_rect_to_view(Rect(100, 200, 40, 60)) == Rect(60, 120, 20, 30)


@pytest.mark.parametrize("scale", [0, -1, math.inf, math.nan])
def test_rejects_invalid_scale(scale: float) -> None:
    with pytest.raises(ValueError, match="Maßstab"):
        ViewTransform(scale, 0, 0)


AREA = Rect(0, 0, 800, 400)


def test_zoom_one_is_the_fitted_map() -> None:
    assert ViewTransform.zoomed(2000, 1000, AREA, 1, (0, 0)) == ViewTransform.fit(2000, 1000, AREA)


def test_zoom_centers_on_a_map_point() -> None:
    transform = ViewTransform.zoomed(2000, 1000, AREA, 4, (900, 400))

    assert transform.scale == pytest.approx(1.6)
    assert transform.to_map(400, 200) == pytest.approx((900, 400))


def test_zoom_stops_at_the_map_border() -> None:
    top_left = ViewTransform.zoomed(2000, 1000, AREA, 2, (-500, -500))
    bottom_right = ViewTransform.zoomed(2000, 1000, AREA, 2, (9000, 9000))

    assert top_left.to_map(0, 0) == pytest.approx((0, 0))
    assert bottom_right.to_map(800, 400) == pytest.approx((2000, 1000))


def test_zoom_keeps_a_map_centered_where_it_still_fits() -> None:
    # Hochkant-Karte: in der Breite bleibt auch bei 2-fach Platz.
    transform = ViewTransform.zoomed(500, 1000, AREA, 2, (0, 500))

    assert transform.map_rect_to_view(Rect(0, 0, 500, 1000)).x == pytest.approx(200)


@pytest.mark.parametrize("zoom", [0.5, 0, -1, math.nan])
def test_zoom_below_one_is_rejected(zoom: float) -> None:
    with pytest.raises(ValueError, match="Zoom"):
        ViewTransform.zoomed(2000, 1000, AREA, zoom, (0, 0))
