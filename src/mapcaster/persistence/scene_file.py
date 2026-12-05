"""Szenen als Datei (``.mcscene``, JSON) speichern und laden.

Der Nebel steht komprimiert (zlib) und als Base64 in der Datei: 2048 x 2048
Zellen wären roh 4 MB, komprimiert meist wenige KB.

Der Kartenpfad wird doppelt gespeichert: relativ zur Szene (der Ordner lässt
sich so samt Karte verschieben) und absolut als Rückfall.
"""

import base64
import json
import logging
import math
import os
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mapcaster.domain.effects import MAX_EFFECTS, Effect
from mapcaster.domain.fog import MAX_CELLS_PER_SIDE, FogSnapshot
from mapcaster.domain.grid import GridSpec
from mapcaster.domain.initiative import Initiative, InitiativeEntry
from mapcaster.domain.scene import Scene
from mapcaster.domain.token import Condition, Token, TokenIcon, TokenKind
from mapcaster.domain.travel import MAX_ROUTE_CELLS, Route, WorldGrid
from mapcaster.domain.wall import Wall
from mapcaster.persistence.atomic_file import write_text_atomic
from mapcaster.persistence.link_paths import loaded_link, stored_link

logger = logging.getLogger(__name__)

SUFFIX = ".mcscene"
FORMAT_NAME = "mapcaster-scene"
FORMAT_VERSION = 1


class SceneFileError(Exception):
    """Datei nicht lesbar, nicht schreibbar oder keine gültige Szene."""


def save_scene(path: Path, scene: Scene) -> None:
    """Speichert die Szene. Erst in eine Zwischendatei, dann ersetzen.

    So bleibt bei einem Absturz mitten im Schreiben die alte Datei heil.

    Raises:
        SceneFileError: Wenn nicht geschrieben werden kann.
    """
    text = json.dumps(_to_dict(scene, path.parent), indent=1, ensure_ascii=False) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(path, text)
    except OSError as error:
        msg = f"'{path.name}' konnte nicht gespeichert werden: {error}"
        raise SceneFileError(msg) from error
    logger.debug("Szene gespeichert: %s", path)


