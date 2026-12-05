"""Tests für Szenendateien (``.mcscene``)."""

import base64
import dataclasses
import json
import shutil
import zlib
from pathlib import Path
from typing import Any

import pytest

from mapcaster.domain.fog import FogLayer
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.scene import Scene
from mapcaster.domain.token import Condition, Token, TokenIcon, TokenKind
from mapcaster.domain.wall import Wall
from mapcaster.persistence.scene_file import SceneFileError, load_scene, save_scene


def _scene(map_path: Path) -> Scene:
    fog = FogLayer(300, 200)
    fog.reveal_rect(0, 0, 120, 80)
    return Scene(
        map_path=map_path,
        map_size=(300, 200),
        grid=GridSpec(70.5, 3, 4),
        show_grid=True,
        true_scale=False,
        center=(150.0, 99.5),
        fog=fog.snapshot(),
        walls=(
            Wall(0, 0, 100, 0),
            Wall(50, 0, 50, 100, door=True, open=True),
            Wall(80, 0, 80, 100, door=True, locked=True),
        ),
        tokens=(
            Token(1, "Goblin 1", 10.5, 20, 1.0, "#1e9e57", hidden=True),
            Token(3, "Oger", 5, 5, 2.0),
        ),
    )


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    path = tmp_path / "karten" / "gruft.png"
    path.parent.mkdir()
    path.write_bytes(b"png")
    return path


def test_round_trip(tmp_path: Path, map_file: Path) -> None:
    scene = _scene(map_file)
    path = tmp_path / "abend.mcscene"

    save_scene(path, scene)

    assert load_scene(path) == scene
    assert not list(tmp_path.glob("*.tmp"))


def test_fog_is_stored_compressed(tmp_path: Path, map_file: Path) -> None:
    path = tmp_path / "abend.mcscene"
    save_scene(path, _scene(map_file))

    # 300 x 200 Zellen = 60 000 Byte roh; komprimiert deutlich weniger.
    assert path.stat().st_size < 2000


def test_moved_folder_finds_map_relative_to_scene(tmp_path: Path, map_file: Path) -> None:
    save_scene(tmp_path / "abend.mcscene", _scene(map_file))
    moved = tmp_path.parent / (tmp_path.name + "-verschoben")
    shutil.copytree(tmp_path, moved)
    shutil.rmtree(map_file.parent)

    scene = load_scene(moved / "abend.mcscene")

    assert scene.map_path == moved / "karten" / "gruft.png"


def test_falls_back_to_absolute_path(tmp_path: Path, map_file: Path) -> None:
    path = tmp_path / "szenen" / "abend.mcscene"
    save_scene(path, _scene(map_file))
    data = json.loads(path.read_text(encoding="utf-8"))
    data["map"]["relative"] = "gibt/es/nicht.png"
    path.write_text(json.dumps(data), encoding="utf-8")

    assert load_scene(path).map_path == map_file.absolute()


def test_map_on_other_drive_is_stored_without_relative_path(
    tmp_path: Path, map_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def other_drive(*_args: object) -> str:
        raise ValueError("path is on mount 'D:', start on mount 'C:'")

    monkeypatch.setattr("os.path.relpath", other_drive)
    path = tmp_path / "abend.mcscene"
    save_scene(path, _scene(map_file))

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["map"]["relative"] is None
    assert load_scene(path).map_path == map_file.absolute()


def _saved(tmp_path: Path, map_file: Path) -> tuple[Path, dict[str, Any]]:
    path = tmp_path / "abend.mcscene"
    save_scene(path, _scene(map_file))
    return path, json.loads(path.read_text(encoding="utf-8"))


def _fog(cells: bytes) -> str:
    return base64.b64encode(zlib.compress(cells)).decode("ascii")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.update(format="anderes"), "Kein MapCaster"),
        (lambda d: d.update(version=99), "Version 99"),
        (lambda d: d["map"].pop("width"), "keine gültige"),
        (lambda d: d["map"].update(width="300"), "Ganze Zahl"),
        (lambda d: d["map"].update(width=True), "Ganze Zahl"),
        (lambda d: d["grid"].update(cell_px="viel"), "Zahl erwartet"),
        (lambda d: d["grid"].update(cell_px=1.0), "Feldgröße"),
        (lambda d: d["grid"].update(visible="ja"), "Ja/Nein"),
        (lambda d: d["view"].update(center=[1]), "keine gültige"),
        (lambda d: d["fog"].update(cells="%%%"), "keine gültige"),
        (lambda d: d["fog"].update(cells=_fog(bytes(5))), "falsche Länge"),
        (lambda d: d["fog"].update(columns=5000), "zu groß"),
        (lambda d: d.update(tokens={}), "Liste"),
        (lambda d: d.update(walls={}), "Liste"),
        (lambda d: d["walls"].append([1, 2, 3]), "5 bis 8 Werte"),
        (lambda d: d["walls"].append([0, 0, 1, 0, False]), "kürzer"),
        (lambda d: d["walls"].append([0, 0, 10, "0", False]), "Zahl erwartet"),
        (lambda d: d["walls"].append([0, 0, 10, 0, False, "ja"]), "Ja/Nein"),
        (lambda d: d["walls"].append([0, 0, 10, 0, False, True]), "Nur Türen"),
        (lambda d: d["walls"].append([0, 0, 10, 0, True, True, True]), "offene Tür"),
        (lambda d: d["tokens"][0].update(kind="drache"), "drache"),
        (lambda d: d["tokens"][0].update(notes=5), "Text erwartet"),
        (lambda d: d.update(walls=[[0, 0, 10, 0, False]] * 20_001), "Mehr als 20000"),
        (lambda d: d["tokens"][0].update(name=5), "Text erwartet"),
        (lambda d: d["tokens"][0].update(color="gelb"), "Farbe"),
        (lambda d: d["tokens"][0].pop("hidden"), "keine gültige"),
        (lambda d: d.update(tokens=[d["tokens"][0]] * 201), "Mehr als 200"),
        # Viel zu viele Daten: Entpacken hört nach der erwarteten Länge auf.
        (lambda d: d["fog"].update(cells=_fog(bytes(50_000_000))), "falsche Länge"),
    ],
)
def test_invalid_content_is_rejected(
    tmp_path: Path, map_file: Path, change: Any, message: str
) -> None:
    path, data = _saved(tmp_path, map_file)
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(SceneFileError, match=message):
        load_scene(path)


