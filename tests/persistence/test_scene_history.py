"""Tests für den Ordner der früheren Stände."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from mapcaster.persistence.scene_history import MAX_ENTRIES, SceneHistory

NOW = datetime(2026, 12, 1, 19, 42, 5, 123)


def _fill(history: SceneHistory, count: int, name: str = "Höhle [1].png") -> list[Path]:
    paths = []
    for n in range(count):
        path = history.new_path(Path(name), NOW + timedelta(minutes=n))
        path.write_text("x", encoding="utf-8")
        path.with_name(path.stem + "-karte.png").write_text("y", encoding="utf-8")
        paths.append(path)
    return paths


def test_newest_first_and_foreign_files_are_ignored(tmp_path: Path) -> None:
    history = SceneHistory(tmp_path / "neu")
    assert history.entries() == []
    paths = _fill(history, 3)
    for name in ("fremd.mcscene", "stand-99999999-999999-999999-x.mcscene", "stand-x.mcscene"):
        (history.folder / name).write_text("x", encoding="utf-8")

    entries = history.entries()
    assert [e.path for e in entries] == paths[::-1]
    assert entries[-1].map_name == "Höhle [1]"
    assert entries[-1].saved_at == NOW


def test_names_are_shortened_and_do_not_pile_up(tmp_path: Path) -> None:
    history = SceneHistory(tmp_path)
    long = history.new_path(Path("x" * 300 + ".png"), NOW)
    assert len(long.name) < 100
    again = history.new_path(Path("stand-20261201-194205-000123-gruft-karte.png"), NOW)
    assert again.name == "stand-20261201-194205-000123-gruft.mcscene"


def test_oldest_are_removed_with_their_maps(tmp_path: Path) -> None:
    history = SceneHistory(tmp_path)
    paths = _fill(history, MAX_ENTRIES + 3)
    foreign = tmp_path / "wichtig.txt"
    foreign.write_text("x", encoding="utf-8")
    in_use = paths[1].with_name(paths[1].stem + "-karte.png")

    history.prune(in_use)

    left = {e.path for e in history.entries()}
    assert left == {paths[1], *paths[3:]}
    assert in_use.exists()
    assert not paths[0].with_name(paths[0].stem + "-karte.png").exists()
    assert foreign.exists()


def test_locked_files_do_no_harm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    history = SceneHistory(tmp_path)
    _fill(history, MAX_ENTRIES + 1)

    def refuse(_self: Path, *, missing_ok: bool = False) -> None:
        raise PermissionError("gesperrt")

    monkeypatch.setattr(Path, "unlink", refuse)
    history.prune(None)

    assert len(history.entries()) == MAX_ENTRIES + 1