def load_scene(path: Path) -> Scene:
    """Lädt eine Szene.

    Raises:
        SceneFileError: Datei fehlt, ist kein JSON, hat eine unbekannte
            Version oder ungültige Werte.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        scene = _from_dict(data, path.parent)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        msg = f"'{path.name}' lässt sich nicht lesen: {error}"
        raise SceneFileError(msg) from error
    except (
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,
        zlib.error,
    ) as error:
        msg = f"'{path.name}' ist keine gültige MapCaster-Szene ({error})."
        raise SceneFileError(msg) from error
    logger.info("Szene geladen: %s", path)
    return scene


def _relative(map_path: Path, base_dir: Path) -> str | None:
    try:
        return Path(os.path.relpath(map_path, base_dir)).as_posix()
    except ValueError:
        # Unter Windows: Karte auf einem anderen Laufwerk als die Szene.
        return None


def _wall_values(wall: Wall) -> list[float | bool]:
    values = [wall.x0, wall.y0, wall.x1, wall.y1, wall.door, wall.open, wall.locked]
    # Nur bei Geheimtüren ein achter Wert: So bleiben Szenen ohne Geheimtüren
    # auch für ältere Versionen lesbar.
    return [*values, True] if wall.secret else values


def _to_dict(scene: Scene, base_dir: Path) -> dict[str, Any]:
    fog = scene.fog
    return {
        "format": FORMAT_NAME,
        "version": FORMAT_VERSION,
        "map": {
            "relative": _relative(scene.map_path.absolute(), base_dir.absolute()),
            "absolute": str(scene.map_path.absolute()),
            "width": scene.map_size[0],
            "height": scene.map_size[1],
        },
        "grid": {
            "cell_px": scene.grid.cell_px,
            "offset_x": scene.grid.offset_x,
            "offset_y": scene.grid.offset_y,
            "visible": scene.show_grid,
        },
        "view": {
            "true_scale": scene.true_scale,
            "center": list(scene.center),
            "darkness": scene.darkness,
        },
        "fog": {
            "columns": fog.columns,
            "rows": fog.rows,
            "cell_size": fog.cell_size,
            "cells": base64.b64encode(zlib.compress(fog.cells)).decode("ascii"),
        },
        "tokens": [
            {
                "id": token.token_id,
                "name": token.name,
                "x": token.x,
                "y": token.y,
                "size": token.size,
                "color": token.color,
                "hidden": token.hidden,
                "kind": token.kind.value,
                "notes": token.notes,
                "sight": token.sight,
                "light": token.light,
                "conditions": [condition.value for condition in token.conditions],
                # Nur wenn gesetzt: So bleibt die Datei für ältere Versionen gleich.
                **({"icon": token.icon.value} if token.icon else {}),
                **({"hp": token.hp, "hp_max": token.hp_max} if token.hp_max else {}),
                **({"dc": token.dc} if token.dc else {}),
                **({"perception": token.perception} if token.perception else {}),
                **({"length": token.length} if token.length else {}),
            }
            for token in scene.tokens
        ],
        # Kompakt als [x0, y0, x1, y1, Tür, offen, verschlossen]:
        # Baukasten-Karten haben Tausende Wände.
        "walls": [_wall_values(wall) for wall in scene.walls],
        # Seit 0.22.0, nur wenn gesetzt: So lesen ältere Versionen die Datei weiter.
        **({"initiative": _initiative_dict(scene.initiative)} if scene.initiative.entries else {}),
        **({"noticed": list(scene.noticed)} if scene.noticed else {}),
        **({"world": _world_dict(scene.world, scene.route, base_dir)} if scene.world else {}),
        **(
            {"effects": [[e.token_id, e.name, e.until_round] for e in scene.effects]}
            if scene.effects
            else {}
        ),
    }


def _map_path(data: dict[str, Any], base_dir: Path) -> Path:
    absolute = Path(str(data["absolute"]))
    relative = data.get("relative")
    if relative is not None:
        candidate = base_dir / str(relative)
        if candidate.is_file():
            return candidate
    return absolute


def _number(value: object) -> float:
    # bool ist in Python auch eine Zahl, gehört hier aber nicht hin.
    if isinstance(value, bool) or not isinstance(value, int | float):
        msg = f"Zahl erwartet, bekommen: {value!r}"
        raise TypeError(msg)
    number = float(value)
    if not math.isfinite(number):
        msg = f"Endliche Zahl erwartet, bekommen: {value!r}"
        raise ValueError(msg)
    return number


def _integer(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"Ganze Zahl erwartet, bekommen: {value!r}"
        raise TypeError(msg)
    return value


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        msg = f"Ja/Nein erwartet, bekommen: {value!r}"
        raise TypeError(msg)
    return value


# Mehr Figuren nimmt auch die Anwendung nicht an; begrenzt manipulierte Dateien.
MAX_TOKENS_IN_FILE = 200


def _text(value: object) -> str:
    if not isinstance(value, str):
        msg = f"Text erwartet, bekommen: {value!r}"
        raise TypeError(msg)
    return value


def _tokens(data: object) -> tuple[Token, ...]:
    if not isinstance(data, list):
        msg = "Figuren müssen eine Liste sein."
        raise TypeError(msg)
    if len(data) > MAX_TOKENS_IN_FILE:
        msg = f"Mehr als {MAX_TOKENS_IN_FILE} Figuren."
        raise ValueError(msg)
    tokens = tuple(
        Token(
            token_id=_integer(item["id"]),
            name=_text(item["name"]),
            x=_number(item["x"]),
            y=_number(item["y"]),
            size=_number(item["size"]),
            color=_text(item["color"]),
            hidden=_flag(item["hidden"]),
            # Szenen aus 0.6.0 bis 0.8.0 kennen nur Figuren ohne Notizen.
            kind=TokenKind(_text(item.get("kind", TokenKind.FIGURE.value))),
            notes=_text(item.get("notes", "")),
            # Seit 0.13.0.
            sight=_integer(item.get("sight", 0)),
            # Seit 0.16.0.
            light=_integer(item.get("light", 0)),
            # Seit 0.14.0.
            conditions=tuple(Condition(_text(c)) for c in item.get("conditions", [])),
            # Seit 0.19.5; ein unbekanntes Bild aus einer neueren Version fällt weg.
            icon=_icon(item.get("icon", "")),
            hp=_integer(item.get("hp", 0)),
            hp_max=_integer(item.get("hp_max", 0)),
            # Seit 0.21.0.
            dc=_integer(item.get("dc", 0)),
            perception=_integer(item.get("perception", 0)),
            # Seit 0.23.0.
            length=_number(item.get("length", 0.0)),
        )
        for item in data
    )
    if len({token.token_id for token in tokens}) != len(tokens):
        msg = "Eine Figuren-Nummer kommt doppelt vor."
        raise ValueError(msg)
    return tokens


MAX_WALLS_IN_FILE = 20_000
# 0.7.0 speicherte 5 Werte, 0.8.0 sechs (+ offen), 0.9.0 sieben (+ verschlossen),
# seit 0.11.0 bei Geheimtüren acht.
WALL_FIELDS = (5, 6, 7, 8)


def _walls(data: object) -> tuple[Wall, ...]:
    if not isinstance(data, list):
        msg = "Wände müssen eine Liste sein."
        raise TypeError(msg)
    if len(data) > MAX_WALLS_IN_FILE:
        msg = f"Mehr als {MAX_WALLS_IN_FILE} Wände."
        raise ValueError(msg)
    walls: list[Wall] = []
    for item in data:
        if not isinstance(item, list) or len(item) not in WALL_FIELDS:
            msg = f"Wand braucht 5 bis 8 Werte, bekommen: {item!r}"
            raise ValueError(msg)
        x0, y0, x1, y1, door, *rest = item
        # Fehlende Werte (ältere Szenen): offen, verschlossen, geheim = nein.
        flags = [_flag(value) for value in (door, *rest)] + [False] * (4 - 1 - len(rest))
        walls.append(Wall(_number(x0), _number(y0), _number(x1), _number(y1), *flags))
    return tuple(walls)


def _fog_cells(encoded: str, columns: int, rows: int) -> bytes:
    """Entpackt die Nebel-Zellen, höchstens so viele wie erlaubt.

    Schützt vor manipulierten Dateien, die beim Entpacken riesig werden.
    """
    if not (0 < columns <= MAX_CELLS_PER_SIDE and 0 < rows <= MAX_CELLS_PER_SIDE):
        msg = f"Nebel-Raster {columns}x{rows} ist zu groß."
        raise ValueError(msg)
    expected = columns * rows
    unpacker = zlib.decompressobj()
    cells = unpacker.decompress(base64.b64decode(encoded, validate=True), expected + 1)
    if len(cells) != expected or not unpacker.eof:
        msg = "Nebel-Daten haben die falsche Länge."
        raise ValueError(msg)
    return cells


def _from_dict(data: Any, base_dir: Path) -> Scene:
    if not isinstance(data, dict) or data.get("format") != FORMAT_NAME:
        msg = "Kein MapCaster-Szenenformat."
        raise ValueError(msg)
    if data.get("version") != FORMAT_VERSION:
        msg = f"Szenen-Version {data.get('version')!r} wird nicht unterstützt."
        raise ValueError(msg)
    map_data, grid, view, fog = data["map"], data["grid"], data["view"], data["fog"]
    center_x, center_y = view["center"]
    columns, rows = _integer(fog["columns"]), _integer(fog["rows"])
    return Scene(
        map_path=_map_path(map_data, base_dir),
        map_size=(_integer(map_data["width"]), _integer(map_data["height"])),
        grid=GridSpec(
            _number(grid["cell_px"]), _number(grid["offset_x"]), _number(grid["offset_y"])
        ),
        show_grid=_flag(grid["visible"]),
        true_scale=_flag(view["true_scale"]),
        center=(_number(center_x), _number(center_y)),
        # Seit 0.16.0; ältere Szenen sind taghell.
        darkness=_integer(view.get("darkness", 0)),
        fog=FogSnapshot(
            columns=columns,
            rows=rows,
            cell_size=_integer(fog["cell_size"]),
            cells=_fog_cells(str(fog["cells"]), columns, rows),
        ),
        # Optional: Szenen aus der Zeit vor Token und Wänden haben keinen Eintrag.
        tokens=_tokens(data.get("tokens", [])),
        walls=_walls(data.get("walls", [])),
        # Zusätze: Ist einer kaputt (z. B. aus einer neueren Version), fällt nur er weg.
        # Nebel, Figuren und Wände bleiben.
        initiative=_optional(_initiative, data.get("initiative"), Initiative(), "Initiative"),
        noticed=_optional(_noticed, data.get("noticed"), (), "Gemeldete Fallen"),
        **_optional(
            lambda value: _world(value, base_dir), data.get("world"), _NO_WORLD, "Weltkarte"
        ),
        effects=_optional(_effects, data.get("effects"), (), "Rundenzähler"),
    )


def _icon(value: object) -> TokenIcon:
    try:
        return TokenIcon(_text(value))
    except TypeError, ValueError:
        return TokenIcon.NONE


def _list(value: object, what: str, limit: int = MAX_TOKENS_IN_FILE) -> list[object]:
    if not isinstance(value, list):
        msg = f"{what} muss eine Liste sein."
        raise TypeError(msg)
    if len(value) > limit:
        msg = f"{what}: mehr als {limit} Einträge."
        raise ValueError(msg)
    return value


def _initiative_dict(state: Initiative) -> dict[str, Any]:
    return {
        "entries": [[entry.token_id, entry.score] for entry in state.entries],
        "turn": state.turn,
        "round": state.round,
        "started": state.started,
    }


def _initiative(data: object) -> Initiative:
    """Laufender Kampf; fehlt er (ältere Szenen), gibt es keinen."""
    if data is None:
        return Initiative()
    if not isinstance(data, dict):
        msg = "Initiative muss ein Objekt sein."
        raise TypeError(msg)
    entries = []
    for item in _list(data["entries"], "Initiative"):
        token_id, score = _list(item, "Initiative-Eintrag")
        entries.append(InitiativeEntry(_integer(token_id), _integer(score)))
    if len({entry.token_id for entry in entries}) != len(entries):
        msg = "Eine Figur steht doppelt in der Initiative."
        raise ValueError(msg)
    turn, round_number = _integer(data["turn"]), _integer(data["round"])
    if not (0 <= turn < max(1, len(entries)) and round_number >= 1):
        msg = "Initiative: Zug oder Runde ungültig."
        raise ValueError(msg)
    return Initiative(tuple(entries), turn, round_number, _flag(data["started"]))


def _world_dict(world: WorldGrid, route: Route, base_dir: Path) -> dict[str, Any]:
    links = [[*cell, stored_link(path, base_dir)] for cell, path in world.links]
    return {
        "hex_size": world.hex_size,
        "columns": world.columns,
        "rows": world.rows,
        "hexes_per_day": route.hexes_per_day,
        "route": [list(cell) for cell in route.cells],
        **({"links": links} if links else {}),
    }


def _world(data: object, base_dir: Path) -> dict[str, Any]:
    """Wabenraster und Reiseweg; ohne Eintrag (andere Karten, ältere Szenen) nichts."""
    if data is None:
        return {}
    if not isinstance(data, dict):
        msg = "Weltkarte muss ein Objekt sein."
        raise TypeError(msg)
    links = []
    for item in _list(data.get("links", []), "Szenen der Weltkarte", MAX_ROUTE_CELLS):
        column, row, link = _list(item, "Szene")
        links.append(((_integer(column), _integer(row)), loaded_link(_text(link), base_dir)))
    world = WorldGrid(
        _number(data["hex_size"]), _integer(data["columns"]), _integer(data["rows"]), tuple(links)
    )
    cells = []
    for item in _list(data.get("route", []), "Reiseweg", MAX_ROUTE_CELLS):
        column, row = _list(item, "Wabe")
        cells.append((_integer(column), _integer(row)))
    speed = _integer(data.get("hexes_per_day", Route().hexes_per_day))
    try:
        if not all(world.contains(cell) for cell in cells):
            msg = "Der Reiseweg liegt außerhalb der Weltkarte."
            raise ValueError(msg)
        route = Route(tuple(cells), speed)
    except ValueError as error:
        # Ein kaputter Weg kostet nur den Weg, nicht die Weltkarte.
        logger.warning("Reiseweg unlesbar, weggelassen: %s", error)
        route = Route()
    return {"world": world, "route": route}


_NO_WORLD: dict[str, Any] = {}


def _noticed(data: object) -> tuple[int, ...]:
    if data is None:
        return ()
    return tuple(_integer(i) for i in _list(data, "noticed", MAX_ROUTE_CELLS))


def _optional[T](load: Callable[[object], T], data: object, default: T, what: str) -> T:
    """Liest einen Zusatz; ist er kaputt, gilt ``default`` und es steht im Log."""
    try:
        return load(data)
    except (KeyError, IndexError, TypeError, ValueError, OverflowError) as error:
        logger.warning("%s in der Szene unlesbar, weggelassen: %s", what, error)
        return default


def _effects(data: object) -> tuple[Effect, ...]:
    if data is None:
        return ()
    effects = []
    for item in _list(data, "Rundenzähler", MAX_EFFECTS):
        token_id, name, until = _list(item, "Rundenzähler")
        effects.append(Effect(_integer(token_id), _text(name), _integer(until)))
    return tuple(effects)
