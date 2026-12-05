"""Stresstest: zufällige Bedienung wie an einem chaotischen Spielabend.

Fester Zufall (immer dieselbe Folge), damit ein Fehler sich wiederholen lässt.
Geprüft wird zweierlei: kein unerwarteter Fehler und am Tisch nie etwas, das
die Spieler nicht sehen dürfen (Initiative-Leiste und Ring).
"""

import random
import sys
import traceback
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from types import TracebackType

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QAction, QColor, QImage, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from mapcaster.app import Workspace, start_ui
from mapcaster.application.map_session import MapSession
from mapcaster.application.settings import AppSettings
from mapcaster.application.settings_service import SettingsService
from mapcaster.application.updates import ReleaseInfo
from mapcaster.domain.keystone import Keystone
from mapcaster.domain.token import Condition, Token, TokenIcon
from mapcaster.domain.version import Version
from mapcaster.persistence.settings_repository import JsonSettingsRepository
from mapcaster.ui.qt_images import QtImageSizeReader
from mapcaster.ui.sample_map import sample_map_path
from mapcaster.ui.token_dialog import TokenValues

SEEDS = (7, 2024, 31)
# So oft wird das ganze Tischbild verglichen (teuer, deshalb nicht jeden Schritt).
IMAGE_CHECK_EVERY = 40
STEPS = 600
KEYS = (
    Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3, Qt.Key.Key_4, Qt.Key.Key_5, Qt.Key.Key_F,
    Qt.Key.Key_U, Qt.Key.Key_B, Qt.Key.Key_G, Qt.Key.Key_M, Qt.Key.Key_H, Qt.Key.Key_W,
    Qt.Key.Key_D, Qt.Key.Key_E, Qt.Key.Key_T, Qt.Key.Key_L, Qt.Key.Key_S, Qt.Key.Key_A,
    Qt.Key.Key_K, Qt.Key.Key_N, Qt.Key.Key_BracketLeft, Qt.Key.Key_BracketRight,
    Qt.Key.Key_Delete, Qt.Key.Key_P, Qt.Key.Key_I,
)  # fmt: skip


class _NoUpdates:
    def latest(self) -> ReleaseInfo:
        return ReleaseInfo(Version(0, 0, 1), "", "", "", 1, "0" * 64)


