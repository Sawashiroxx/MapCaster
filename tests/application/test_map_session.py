"""Tests für das Laden einer Karte und die Benachrichtigung der Ansichten."""

from pathlib import Path

import pytest

from mapcaster.application.map_session import MapLoadError, MapSession
from mapcaster.domain.battle_map import BattleMap


class FakeReader:
    """Liefert eine feste Größe oder einen Lesefehler."""

    def __init__(self, size: tuple[int, int] = (800, 600), *, fail: bool = False) -> None:
        self.size = size
        self.fail = fail
        self.calls: list[Path] = []

    def read_size(self, path: Path) -> tuple[int, int]:
        self.calls.append(path)
        if self.fail:
            msg = "kaputt"
            raise MapLoadError(msg)
        return self.size


@pytest.fixture
def map_file(tmp_path: Path) -> Path:
    # Der Inhalt ist egal, der FakeReader liest ihn nicht.
    path = tmp_path / "gruft.png"
    path.write_bytes(b"x")
    return path


def test_starts_without_map() -> None:
    assert MapSession(FakeReader()).current_map is None


def test_load_sets_map_and_notifies_listeners_in_order(map_file: Path) -> None:
    session = MapSession(FakeReader((1200, 900)))
    received: list[tuple[str, BattleMap]] = []
    session.add_listener(lambda m: received.append(("erster", m)))
    session.add_listener(lambda m: received.append(("zweiter", m)))

    battle_map = session.load_map(map_file)

    assert battle_map == BattleMap(source=map_file, width=1200, height=900)
    assert session.current_map == battle_map
    assert received == [("erster", battle_map), ("zweiter", battle_map)]


def test_missing_file_is_rejected_without_reading(tmp_path: Path) -> None:
    reader = FakeReader()
    session = MapSession(reader)

    with pytest.raises(MapLoadError, match="gibt es nicht"):
        session.load_map(tmp_path / "fehlt.png")

    assert reader.calls == []


def test_directory_is_rejected(tmp_path: Path) -> None:
    folder = tmp_path / "ordner.png"
    folder.mkdir()

    with pytest.raises(MapLoadError, match="gibt es nicht"):
        MapSession(FakeReader()).load_map(folder)


def test_unsupported_type_is_rejected_without_reading(tmp_path: Path) -> None:
    gif = tmp_path / "karte.gif"
    gif.write_bytes(b"x")
    reader = FakeReader()

    with pytest.raises(MapLoadError, match="kein unterstütztes Kartenbild"):
        MapSession(reader).load_map(gif)

    assert reader.calls == []


def test_read_error_keeps_previous_map(map_file: Path, tmp_path: Path) -> None:
    reader = FakeReader()
    session = MapSession(reader)
    first = session.load_map(map_file)
    second_file = tmp_path / "zwei.jpg"
    second_file.write_bytes(b"x")
    reader.fail = True

    with pytest.raises(MapLoadError):
        session.load_map(second_file)

    assert session.current_map == first


def test_failing_listener_rolls_back_to_previous_map(map_file: Path, tmp_path: Path) -> None:
    session = MapSession(FakeReader())
    first = session.load_map(map_file)

    def broken_view(_battle_map: BattleMap) -> None:
        msg = "Anzeige gescheitert"
        raise MapLoadError(msg)

    session.add_listener(broken_view)
    second_file = tmp_path / "zwei.png"
    second_file.write_bytes(b"x")

    with pytest.raises(MapLoadError, match="Anzeige gescheitert"):
        session.load_map(second_file)

    assert session.current_map == first


def test_loading_again_replaces_map(map_file: Path, tmp_path: Path) -> None:
    session = MapSession(FakeReader())
    session.load_map(map_file)
    second_file = tmp_path / "zwei.webp"
    second_file.write_bytes(b"x")

    second = session.load_map(second_file)

    assert session.current_map == second
    assert second.source == second_file
