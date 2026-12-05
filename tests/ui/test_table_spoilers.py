"""Was der Tisch nie zeigen darf: ganze Bilder vergleichen statt einzelner Pixel.

Jeder Test baut zwei Tischbilder, eins ohne das Geheimnis und eins mit, und
verlangt, dass sie gleich sind. So fällt jede Spur auf, egal wo sie liegt.
"""

from dataclasses import replace

from PySide6.QtGui import QColor, QImage, QPixmap
from pytestqt.qtbot import QtBot

from mapcaster.domain.grid import GridSpec
from mapcaster.domain.token import Condition, Token, TokenKind
from mapcaster.ui.light_image import darkness_image
from mapcaster.ui.map_view import INITIATIVE_BACKGROUND, TURN_COLOR, MapView

GRID = GridSpec(100)
MAP_COLOR = QColor("#3cb44a")
ORK = Token(
    7,
    "Ork 1",
    500,
    500,
    color="#c0392b",
    kind=TokenKind.MONSTER,
    hp=4,
    hp_max=15,
    conditions=(Condition.POISONED,),
    notes="Hat den Schlüssel",
)


def _table(qtbot: QtBot) -> MapView:
    view = MapView(interactive=False)
    qtbot.addWidget(view)
    view.resize(400, 400)
    pixmap = QPixmap(1000, 1000)
    pixmap.fill(MAP_COLOR)
    view.set_pixmap(pixmap)
    return view


def _look(view: MapView) -> QImage:
    return view.grab().toImage()


def test_hidden_monster_leaves_no_trace_even_as_turn(qtbot: QtBot) -> None:
    view = _table(qtbot)
    empty = _look(view)
    hidden = replace(ORK, hidden=True)
    view.set_tokens((hidden,), GRID)
    view.set_turn(hidden.token_id)
    assert _look(view) == empty


def test_hit_points_never_show_on_the_table(qtbot: QtBot) -> None:
    view = _table(qtbot)
    view.set_tokens((replace(ORK, hp=0, hp_max=0),), GRID)
    without = _look(view)
    for hp in (15, 7, 1):
        view.set_tokens((replace(ORK, hp=hp),), GRID)
        assert _look(view) == without, hp


def test_monster_in_the_dark_is_dark_on_the_table(qtbot: QtBot) -> None:
    view = _table(qtbot)
    view.set_darkness(darkness_image((1000, 1000), 100, ()))
    night = _look(view)
    view.set_tokens((ORK,), GRID)
    assert _look(view) == night


def test_initiative_bar_is_drawn_with_the_turn_highlighted(qtbot: QtBot) -> None:
    view = _table(qtbot)
    view.set_initiative(("Ayla", "Brom"), 2, highlight=True)
    image = _look(view)
    colors = {image.pixelColor(x, 12).name() for x in range(0, 400, 2)}
    assert TURN_COLOR.name() in colors
    assert MAP_COLOR.name() not in colors  # Leiste deckt die Kartenkante
    view.set_initiative(("Ayla", "Brom"), 2, highlight=False)
    plain = {_look(view).pixelColor(x, 12).name() for x in range(0, 400, 2)}
    assert TURN_COLOR.name() not in plain
    assert INITIATIVE_BACKGROUND.alpha() > 0