def test_not_json_or_missing(tmp_path: Path) -> None:
    broken = tmp_path / "kaputt.mcscene"
    broken.write_text("{nicht json", encoding="utf-8")

    with pytest.raises(SceneFileError, match="lässt sich nicht lesen"):
        load_scene(broken)
    with pytest.raises(SceneFileError, match="lässt sich nicht lesen"):
        load_scene(tmp_path / "fehlt.mcscene")


def test_save_error_becomes_scene_file_error(tmp_path: Path, map_file: Path) -> None:
    blocker = tmp_path / "datei"
    blocker.write_text("kein Ordner")

    with pytest.raises(SceneFileError, match="nicht gespeichert"):
        save_scene(blocker / "abend.mcscene", _scene(map_file))


def test_save_replaces_existing_file(tmp_path: Path, map_file: Path) -> None:
    path = tmp_path / "abend.mcscene"
    save_scene(path, _scene(map_file))
    changed = dataclasses.replace(_scene(map_file), grid=GridSpec(99), true_scale=True)

    save_scene(path, changed)

    assert load_scene(path).grid == GridSpec(99)


def test_scene_without_tokens_entry_loads_empty(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    del data["tokens"]
    del data["walls"]
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)
    assert scene.tokens == ()
    assert scene.walls == ()


def test_walls_from_0_7_0_without_open_flag_load_closed(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    data["walls"] = [[0, 0, 100, 0, False], [0, 50, 100, 50, True]]
    path.write_text(json.dumps(data), encoding="utf-8")

    walls = load_scene(path).walls

    assert walls == (Wall(0, 0, 100, 0), Wall(0, 50, 100, 50, door=True))


def test_tokens_from_0_8_0_without_kind_load_as_figures(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    for token in data["tokens"]:
        del token["kind"]
        del token["notes"]
    path.write_text(json.dumps(data), encoding="utf-8")

    tokens = load_scene(path).tokens

    assert all(t.kind is TokenKind.FIGURE and t.notes == "" for t in tokens)


def test_secret_doors_survive_and_other_walls_keep_the_old_format(
    tmp_path: Path, map_file: Path
) -> None:
    path, data = _saved(tmp_path, map_file)
    data["walls"] = [
        [0, 0, 100, 0, False, False, False],
        [0, 50, 100, 50, True, False, True, True],
    ]
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)
    save_scene(path, scene)

    assert scene.walls == (
        Wall(0, 0, 100, 0),
        Wall(0, 50, 100, 50, door=True, locked=True, secret=True),
    )
    assert load_scene(path).walls == scene.walls
    saved = json.loads(path.read_text(encoding="utf-8"))["walls"]
    # Ohne Geheimtür bleibt es bei sieben Werten (lesbar für ältere Versionen).
    assert [len(values) for values in saved] == [7, 8]


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["grid"].update(cell_px=10**400),
        lambda d: d["view"].update(center=[float("nan"), 0]),
        lambda d: d["view"].update(center=[0, float("inf")]),
        lambda d: d.update(tokens=[d["tokens"][0], d["tokens"][0]]),
    ],
)
def test_impossible_numbers_and_double_ids_are_rejected(
    tmp_path: Path, map_file: Path, change: Any
) -> None:
    path, data = _saved(tmp_path, map_file)
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(SceneFileError):
        load_scene(path)


def test_endlessly_nested_file_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "tief.mcscene"
    path.write_text("[" * 100_000, encoding="utf-8")

    with pytest.raises(SceneFileError):
        load_scene(path)


