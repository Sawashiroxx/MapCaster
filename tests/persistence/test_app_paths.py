"""Tests für die Speicherorte."""

from pathlib import Path

from mapcaster.persistence.app_paths import AppPaths


def test_files_are_inside_their_directories(tmp_path: Path) -> None:
    paths = AppPaths(config_dir=tmp_path / "cfg", log_dir=tmp_path / "log")

    assert paths.settings_file == tmp_path / "cfg" / "settings.json"
    assert paths.log_file == tmp_path / "log" / "mapcaster.log"
    assert paths.autosave_file == tmp_path / "cfg" / "zuletzt.mcscene"
    assert paths.templates_file == tmp_path / "cfg" / "vorlagen.json"
    assert paths.lock_file == tmp_path / "cfg" / "mapcaster.lock"


def test_default_paths_contain_app_name() -> None:
    paths = AppPaths.for_current_user()

    assert "MapCaster" in paths.config_dir.parts
    assert "MapCaster" in paths.log_dir.parts
