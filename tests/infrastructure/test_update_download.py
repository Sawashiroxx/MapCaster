"""Tests für den geprüften Download (über file://-Adressen, ohne Internet)."""

import hashlib
from pathlib import Path

import pytest

from mapcaster.application.updates import UpdateError
from mapcaster.infrastructure.update_download import download_verified

CONTENT = b"MapCaster-Update" * 10_000


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "quelle.zip"
    path.write_bytes(CONTENT)
    return path


def test_correct_file_is_kept_and_progress_reported(source: Path, tmp_path: Path) -> None:
    target = tmp_path / "update.zip"
    steps: list[tuple[int, int]] = []

    result = download_verified(
        source.as_uri(),
        target,
        len(CONTENT),
        hashlib.sha256(CONTENT).hexdigest(),
        lambda done, total: steps.append((done, total)),
    )

    assert result == target
    assert target.read_bytes() == CONTENT
    assert steps[-1] == (len(CONTENT), len(CONTENT))


def test_wrong_checksum_deletes_file(source: Path, tmp_path: Path) -> None:
    target = tmp_path / "update.zip"

    with pytest.raises(UpdateError, match="Prüfsumme"):
        download_verified(source.as_uri(), target, len(CONTENT), "0" * 64)

    assert not target.exists()


def test_too_short_download_is_rejected(source: Path, tmp_path: Path) -> None:
    target = tmp_path / "update.zip"

    with pytest.raises(UpdateError, match="unvollständig"):
        download_verified(
            source.as_uri(), target, len(CONTENT) + 1, hashlib.sha256(CONTENT).hexdigest()
        )

    assert not target.exists()


def test_too_large_download_is_aborted(source: Path, tmp_path: Path) -> None:
    target = tmp_path / "update.zip"

    with pytest.raises(UpdateError, match="größer"):
        download_verified(source.as_uri(), target, 10, hashlib.sha256(CONTENT).hexdigest())

    assert not target.exists()


def test_missing_source_is_update_error(tmp_path: Path) -> None:
    target = tmp_path / "update.zip"

    with pytest.raises(UpdateError, match="Download fehlgeschlagen"):
        download_verified((tmp_path / "fehlt.zip").as_uri(), target, 1, "0" * 64)

    assert not target.exists()