def test_sight_survives_and_is_optional(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    data["tokens"][0]["sight"] = 8
    for token in data["tokens"][1:]:
        token.pop("sight")
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)
    save_scene(path, scene)

    assert load_scene(path).tokens == scene.tokens
    assert scene.tokens[0].sight == 8
    assert all(token.sight == 0 for token in scene.tokens[1:])


def test_conditions_survive_are_optional_and_checked(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    data["tokens"][0]["conditions"] = ["vergiftet", "tot"]
    for token in data["tokens"][1:]:
        token.pop("conditions")
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)
    save_scene(path, scene)
    assert load_scene(path).tokens == scene.tokens
    assert scene.tokens[0].conditions == (Condition.POISONED, Condition.DEAD)

    for broken in (["fröhlich"], ["tot", "tot"], 5, [5]):
        data["tokens"][0]["conditions"] = broken
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(SceneFileError):
            load_scene(path)


def test_light_and_darkness_survive_and_are_optional(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    data["view"]["darkness"] = 80
    data["tokens"][0]["light"] = 8
    for token in data["tokens"][1:]:
        token.pop("light")
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)
    save_scene(path, scene)
    assert load_scene(path) == scene
    assert scene.darkness == 80
    assert scene.tokens[0].light == 8

    del data["view"]["darkness"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_scene(path).darkness == 0
    for broken in (-1, 101, "dunkel", True):
        data["view"]["darkness"] = broken
        path.write_text(json.dumps(data), encoding="utf-8")
        with pytest.raises(SceneFileError):
            load_scene(path)


def test_icon_survives_and_old_files_stay_unchanged(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    # Ohne Bild kein Eintrag: So bleibt die Datei wie bei älteren Versionen.
    assert all("icon" not in token for token in data["tokens"])
    data["tokens"][0]["icon"] = TokenIcon.LOCK.value
    data["tokens"][1]["icon"] = "drache-aus-einer-neuen-version"
    data["tokens"].append({**data["tokens"][1], "id": 9, "icon": 3})
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)

    assert [t.icon for t in scene.tokens] == [TokenIcon.LOCK, TokenIcon.NONE, TokenIcon.NONE]
    save_scene(path, scene)
    assert load_scene(path) == scene


def test_hit_points_survive_and_old_files_stay_unchanged(tmp_path: Path, map_file: Path) -> None:
    path, data = _saved(tmp_path, map_file)
    assert all("hp" not in token and "hp_max" not in token for token in data["tokens"])
    data["tokens"][0].update(hp=4, hp_max=15)
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)

    assert [(t.hp, t.hp_max) for t in scene.tokens] == [(4, 15), (0, 0)]
    save_scene(path, scene)
    assert load_scene(path) == scene
    data["tokens"][0].update(hp=20, hp_max=15)
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SceneFileError):
        load_scene(path)


def test_fight_and_notices_survive_and_old_files_stay_unchanged(
    tmp_path: Path, map_file: Path
) -> None:
    path, data = _saved(tmp_path, map_file)
    assert "initiative" not in data
    assert "noticed" not in data
    ids = [token["id"] for token in data["tokens"]]
    data["initiative"] = {
        "entries": [[ids[1], 18], [ids[0], 12]],
        "turn": 1,
        "round": 3,
        "started": True,
    }
    data["noticed"] = [ids[0]]
    path.write_text(json.dumps(data), encoding="utf-8")

    scene = load_scene(path)
    assert scene.initiative.current == ids[0]
    assert (scene.initiative.round, scene.noticed) == (3, (ids[0],))
    save_scene(path, scene)
    assert load_scene(path) == scene


@pytest.mark.parametrize(
    "fight",
    [
        {"entries": [[1, 99]], "turn": 0, "round": 1, "started": False},
        {"entries": [[1, 5], [1, 6]], "turn": 0, "round": 1, "started": False},
        {"entries": [[1, 5]], "turn": 3, "round": 1, "started": False},
        {"entries": [[1, 5]], "turn": 0, "round": 0, "started": False},
        {"entries": "x", "turn": 0, "round": 1, "started": False},
        [],
    ],
)
def test_broken_extras_are_dropped_but_the_scene_loads(
    tmp_path: Path, map_file: Path, fight: object
) -> None:
    """Ein kaputter Kampf (z. B. aus einer neueren Version) kostet nicht Nebel und Figuren."""
    path, data = _saved(tmp_path, map_file)
    data["initiative"] = fight
    data["noticed"] = None if isinstance(fight, list) else "kaputt"
    data["world"] = {"hex_size": 48, "columns": 5, "rows": 5, "route": [[0, 0], [4, 4]]}
    path.write_text(json.dumps(data), encoding="utf-8")
    scene = load_scene(path)
    assert not scene.initiative.entries
    assert scene.noticed == ()
    assert scene.world is not None  # die Weltkarte bleibt
    assert not scene.route.cells  # nur der Weg, der über den Rand führt, fällt weg
    assert len(scene.tokens) == len(data["tokens"])
