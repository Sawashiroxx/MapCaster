"""Tests für das sichere Schreiben von Dateien."""

from pathlib import Path

import pytest

from mapcaster.persistence.atomic_file import write_text_atomic


def test_replaces_file_and_leaves_nothing_behind(tmp_path: Path) -> None:
    path = tmp_path / "a.json"

    write_text_atomic(path, "eins")
    write_text_atomic(path, "Küche")

    assert path.read_text(encoding="utf-8") == "Küche"
    assert list(path.parent.iterdir()) == [path]


def test_failed_write_keeps_the_old_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "a.json"
    path.write_text("alt", encoding="utf-8")

    def broken(*_args: object) -> None:
        raise OSError("gesperrt")

    monkeypatch.setattr("os.replace", broken)

    with pytest.raises(OSError, match="gesperrt"):
        write_text_atomic(path, "neu")

    assert path.read_text(encoding="utf-8") == "alt"
    assert list(tmp_path.iterdir()) == [path]