class Chaos:
    """Ein Spielabend, an dem jemand wahllos klickt."""

    def __init__(self, qapp: QApplication, qtbot: QtBot, tmp_path: Path, seed: int) -> None:
        self.rng = random.Random(seed)
        self.work = tmp_path
        self.maps = [sample_map_path()]
        for width, height in ((300, 200), (1700, 900), (64, 64)):
            path = tmp_path / f"karte{width}x{height}.png"
            image = QImage(width, height, QImage.Format.Format_RGB32)
            image.fill(QColor("#7a6a55"))
            assert image.save(str(path))
            self.maps.append(path)
        self.tools = Workspace(autosave_file=tmp_path / "zuletzt.mcscene")
        service = SettingsService(
            AppSettings(check_for_updates=False), JsonSettingsRepository(tmp_path / "s.json")
        )
        self.dm, self.beamer = start_ui(
            qapp, service, MapSession(QtImageSizeReader()), _NoUpdates(), self.tools
        )
        qtbot.addWidget(self.dm)
        qtbot.addWidget(self.beamer)
        self.dm.resize(1200, 800)
        self.dm.show()
        self.beamer.resize(800, 450)
        self.beamer.show()
        self._patch_dialogs()
        self.trail: list[str] = []

    def _patch_dialogs(self) -> None:
        rng, dm = self.rng, self.dm

        def values(token: Token) -> TokenValues | None:
            if rng.random() < 0.2:
                return None
            return TokenValues(
                rng.choice([token.name, " ", "Neu"]),
                rng.choice([0.5, 1.0, 2.0, 3.0, 4.0]),
                rng.choice(["#c0392b", token.color]),
                rng.randint(0, 24),
                rng.randint(0, 24),
                rng.choice(list(TokenIcon)),
            )

        def conditions(_token: Token) -> tuple[Condition, ...] | None:
            return rng.choice([None, tuple(rng.sample(list(Condition), rng.randint(0, 3)))])

        def keystone(current: Keystone, _on_change: object) -> Keystone | None:
            return rng.choice([None, current])

        fakes: dict[str, Callable[..., object]] = {
            "show_info": lambda _text: None,
            "show_error": lambda _text: None,
            "ask_yes_no": lambda *_args, **_kw: rng.random() < 0.6,
            "ask_initiative": lambda _name, s: rng.choice([None, s, rng.randint(-10, 50)]),
            "ask_conditions": conditions,
            "ask_text": lambda *_args: rng.choice([None, "", "Notiz " * rng.randint(1, 90)]),
            "ask_calibration_cm": lambda: rng.choice([None, 10.0, 25.4, 0.001, 5000.0]),
            "ask_keystone": keystone,
            "ask_token_values": values,
            "ask_damage": lambda _token: rng.choice([None, 0, 3, 50, -10]),
            "ask_search": lambda _name, radius: rng.choice(
                [None, (rng.randint(1, 30), rng.choice([1, radius, 24]))]
            ),
            "ask_reveal": lambda _text, rows: rng.choice([None, (), tuple(i for i, _row in rows)]),
        }
        # Dialoge beantwortet der Zufall; ein echter Dialog würde den Test anhalten.
        for name, fake in fakes.items():
            setattr(dm, name, fake)

    # --- Bausteine ----------------------------------------------------------

    def drag(self, button: Qt.MouseButton = Qt.MouseButton.LeftButton) -> None:
        view = self.dm.map_view
        w, h = view.width(), view.height()
        points = [
            QPointF(self.rng.uniform(-20, w + 20), self.rng.uniform(-20, h + 20))
            for _ in range(self.rng.randint(2, 5))
        ]
        no = Qt.MouseButton.NoButton
        steps = [(QEvent.Type.MouseButtonPress, points[0], button, button)]
        steps += [(QEvent.Type.MouseMove, p, no, button) for p in points[1:]]
        steps.append((QEvent.Type.MouseButtonRelease, points[-1], button, no))
        for kind, point, pressed, held in steps:
            event = QMouseEvent(
                kind, point, view.mapToGlobal(point), pressed, held, Qt.KeyboardModifier.NoModifier
            )
            QApplication.sendEvent(view, event)

    def pick(self, actions: Iterable[QAction]) -> None:
        choices = list(actions)
        if choices:
            self.rng.choice(choices).trigger()

    def select(self) -> None:
        tokens = self.tools.tokens.tokens
        chosen = self.rng.choice(tokens).token_id if tokens and self.rng.random() < 0.9 else None
        self.tools.tokens.select(chosen)

    def place(self) -> None:
        panel = self.dm.token_panel
        panel.kind_box.setCurrentIndex(self.rng.randrange(panel.kind_box.count()))
        panel.template_box.setCurrentIndex(self.rng.randrange(max(1, panel.template_box.count())))
        panel.add_action.trigger()

    def on_selected(self, action: QAction) -> None:
        self.select()
        action.trigger()

    def fight(self) -> None:
        self.select()
        panel = self.dm.initiative_panel
        self.pick(
            [
                panel.add_action,
                panel.next_action,
                panel.previous_action,
                panel.remove_action,
                panel.clear_action,
            ]
        )

    def scene(self, name: str) -> str:
        return str(self.work / name)

    def actions(self) -> dict[str, tuple[int, Callable[[], object]]]:
        dm, rng = self.dm, self.rng
        return {
            "karte": (3, lambda: dm.map_file_chosen.emit(str(rng.choice(self.maps)))),
            "ziehen": (30, self.drag),
            "rechts": (4, lambda: self.drag(Qt.MouseButton.RightButton)),
            "mitte": (3, lambda: self.drag(Qt.MouseButton.MiddleButton)),
            "nebel": (6, lambda: self.pick(dm.fog_panel.tool_actions)),
            "wand": (5, lambda: self.pick(a for a in dm.wall_panel.actions() if a.isCheckable())),
            "kampf": (5, lambda: self.pick(dm.combat_panel.tool_actions.values())),
            "setzen": (10, self.place),
            "auswahl": (8, self.select),
            "taste": (15, lambda: QTest.keyClick(dm, rng.choice(KEYS))),
            "zurück": (8, dm.undo_requested.emit),
            "ändern": (3, lambda: self.on_selected(dm.token_panel.edit_action)),
            "zustände": (2, lambda: self.on_selected(dm.token_panel.conditions_action)),
            "initiative": (6, self.fight),
            "suchen": (3, lambda: self.on_selected(dm.token_panel.search_action)),
            "hinweis": (
                2,
                lambda: self.pick(
                    [
                        dm.notice_panel.reveal_action,
                        dm.notice_panel.dismiss_action,
                    ]
                ),
            ),
            "kampf_ein_aus": (2, dm.combat_action.trigger),
            "kalibrieren": (2, dm.grid_panel.calibrate_action.trigger),
            "raster": (2, lambda: dm.grid_panel.cell_size.setValue(rng.choice([1, 30, 100, 300]))),
            "dunkel": (2, lambda: dm.table_panel.darkness_slider.setValue(rng.randint(0, 100))),
            "drehen": (1, lambda: dm.rotation_chosen.emit(rng.choice([0, 90, 180, 270]))),
            "ecken": (1, dm.keystone_requested.emit),
            "rand": (
                1,
                lambda: self.beamer.map_view.set_margins(
                    *(rng.choice([0, 0, 7, 40, 500]) for _ in range(4))
                ),
            ),
            "alles": (
                2,
                lambda: self.pick(
                    a for a in dm.findChildren(QAction) if a.text().startswith("Alles")
                ),
            ),
            "speichern": (2, lambda: dm.scene_save_chosen.emit(self.scene("a.mcscene"))),
            "öffnen": (
                2,
                lambda: dm.scene_open_chosen.emit(
                    self.scene(rng.choice(["a.mcscene", "x.mcscene"]))
                ),
            ),
            "letzte": (1, dm.restore_last_requested.emit),
            "früher": (1, lambda: self.pick(a for a in dm.history_menu.actions() if a.isEnabled())),
            "malen": (6, lambda: (dm.map_view.grab(), self.beamer.map_view.grab())),
            "tisch_zu": (1, self.beamer.close),
            "tisch_auf": (1, dm.beamer_show_requested.emit),
        }

    def hidden_on_the_table(self) -> list[str]:
        """Zeigt der Tisch etwas anders, wenn die versteckten Objekte gar nicht da wären?"""
        view = self.beamer.map_view
        if not view.isVisible():
            return []
        tokens = self.tools.tokens.tokens
        grid = self.tools.table.state.grid
        shown = view.grab().toImage()
        view.set_tokens(tuple(t for t in tokens if not t.hidden), grid)
        clean = view.grab().toImage()
        view.set_tokens(tokens, grid)
        return [] if shown == clean else ["Tischbild verrät versteckte Objekte"]

    def spoilers(self) -> Iterator[str]:
        """Was der Tisch zeigt, obwohl die Spieler es nicht sehen dürfen."""
        fog = self.tools.fog.fog
        seen = {
            t.token_id: t.name
            for t in self.tools.tokens.tokens
            if not t.hidden and not (fog is not None and fog.is_fogged(t.x, t.y))
        }
        names, _round, _highlight = self.beamer.map_view.initiative_bar
        if not set(names) <= set(seen.values()):
            yield f"Leiste zeigt {set(names) - set(seen.values())}"
        ring = self.beamer.map_view.turn_token
        if ring is not None and ring not in seen:
            yield f"Ring um verborgenes Token {ring}"


