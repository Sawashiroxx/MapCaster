"""Tests für die Datei der eigenen Vorlagen."""

import json
from pathlib import Path
from typing import Any

import pytest

from mapcaster.application.template_library import TemplateError
from mapcaster.domain.token import TokenIcon, TokenKind
from mapcaster.domain.token_template import TokenTemplate
from mapcaster.persistence.template_file import JsonTemplateRepository

TRAP = TokenTemplate("Säurebecken", TokenKind.TRAP, 1.0, "#1e9e57", "SG 12\\nÄtzend", True)
GIANT = TokenTemplate("Frostriese", TokenKind.MONSTER, 3.0, "#2e6fd8")


def test_missing_file_means_no_templates(tmp_path: Path) -> None:
    assert JsonTemplateRepository(tmp_path / "vorlagen.json").load() == ()


def test_round_trip(tmp_path: Path) -> None:
    repository = JsonTemplateRepository(tmp_path / "neu" / "vorlagen.json")

    repository.save((TRAP, GIANT))

    assert repository.load() == (TRAP, GIANT)
    assert not list((tmp_path / "neu").glob("*.tmp"))


def _saved(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    path = tmp_path / "vorlagen.json"
    JsonTemplateRepository(path).save((TRAP,))
    return path, json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.update(format="x"), "Kein MapCaster"),
        (lambda d: d.update(version=2), "Version 2"),
        (lambda d: d.update(templates={}), "falschen Typ"),
        (lambda d: d["templates"][0].update(kind="drache"), "drache"),
        (lambda d: d["templates"][0].update(size=True), "falschen Typ"),
        (lambda d: d["templates"][0].update(size="1"), "falschen Typ"),
        (lambda d: d["templates"][0].update(hidden=1), "falschen Typ"),
        (lambda d: d["templates"][0].update(color="grün"), "Farbe"),
        (lambda d: d["templates"][0].pop("notes"), "notes"),
        (lambda d: d.update(templates=[d["templates"][0]] * 201), "Mehr als 200"),
    ],
)
def test_invalid_files_are_rejected(tmp_path: Path, change: Any, message: str) -> None:
    path, data = _saved(tmp_path)
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(TemplateError, match=message):
        JsonTemplateRepository(path).load()


def test_integer_size_is_accepted(tmp_path: Path) -> None:
    path, data = _saved(tmp_path)
    data["templates"][0]["size"] = 2
    path.write_text(json.dumps(data), encoding="utf-8")

    assert JsonTemplateRepository(path).load()[0].size == 2.0


def test_unreadable_and_unwritable(tmp_path: Path) -> None:
    broken = tmp_path / "vorlagen.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(TemplateError, match="nicht lesen"):
        JsonTemplateRepository(broken).load()

    blocker = tmp_path / "datei"
    blocker.write_text("kein Ordner")
    with pytest.raises(TemplateError, match="nicht gespeichert"):
        JsonTemplateRepository(blocker / "vorlagen.json").save((TRAP,))


def test_back_up_broken_file_keeps_older_backups(tmp_path: Path) -> None:
    path = tmp_path / "vorlagen.json"
    repository = JsonTemplateRepository(path)
    assert repository.back_up_broken_file() is None

    path.write_text("alt", encoding="utf-8")
    first = repository.back_up_broken_file()
    path.write_text("neu", encoding="utf-8")
    second = repository.back_up_broken_file()

    assert first is not None
    assert second is not None
    assert first.read_text(encoding="utf-8") == "alt"
    assert second.read_text(encoding="utf-8") == "neu"
    assert not path.exists()


def test_sight_is_saved_and_optional(tmp_path: Path) -> None:
    path = tmp_path / "vorlagen.json"
    repository = JsonTemplateRepository(path)
    scout = TokenTemplate("Späher", TokenKind.FIGURE, sight=12)
    repository.save((scout,))
    assert repository.load() == (scout,)

    data = json.loads(path.read_text(encoding="utf-8"))
    del data["templates"][0]["sight"]
    path.write_text(json.dumps(data), encoding="utf-8")

    assert repository.load()[0].sight == 0


def test_light_is_saved(tmp_path: Path) -> None:
    repository = JsonTemplateRepository(tmp_path / "vorlagen.json")
    lamp = TokenTemplate("Lampe", TokenKind.FIGURE, light=6)

    repository.save((lamp,))

    assert repository.load() == (lamp,)


def test_icon_is_kept_and_unknown_icons_drop_out(tmp_path: Path) -> None:
    repository = JsonTemplateRepository(tmp_path / "vorlagen.json")
    net = TokenTemplate("Netz", TokenKind.TRAP, 1.0, "#d4a017", icon=TokenIcon.NET)
    plain = TokenTemplate("Ork", TokenKind.MONSTER)
    repository.save((net, plain))
    data = json.loads((tmp_path / "vorlagen.json").read_text(encoding="utf-8"))
    assert "icon" not in data["templates"][1]  # ohne Bild wie bisher

    assert repository.load() == (net, plain)
    data["templates"][0]["icon"] = "neu-in-spaeterer-version"
    (tmp_path / "vorlagen.json").write_text(json.dumps(data), encoding="utf-8")
    assert repository.load()[0].icon is TokenIcon.NONE


def test_trap_length_survives_and_is_written_only_when_set(tmp_path: Path) -> None:
    path = tmp_path / "vorlagen.json"
    corridor = TokenTemplate("Gang", TokenKind.TRAP, 1.0, "#d4a017", hidden=True, length=4.0)
    JsonTemplateRepository(path).save((corridor, GIANT))
    assert JsonTemplateRepository(path).load()[0].length == 4.0
    saved = json.loads(path.read_text(encoding="utf-8"))["templates"]
    assert saved[0]["length"] == 4.0
    assert "length" not in saved[1]
