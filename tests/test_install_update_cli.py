"""Tests für ``MapCaster.exe --install-update <zip>``."""

from pathlib import Path

import pytest

from mapcaster import app
from mapcaster.application.updates import UpdateError
from mapcaster.infrastructure import windows_installer
from mapcaster.persistence.app_paths import AppPaths
from mapcaster.ui.single_instance import SingleInstance


def test_parse_args_reads_zip_and_ignores_qt_switches() -> None:
    args = app._parse_args(["-platform", "offscreen", "--install-update", "u.zip"])

    assert args.install_update == Path("u.zip")


def test_parse_args_without_switch() -> None:
    assert app._parse_args([]).install_update is None


def test_install_refuses_outside_windows_exe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(windows_installer, "installation_dir", lambda: None)

    assert app.install_update_from_file(Path("u.zip")) == 2


def test_install_starts_script_for_exe_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls: list[tuple[Path, Path]] = []
    monkeypatch.setattr(windows_installer, "installation_dir", lambda: tmp_path)
    monkeypatch.setattr(
        windows_installer,
        "install_from_zip",
        lambda zip_path, _work, target: calls.append((zip_path, target)),
    )

    assert app.install_update_from_file(Path("u.zip")) == 0
    assert calls == [(Path("u.zip"), tmp_path)]


def test_install_error_gives_exit_code_1(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def broken(*_args: object) -> None:
        raise UpdateError("kaputt")

    monkeypatch.setattr(windows_installer, "installation_dir", lambda: tmp_path)
    monkeypatch.setattr(windows_installer, "install_from_zip", broken)

    assert app.install_update_from_file(Path("u.zip")) == 1


def test_main_with_switch_installs_without_window(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    paths = AppPaths(config_dir=tmp_path / "config", log_dir=tmp_path / "logs")
    monkeypatch.setattr(AppPaths, "for_current_user", classmethod(lambda _cls: paths))
    seen: list[Path] = []

    def fake_install(zip_path: Path) -> int:
        seen.append(zip_path)
        return 7

    monkeypatch.setattr(app, "install_update_from_file", fake_install)

    assert app.main(["--install-update", "u.zip"]) == 7
    assert seen == [Path("u.zip")]


def test_main_refuses_update_while_mapcaster_is_running(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    paths = AppPaths(config_dir=tmp_path / "config", log_dir=tmp_path / "logs")
    monkeypatch.setattr(AppPaths, "for_current_user", classmethod(lambda _cls: paths))
    monkeypatch.setattr(app, "install_update_from_file", lambda _zip: pytest.fail("darf nicht"))
    running = SingleInstance(paths.lock_file)
    assert running.acquire()

    assert app.main(["--install-update", "u.zip"]) == app.EXIT_ALREADY_RUNNING

    running.release()


def test_parse_args_reads_log_of_failed_update() -> None:
    assert app._parse_args(["--update-failed", "update.log"]).update_failed == Path("update.log")


def test_install_from_zip_runs_prepare_build_and_launch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prepared = windows_installer.PreparedUpdate(
        source=tmp_path / "neu", script=tmp_path / "s.ps1", log=tmp_path / "l"
    )
    launched: list[tuple[list[str], Path]] = []
    monkeypatch.setattr(windows_installer, "prepare_update", lambda _z, _w: prepared)
    monkeypatch.setattr(
        windows_installer, "launch_detached", lambda cmd, log: launched.append((cmd, log))
    )

    windows_installer.install_from_zip(tmp_path / "u.zip", tmp_path, tmp_path / "MC")

    command, log = launched[0]
    assert log == tmp_path / "l"
    assert command[command.index("-Target") + 1] == str(tmp_path / "MC")
    assert command[command.index("-Restart") + 1] == str(tmp_path / "MC" / "MapCaster.exe")