@pytest.fixture
def caught(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Fehler, die Qt sonst nur ins Log schreiben würde."""
    errors: list[str] = []

    def hook(kind: type[BaseException], error: BaseException, tb: TracebackType | None) -> None:
        errors.append("".join(traceback.format_exception(kind, error, tb)))

    monkeypatch.setattr(sys, "excepthook", hook)
    return errors


@pytest.mark.parametrize("seed", SEEDS)
def test_random_play_never_crashes_or_spoils(
    qapp: QApplication, qtbot: QtBot, tmp_path: Path, caught: list[str], seed: int
) -> None:
    chaos = Chaos(qapp, qtbot, tmp_path, seed)
    actions = chaos.actions()
    names = list(actions)
    weights = [actions[name][0] for name in names]
    for step in range(STEPS):
        name = chaos.rng.choices(names, weights)[0]
        chaos.trail.append(name)
        actions[name][1]()
        if step % 20 == 0:
            qapp.processEvents()
        problems = list(chaos.spoilers())
        if step % IMAGE_CHECK_EVERY == 0:
            problems += chaos.hidden_on_the_table()
        where = f"Schritt {step}, zuletzt: {' > '.join(chaos.trail[-10:])}"
        assert not caught, f"{where}\n{caught[0]}"
        assert not problems, f"{where}: {problems}"
    chaos.dm.close()
